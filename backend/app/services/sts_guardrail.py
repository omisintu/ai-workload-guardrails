"""AWS STS credential issuer with policy enforcement and session validation."""

import uuid
from datetime import datetime, timedelta
from typing import Any

import boto3
from botocore.exceptions import ClientError

from app.services.guardrail_state import GuardrailState
from app.services.policy_engine import PolicyConfig


class STSCredentialError(Exception):
    """Raised when STS credential issuance is denied."""

    pass


async def issue_aws_credentials(
    state: GuardrailState,
    policy: PolicyConfig | None,
    tenant_id: str,
    agent_id: str,
    session_id: str,
    role_arn: str,
    duration_seconds: int = 900,
) -> tuple[bool, str, dict[str, Any] | None]:
    """
    Issue scoped AWS STS temporary credentials for an agent.

    Returns: (allowed: bool, reason: str, credentials: dict or None)

    Credentials dict contains:
        - access_key_id
        - secret_access_key
        - session_token
        - expiration (ISO 8601 string)
    """
    # Normalize duration (max 15 minutes = 900 seconds)
    duration_seconds = min(duration_seconds, 900)

    # 1. Validate policy permits role_arn
    if not policy:
        return False, "no_policy", None

    allowed_role_arns = policy.allowed_aws_role_arns or []
    if allowed_role_arns and role_arn not in allowed_role_arns:
        return False, "role_arn_not_allowed", None

    # 2. Check session NOT tripped by circuit breaker
    # If circuit breaker is tripped, session is locked
    is_locked = await state.is_session_locked(session_id)
    if is_locked:
        return False, "session_locked", None

    # 3. Check remaining budget > $0
    # For credential issuance, we check if session has any budget left
    # (Credentials themselves are free; they enable work that consumes budget)
    daily_key = f"budget:daily:{tenant_id}"
    monthly_key = f"budget:monthly:{tenant_id}"
    session_key = f"budget:session:{tenant_id}:{agent_id}:{session_id}"

    daily_remaining = await state.redis_client.get(daily_key)
    monthly_remaining = await state.redis_client.get(monthly_key)
    session_remaining = await state.redis_client.get(session_key)

    daily_remaining = float(daily_remaining) if daily_remaining else policy.daily_budget_usd or float("inf")
    monthly_remaining = float(monthly_remaining) if monthly_remaining else policy.monthly_budget_usd or float("inf")
    session_remaining = float(session_remaining) if session_remaining else policy.max_session_cost_usd or float("inf")

    if daily_remaining <= 0:
        return False, "daily_budget_exhausted", None
    if monthly_remaining <= 0:
        return False, "monthly_budget_exhausted", None
    if session_remaining <= 0:
        return False, "session_budget_exhausted", None

    # 4. Assume role via STS with session tags
    try:
        sts_client = boto3.client("sts")

        # Deterministic role session name: tenant-agent-session (truncate to 64 chars)
        role_session_name = f"{tenant_id[:8]}-{agent_id[:16]}-{session_id[:20]}"[:64]

        # Session tags for ABAC (attribute-based access control)
        session_tags = [
            {"Key": "tenant_id", "Value": tenant_id},
            {"Key": "agent_id", "Value": agent_id},
            {"Key": "session_id", "Value": session_id},
            {"Key": "issued_at", "Value": datetime.utcnow().isoformat()},
        ]

        response = sts_client.assume_role(
            RoleArn=role_arn,
            RoleSessionName=role_session_name,
            DurationSeconds=duration_seconds,
            Tags=session_tags,
        )

        # Extract credentials
        credentials = response["Credentials"]
        credentials_dict = {
            "access_key_id": credentials["AccessKeyId"],
            "secret_access_key": credentials["SecretAccessKey"],
            "session_token": credentials["SessionToken"],
            "expiration": credentials["Expiration"].isoformat(),
        }

        return True, "credential_issued", credentials_dict

    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "unknown_error")
        return False, f"sts_error_{error_code}", None


async def verify_session_state(
    state: GuardrailState,
    tenant_id: str,
    agent_id: str,
    session_id: str,
) -> tuple[bool, str]:
    """
    Verify session is not locked and has budget remaining.

    Returns: (allowed: bool, reason: str)
    """
    # Check circuit breaker
    is_locked = await state.is_session_locked(session_id)
    if is_locked:
        return False, "session_locked"

    # Check budget
    session_key = f"budget:session:{tenant_id}:{agent_id}:{session_id}"
    session_remaining = await state.redis_client.get(session_key)
    session_remaining = float(session_remaining) if session_remaining else None

    if session_remaining is not None and session_remaining <= 0:
        return False, "session_budget_exhausted"

    return True, "allowed"
