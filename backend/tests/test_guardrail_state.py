import asyncio
import hashlib
import uuid

import fakeredis
import pytest

from app.services.guardrail_state import GuardrailState


@pytest.fixture
async def redis():
    r = fakeredis.FakeAsyncRedis(decode_responses=True)
    yield r
    await r.flushdb()
    await r.aclose()


@pytest.fixture
def state(redis):
    return GuardrailState(redis)


@pytest.mark.asyncio
async def test_reserve_budget_allows_within_limits(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    result = await state.reserve_budget(
        tenant_id, "agent1", session_id, 0.5, daily_limit=1.0, monthly_limit=10.0, session_limit=2.0
    )
    assert result.allowed and result.reason == "reserved"
    assert result.reservation_id


@pytest.mark.asyncio
async def test_reserve_budget_denies_daily_limit(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    result = await state.reserve_budget(tenant_id, "agent1", session_id, 0.6, daily_limit=0.5)
    assert not result.allowed and result.reason == "daily_budget_exceeded"


@pytest.mark.asyncio
async def test_reserve_budget_denies_monthly_limit(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    result = await state.reserve_budget(tenant_id, "agent1", session_id, 15.0, monthly_limit=10.0)
    assert not result.allowed and result.reason == "monthly_budget_exceeded"


@pytest.mark.asyncio
async def test_reserve_budget_denies_session_limit(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    result = await state.reserve_budget(tenant_id, "agent1", session_id, 2.1, session_limit=2.0)
    assert not result.allowed and result.reason == "session_cost_exceeded"


@pytest.mark.asyncio
async def test_reconcile_budget_refunds_unused(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    res1 = await state.reserve_budget(tenant_id, "agent1", session_id, 1.0, daily_limit=5.0)
    assert res1.allowed

    success, reason = await state.reconcile_budget(res1.reservation_id, 0.3)
    assert success and reason == "reconciled"

    res2 = await state.reserve_budget(tenant_id, "agent1", session_id, 0.9, daily_limit=5.0)
    assert res2.allowed, "refunded 0.7 should allow 0.9 more within 5.0 limit"


@pytest.mark.asyncio
async def test_reconcile_budget_handles_zero_actual_cost(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    res1 = await state.reserve_budget(tenant_id, "agent1", session_id, 1.0, daily_limit=1.0)
    assert res1.allowed

    success, reason = await state.reconcile_budget(res1.reservation_id, 0.0)
    assert success

    res2 = await state.reserve_budget(tenant_id, "agent1", session_id, 1.0, daily_limit=1.0)
    assert res2.allowed, "fully refunded; should allow another 1.0"


@pytest.mark.asyncio
async def test_reconcile_budget_not_found(state):
    success, reason = await state.reconcile_budget(str(uuid.uuid4()), 0.5)
    assert not success and reason == "reservation_not_found"


@pytest.mark.asyncio
async def test_check_loop_allows_new_payload(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    allowed, reason = await state.check_and_increment_loop(tenant_id, "agent1", session_id, "hash1")
    assert allowed and reason == "allowed"


@pytest.mark.asyncio
async def test_check_loop_denies_max_repeats(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    for i in range(3):
        allowed, reason = await state.check_and_increment_loop(tenant_id, "agent1", session_id, "hash1")
        assert allowed, f"first 3 should pass, iteration {i}"

    allowed, reason = await state.check_and_increment_loop(tenant_id, "agent1", session_id, "hash1")
    assert not allowed and reason == "max_repeats_exceeded"


@pytest.mark.asyncio
async def test_check_loop_denies_max_iterations(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    for i in range(5):
        allowed, reason = await state.check_and_increment_loop(
            tenant_id, "agent1", session_id, f"hash{i}", max_iterations=4
        )
        if i < 4:
            assert allowed, f"iteration {i} should pass"
        else:
            assert not allowed and reason == "max_iterations_exceeded"


@pytest.mark.asyncio
async def test_check_loop_circuit_breaker_sticky(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    for i in range(5):
        allowed, reason = await state.check_and_increment_loop(
            tenant_id, "agent1", session_id, f"hash{i}", max_iterations=3
        )

    for _ in range(3):
        allowed, reason = await state.check_and_increment_loop(tenant_id, "agent1", session_id, "newhash")
        assert not allowed and reason == "circuit_breaker_tripped"


@pytest.mark.asyncio
async def test_reset_session_cleans_budget_and_loop(state):
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())

    res1 = await state.reserve_budget(tenant_id, "agent1", session_id, 0.5, session_limit=1.0)
    assert res1.allowed

    await state.check_and_increment_loop(tenant_id, "agent1", session_id, "hash1")

    await state.reset_session(tenant_id, session_id)

    res2 = await state.reserve_budget(tenant_id, "agent1", session_id, 1.0, session_limit=1.0)
    assert res2.allowed, "after reset, full session budget should be available"


@pytest.mark.asyncio
async def test_concurrent_budget_reservation_no_overrun():
    """Stress test: 20 parallel requests hitting a 1.0 daily budget limit. Exactly 2 should succeed."""
    r = fakeredis.FakeAsyncRedis(decode_responses=True)
    state = GuardrailState(r)
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())

    async def request_reserve():
        return await state.reserve_budget(tenant_id, "agent1", session_id, 0.5, daily_limit=1.0)

    results = await asyncio.gather(*[request_reserve() for _ in range(20)])
    allowed_count = sum(1 for res in results if res.allowed)

    assert allowed_count == 2, f"expected exactly 2 to succeed within 1.0 budget, got {allowed_count}"
    await r.aclose()


@pytest.mark.asyncio
async def test_concurrent_reconcile_and_reserve(state):
    """Stress test: interleave reserve, reconcile, and new reserves to ensure atomicity."""
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())

    res1 = await state.reserve_budget(tenant_id, "agent1", session_id, 0.6, daily_limit=1.0)
    assert res1.allowed

    async def refund_then_reserve():
        await state.reconcile_budget(res1.reservation_id, 0.3)
        result = await state.reserve_budget(tenant_id, "agent1", session_id, 0.5, daily_limit=1.0)
        return result.allowed

    results = await asyncio.gather(*[refund_then_reserve() for _ in range(5)])
    success_count = sum(1 for r in results if r)

    assert success_count >= 1, "at least one concurrent reserve after refund should succeed"


@pytest.mark.asyncio
async def test_concurrent_loop_detection(state):
    """Stress test: 10 concurrent requests with same payload hash. Max 3 should pass."""
    tenant_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())

    async def check_loop():
        return await state.check_and_increment_loop(tenant_id, "agent1", session_id, "same-hash", max_repeats=3)

    results = await asyncio.gather(*[check_loop() for _ in range(10)])
    allowed_count = sum(1 for allowed, _ in results if allowed)

    assert allowed_count <= 3, f"expected at most 3 to pass, got {allowed_count}"
