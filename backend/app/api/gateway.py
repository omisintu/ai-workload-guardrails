import json
import uuid
from typing import Any, AsyncGenerator

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.core.config import get_settings
from app.models.db import ApiKey, AuditLog, Policy, SessionLocal, Tenant, hash_api_key
from app.services.alerting import send_slack_alert
from app.services.guardrail_state import GuardrailState
from app.services.llm_proxy import check_policy_and_reserve, compute_cost

try:
    import litellm
except ImportError:
    litellm = None

router = APIRouter(prefix="/v1", tags=["chat"])

_redis_client = None
_guardrail_state = None


async def get_guardrail_state() -> GuardrailState:
    """Lazy-load Redis client and GuardrailState."""
    global _redis_client, _guardrail_state
    if _guardrail_state is None:
        import redis.asyncio as redis

        settings = get_settings()
        _redis_client = redis.from_url(settings.redis_url, decode_responses=True)
        _guardrail_state = GuardrailState(_redis_client)
    return _guardrail_state


@router.post("/chat/completions", response_model=None)
async def chat_completions(
    request: Request,
    authorization: str = Header(None),
    x_tenant_id: str = Header(None),
    x_agent_id: str = Header(None),
    x_session_id: str = Header(None),
) -> dict[str, Any] | StreamingResponse:
    """OpenAI-compatible chat completions endpoint with budget enforcement."""

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    if not x_tenant_id or not x_agent_id or not x_session_id:
        raise HTTPException(status_code=400, detail="Missing required headers: X-Tenant-ID, X-Agent-ID, X-Session-ID")

    gateway_key = authorization[7:]
    request_body = await request.json()
    model = request_body.get("model", "gpt-4o")
    max_tokens = request_body.get("max_tokens")
    stream = request_body.get("stream", False)

    reservation_id = None
    async_task_started = False

    try:
        await _authenticate_gateway_key(gateway_key, x_tenant_id)
        policy, tenant_id = await _load_policy(x_tenant_id, x_agent_id)

        state = await get_guardrail_state()
        allowed, reason, reservation_id = await check_policy_and_reserve(
            state, policy, x_tenant_id, x_agent_id, x_session_id, model, max_tokens, request_body
        )

        is_shadow = policy and policy.enforcement_mode == "shadow"
        if not allowed and not is_shadow:
            status_code = 403 if reason.startswith("loop") else 429
            await _write_audit_log_async(
                x_tenant_id, x_agent_id, x_session_id, "policy_violated", "deny", {"reason": reason}
            )
            await send_slack_alert(
                x_tenant_id,
                x_agent_id,
                x_session_id,
                f"Request Denied ({reason})",
                {"model": model, "reason": reason},
            )
            raise HTTPException(status_code=status_code, detail={"error": reason})

        if is_shadow and not allowed:
            await send_slack_alert(
                x_tenant_id, x_agent_id, x_session_id, f"Shadow Violation ({reason})", {"model": model, "reason": reason}
            )
            await _write_audit_log_async(
                x_tenant_id, x_agent_id, x_session_id, "policy_violated", "shadow_violation", {"reason": reason}
            )

        if stream:
            return StreamingResponse(
                _stream_chat_completions(
                    x_tenant_id,
                    x_agent_id,
                    x_session_id,
                    model,
                    request_body,
                    reservation_id,
                ),
                media_type="text/event-stream",
            )
        else:
            return await _chat_completions_non_streaming(
                x_tenant_id, x_agent_id, x_session_id, model, request_body, reservation_id
            )

    except HTTPException:
        raise
    except Exception as e:
        await _write_audit_log_async(
            x_tenant_id, x_agent_id, x_session_id, "gateway_error", "error", {"error": str(e)}, reservation_id
        )
        raise HTTPException(status_code=500, detail={"error": "Internal server error"})


