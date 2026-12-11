"""AWS STS credential issuance endpoint."""

import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from app.core.config import get_settings
from app.models.db import AuditLog, Policy, SessionLocal, Tenant, hash_api_key
from app.services.alerting import send_slack_alert
from app.services.guardrail_state import GuardrailState
from app.services.sts_guardrail import issue_aws_credentials

router = APIRouter(prefix="/v1", tags=["aws"])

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


@router.post("/aws/credentials", response_model=None)
async def issue_aws_credentials_endpoint(
    request: Request,
    authorization: str = Header(None),
    x_tenant_id: str = Header(None),
    x_agent_id: str = Header(None),
    x_session_id: str = Header(None),
) -> dict[str, Any]:
    """
    Issue scoped AWS STS temporary credentials for an agent.

    Requires policy authorization, session not locked, and remaining budget.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    if not x_tenant_id or not x_agent_id or not x_session_id:
        raise HTTPException(status_code=400, detail="Missing required headers: X-Tenant-ID, X-Agent-ID, X-Session-ID")

    gateway_key = authorization[7:]
    request_body = await request.json()
    role_arn = request_body.get("role_arn")
    duration_seconds = request_body.get("duration_seconds", 900)

    if not role_arn:
        raise HTTPException(status_code=400, detail="Missing required field: role_arn")

    reservation_id = str(uuid.uuid4())

    try:
        await _authenticate_gateway_key(gateway_key, x_tenant_id)
        policy, tenant_id = await _load_policy(x_tenant_id, x_agent_id)

        state = await get_guardrail_state()
        allowed, reason, credentials = await issue_aws_credentials(
            state, policy, x_tenant_id, x_agent_id, x_session_id, role_arn, duration_seconds
        )

        if not allowed:
            # Log denial and send alert
            await _write_audit_log_async(
                x_tenant_id, x_agent_id, x_session_id, "sts_credential_denied", "deny", {"reason": reason}, reservation_id
            )
            await send_slack_alert(
                x_tenant_id,
                x_agent_id,
                x_session_id,
                f"STS Credential Denied ({reason})",
                {"role_arn": role_arn, "reason": reason},
            )
            raise HTTPException(status_code=403, detail={"error": reason})

        # Log successful issuance
        await _write_audit_log_async(
            x_tenant_id,
            x_agent_id,
            x_session_id,
            "sts_credential_issued",
            "allow",
            {
                "role_arn": role_arn,
                "duration_seconds": duration_seconds,
                "expiration": credentials.get("expiration"),
            },
            reservation_id,
        )

        # Return credentials
        return {
            "access_key_id": credentials["access_key_id"],
            "secret_access_key": credentials["secret_access_key"],
            "session_token": credentials["session_token"],
            "expiration": credentials["expiration"],
        }

    except HTTPException:
        raise
    except Exception as e:
        await _write_audit_log_async(
            x_tenant_id, x_agent_id, x_session_id, "sts_error", "error", {"error": str(e)}, reservation_id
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

    from app.services.policy_engine import PolicyConfig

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
            policy_config = PolicyConfig.model_validate(policy.config)

        return policy_config, tenant_id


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
