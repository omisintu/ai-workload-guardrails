"""
Tests for LLM proxy logic, budget enforcement, and policy evaluation.
Focuses on unit tests rather than full endpoint integration.
"""

import hashlib
import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import fakeredis
import pytest

from app.services.guardrail_state import GuardrailState
from app.services.llm_proxy import (
    check_policy_and_reserve,
    compute_cost,
    estimate_cost,
    hash_payload,
)
from app.services.policy_engine import PolicyConfig


@pytest.fixture
async def redis():
    r = fakeredis.FakeAsyncRedis(decode_responses=True)
    yield r
    await r.flushdb()
    await r.aclose()


@pytest.fixture
def state(redis):
    return GuardrailState(redis)


@pytest.fixture
def test_policy():
    return PolicyConfig(
        enforcement_mode="enforce",
        daily_budget_usd=100.0,
        monthly_budget_usd=1000.0,
        max_session_cost_usd=10.0,
        max_iterations=5,
        allowed_models=["gpt-4o", "gpt-3.5-turbo"],
        allowed_aws_role_arns=[],
    )


@pytest.mark.asyncio
async def test_check_policy_and_reserve_compliant_request(state, test_policy):
    """Test a request that passes all checks and reserves budget."""
    tenant_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())
    request_payload = {"model": "gpt-4o", "messages": [{"role": "user", "content": "test"}]}

    allowed, reason, reservation_id = await check_policy_and_reserve(
        state,
        test_policy,
        tenant_id,
        "agent1",
        session_id,
        "gpt-4o",
        2048,
        request_payload,
    )

    assert allowed
    assert reason == "allowed"
    assert reservation_id is not None


@pytest.mark.asyncio
async def test_check_policy_and_reserve_model_not_allowed(state, test_policy):
    """Test rejection due to model not in whitelist."""
    tenant_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())
    request_payload = {"model": "gpt-4", "messages": [{"role": "user", "content": "test"}]}

    allowed, reason, reservation_id = await check_policy_and_reserve(
        state,
        test_policy,
        tenant_id,
        "agent1",
        session_id,
        "gpt-4",
        2048,
        request_payload,
    )

    assert not allowed
    assert "model_not_allowed" in reason


@pytest.mark.asyncio
async def test_check_policy_and_reserve_budget_exceeded():
    """Test rejection due to budget exhaustion."""
    r = fakeredis.FakeAsyncRedis(decode_responses=True)
    state = GuardrailState(r)

    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())

    policy_with_limit = PolicyConfig(
        enforcement_mode="enforce",
        max_session_cost_usd=0.08,
        allowed_models=["gpt-4o"],
    )

    request_payload = {"model": "gpt-4o", "messages": [{"role": "user", "content": "test"}]}

    allowed1, reason1, res1_id = await check_policy_and_reserve(
        state,
        policy_with_limit,
        tenant_id,
        agent_id,
        session_id,
        "gpt-4o",
        2048,
        request_payload,
    )
    assert allowed1, "First request should pass"

    allowed2, reason2, res2_id = await check_policy_and_reserve(
        state,
        policy_with_limit,
        tenant_id,
        agent_id,
        session_id,
        "gpt-4o",
        2048,
        request_payload,
    )

    assert not allowed2, "Second request should fail (budget exceeded)"
    assert "budget" in reason2
    await r.aclose()