async def _authenticate_gateway_key(gateway_key: str, tenant_id: str) -> None:
    """Validate gateway API key against database."""
    from sqlalchemy import select

    async with SessionLocal() as session:
        key_hash = hash_api_key(gateway_key)
        api_key = await session.execute(
            select(ApiKey).where((ApiKey.key_hash == key_hash) & (ApiKey.tenant_id == tenant_id))
        )
        api_key = api_key.scalar()
        if not api_key or api_key.revoked_at:
            raise HTTPException(status_code=401, detail="Invalid or revoked API key")


async def _load_policy(tenant_id: str, agent_id: str) -> tuple[Any, str]:
    """Load policy from database: agent-specific or tenant-wide default."""
    from sqlalchemy import and_, is_, select

    async with SessionLocal() as session:
        tenant = await session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = tenant.scalar()
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")

        policy = await session.execute(
            select(Policy).where(
                and_(Policy.tenant_id == tenant_id, Policy.agent_id == agent_id, Policy.active)
            )
        )
        policy = policy.scalar()

        if not policy:
            policy = await session.execute(
                select(Policy).where(
                    and_(Policy.tenant_id == tenant_id, is_(Policy.agent_id, None), Policy.active)
                )
            )
            policy = policy.scalar()

        policy_config = None
        if policy:
            from app.services.policy_engine import PolicyConfig

            policy_config = PolicyConfig.model_validate(policy.config)

        return policy_config, tenant_id


async def _chat_completions_non_streaming(
    tenant_id: str, agent_id: str, session_id: str, model: str, request_body: dict[str, Any], reservation_id: str
) -> dict[str, Any]:
    """Non-streaming chat completion with budget reconciliation."""
    if not litellm:
        raise HTTPException(status_code=500, detail="litellm not installed")

    state = await get_guardrail_state()
    input_tokens = 0
    output_tokens = 0

    try:
        response = await litellm.acompletion(model=model, **request_body)
        input_tokens = response.get("usage", {}).get("prompt_tokens", 0)
        output_tokens = response.get("usage", {}).get("completion_tokens", 0)
        return response

    finally:
        actual_cost = compute_cost(model, input_tokens, output_tokens)
        if reservation_id:
            await state.reconcile_budget(reservation_id, actual_cost)
        await _write_audit_log_async(
            tenant_id,
            agent_id,
            session_id,
            "completion",
            "allow",
            {
                "model": model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost_usd": actual_cost,
            },
            reservation_id,
        )


async def _stream_chat_completions(
    tenant_id: str,
    agent_id: str,
    session_id: str,
    model: str,
    request_body: dict[str, Any],
    reservation_id: str,
) -> AsyncGenerator[str, None]:
    """Streaming chat completion (SSE) with budget reconciliation in finally block."""
    if not litellm:
        raise HTTPException(status_code=500, detail="litellm not installed")

    state = await get_guardrail_state()
    input_tokens = 0
    output_tokens = 0

    try:
        response = await litellm.acompletion(model=model, stream=True, **request_body)
        async for chunk in response:
            if hasattr(chunk, "usage"):
                input_tokens = chunk.usage.prompt_tokens
                output_tokens = chunk.usage.completion_tokens

            if chunk.choices and chunk.choices[0].delta.content:
                yield f"data: {json.dumps(chunk.model_dump())}\n\n"

        yield "data: [DONE]\n\n"

    finally:
        actual_cost = compute_cost(model, input_tokens, output_tokens)
        if reservation_id:
            await state.reconcile_budget(reservation_id, actual_cost)
        await _write_audit_log_async(
            tenant_id,
            agent_id,
            session_id,
            "completion_stream",
            "allow",
            {
                "model": model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost_usd": actual_cost,
            },
            reservation_id,
        )


async def _write_audit_log_async(
    tenant_id: str,
    agent_id: str,
    session_id: str,
    event_type: str,
    decision: str,
    payload: dict[str, Any],
    reservation_id: str | None = None,
) -> None:
    """Write immutable audit log entry. Runs in background (non-blocking)."""
    async with SessionLocal() as session:
        audit = AuditLog(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            agent_id=agent_id,
            session_id=session_id,
            event_type=event_type,
            decision=decision,
            payload={
                **payload,
                "reservation_id": reservation_id,
            },
        )
        session.add(audit)
        await session.commit()
