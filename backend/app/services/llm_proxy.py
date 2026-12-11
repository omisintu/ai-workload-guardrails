import hashlib
import json
from typing import Any

from app.services.guardrail_state import GuardrailState
from app.services.policy_engine import PolicyConfig, evaluate


def hash_payload(payload: dict[str, Any]) -> str:
    """Hash request body for loop detection."""
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


async def check_policy_and_reserve(
    state: GuardrailState,
    policy: PolicyConfig | None,
    tenant_id: str,
    agent_id: str,
    session_id: str,
    model: str,
    max_tokens: int | None,
    request_payload: dict[str, Any],
) -> tuple[bool, str, str | None]:
    """
    Check policy, loop detection, and reserve budget.
    Returns (allowed, reason, reservation_id).
    reason includes "shadow_<violation>" for shadow mode violations.
    """
    decision = evaluate(policy, model=model)
    is_shadow = policy and policy.enforcement_mode == "shadow"

    if not decision.allowed and not is_shadow:
        return False, ", ".join(decision.violations) if decision.violations else decision.reason, None

    payload_hash = hash_payload(request_payload)
    max_iterations = policy.max_iterations if policy else None
    allowed, loop_reason = await state.check_and_increment_loop(
        tenant_id, agent_id, session_id, payload_hash, max_iterations=max_iterations
    )
    if not allowed and not is_shadow:
        return False, f"loop_{loop_reason}", None

    estimated_cost_usd = estimate_cost(model, max_tokens)
    daily_limit = policy.daily_budget_usd if policy else None
    monthly_limit = policy.monthly_budget_usd if policy else None
    session_limit = policy.max_session_cost_usd if policy else None

    reservation = await state.reserve_budget(
        tenant_id, agent_id, session_id, estimated_cost_usd, daily_limit, monthly_limit, session_limit
    )

    if not reservation.allowed and not is_shadow:
        return False, f"budget_{reservation.reason}", None

    return True, "allowed", reservation.reservation_id

    return True, "allowed", reservation.reservation_id


def estimate_cost(model: str, max_tokens: int | None = None) -> float:
    """Estimate max cost based on model and max_tokens. Returns USD."""
    input_price_per_1k = {
        "gpt-4o": 0.005,
        "gpt-4-turbo": 0.01,
        "gpt-4": 0.03,
        "gpt-3.5-turbo": 0.0005,
        "claude-3-opus": 0.015,
        "claude-3-sonnet": 0.003,
        "claude-3-haiku": 0.00025,
    }
    output_price_per_1k = {
        "gpt-4o": 0.015,
        "gpt-4-turbo": 0.03,
        "gpt-4": 0.06,
        "gpt-3.5-turbo": 0.0015,
        "claude-3-opus": 0.075,
        "claude-3-sonnet": 0.015,
        "claude-3-haiku": 0.00075,
    }
    max_tokens = max_tokens or 4096
    input_estimate = 2000 * (input_price_per_1k.get(model, 0.001) / 1000)
    output_estimate = max_tokens * (output_price_per_1k.get(model, 0.001) / 1000)
    return input_estimate + output_estimate


def compute_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Compute actual cost from token counts. Returns USD."""
    input_price_per_1k = {
        "gpt-4o": 0.005,
        "gpt-4-turbo": 0.01,
        "gpt-4": 0.03,
        "gpt-3.5-turbo": 0.0005,
        "claude-3-opus": 0.015,
        "claude-3-sonnet": 0.003,
        "claude-3-haiku": 0.00025,
    }
    output_price_per_1k = {
        "gpt-4o": 0.015,
        "gpt-4-turbo": 0.03,
        "gpt-4": 0.06,
        "gpt-3.5-turbo": 0.0015,
        "claude-3-opus": 0.075,
        "claude-3-sonnet": 0.015,
        "claude-3-haiku": 0.00075,
    }
    input_cost = input_tokens * (input_price_per_1k.get(model, 0.001) / 1000)
    output_cost = output_tokens * (output_price_per_1k.get(model, 0.001) / 1000)
    return input_cost + output_cost