@pytest.mark.asyncio
async def test_check_policy_and_reserve_loop_detection(state, test_policy):
    """Test rejection due to identical payload repetition."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    request_payload = {"model": "gpt-4o", "messages": [{"role": "user", "content": "loop test"}]}

    for i in range(5):
        allowed, reason, reservation_id = await check_policy_and_reserve(
            state,
            test_policy,
            tenant_id,
            agent_id,
            session_id,
            "gpt-4o",
            2048,
            request_payload,
        )

        if i < 3:
            assert allowed, f"First 3 identical payloads should pass, iteration {i}"
        else:
            assert not allowed, f"4th+ identical payload should fail, iteration {i}"
            assert "loop" in reason


@pytest.mark.asyncio
async def test_check_policy_and_reserve_circuit_breaker(state, test_policy):
    """Test circuit breaker after iteration limit."""
    policy = test_policy
    policy.max_iterations = 3

    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())

    for i in range(5):
        request_payload = {
            "model": "gpt-4o",
            "messages": [{"role": "user", "content": f"message {i}"}],
        }

        allowed, reason, reservation_id = await check_policy_and_reserve(
            state, policy, tenant_id, agent_id, session_id, "gpt-4o", 2048, request_payload
        )

        if i < 3:
            assert allowed, f"Iterations 0-2 should pass"
        else:
            assert not allowed, f"Iteration {i} should fail (circuit breaker tripped)"


@pytest.mark.asyncio
async def test_check_policy_and_reserve_shadow_mode_allows_violations(state):
    """Test shadow mode: violations logged but request allowed."""
    shadow_policy = PolicyConfig(
        enforcement_mode="shadow",
        allowed_models=["gpt-4"],
        max_session_cost_usd=0.001,
    )

    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    request_payload = {"model": "gpt-4o", "messages": [{"role": "user", "content": "test"}]}

    allowed, reason, reservation_id = await check_policy_and_reserve(
        state,
        shadow_policy,
        tenant_id,
        agent_id,
        session_id,
        "gpt-4o",
        2048,
        request_payload,
    )

    assert allowed, "Shadow mode should allow even with violations"
    assert reservation_id is not None


@pytest.mark.asyncio
async def test_check_policy_and_reserve_no_policy_fails_closed(state):
    """Test that missing policy denies the request."""
    tenant_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())
    request_payload = {"model": "gpt-4o", "messages": [{"role": "user", "content": "test"}]}

    allowed, reason, reservation_id = await check_policy_and_reserve(
        state,
        None,
        tenant_id,
        "agent1",
        session_id,
        "gpt-4o",
        2048,
        request_payload,
    )

    assert not allowed
    assert "no_active_policy" in reason


def test_hash_payload():
    """Test payload hashing for loop detection."""
    payload1 = {"model": "gpt-4o", "messages": [{"role": "user", "content": "hello"}]}
    payload2 = {"model": "gpt-4o", "messages": [{"role": "user", "content": "hello"}]}
    payload3 = {"model": "gpt-4o", "messages": [{"role": "user", "content": "world"}]}

    hash1 = hash_payload(payload1)
    hash2 = hash_payload(payload2)
    hash3 = hash_payload(payload3)

    assert hash1 == hash2, "Identical payloads should hash to same value"
    assert hash1 != hash3, "Different payloads should hash differently"
    assert len(hash1) == 64, "SHA256 hash should be 64 hex characters"


def test_estimate_cost():
    """Test cost estimation from model and max_tokens."""
    cost1 = estimate_cost("gpt-4o", max_tokens=2048)
    cost2 = estimate_cost("gpt-3.5-turbo", max_tokens=2048)

    assert cost1 > 0
    assert cost2 > 0
    assert cost1 > cost2, "GPT-4o should be more expensive than GPT-3.5-turbo"


def test_compute_cost():
    """Test actual cost computation from token counts."""
    cost1 = compute_cost("gpt-4o", input_tokens=100, output_tokens=50)
    cost2 = compute_cost("gpt-4o", input_tokens=0, output_tokens=0)
    cost3 = compute_cost("gpt-3.5-turbo", input_tokens=100, output_tokens=50)

    assert cost1 > 0
    assert cost2 == 0, "Zero tokens should result in zero cost"
    assert cost1 > cost3, "GPT-4o should be more expensive than GPT-3.5-turbo"


@pytest.mark.asyncio
async def test_budget_refund_allows_subsequent_requests(state, test_policy):
    """Test that refunding budget allows subsequent requests."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())

    res1 = await state.reserve_budget(
        tenant_id, agent_id, session_id, 6.0, session_limit=10.0
    )
    assert res1.allowed, "First reserve should pass (6.0 < 10.0)"

    await state.reconcile_budget(res1.reservation_id, 1.0)

    res2 = await state.reserve_budget(
        tenant_id, agent_id, session_id, 6.0, session_limit=10.0
    )
    assert res2.allowed, "After refund of 5.0, should allow another 6.0 (total 11.0 within refunded 10.0)"


@pytest.mark.asyncio
async def test_concurrent_budget_reservation_stress(state, test_policy):
    """Stress test: 20 concurrent requests with identical payloads hit loop detection + budget."""
    import asyncio

    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())

    request_payload = {"model": "gpt-4o", "messages": [{"role": "user", "content": "identical_message"}]}

    async def make_request(_):
        allowed, reason, reservation_id = await check_policy_and_reserve(
            state,
            PolicyConfig(
                enforcement_mode="enforce",
                max_session_cost_usd=10.0,
                daily_budget_usd=100.0,
                allowed_models=["gpt-4o"],
                max_iterations=100,
            ),
            tenant_id,
            agent_id,
            session_id,
            "gpt-4o",
            2048,
            request_payload,
        )
        return allowed

    results = await asyncio.gather(*[make_request(i) for i in range(20)])
    allowed_count = sum(1 for r in results if r)

    assert allowed_count <= 3, f"Loop detection should allow max 3 identical payloads, got {allowed_count}"
    assert allowed_count >= 1, "At least 1 should succeed"
