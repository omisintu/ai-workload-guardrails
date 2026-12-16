"""
Control plane admin APIs for policy management, metrics, and audit logs.

Endpoints:
  - GET/POST /v1/admin/policies
  - GET/PATCH /v1/admin/policies/{policy_id}
  - DELETE /v1/admin/policies/{policy_id}
  - GET /v1/admin/metrics/summary
  - GET /v1/admin/audit-logs
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Callable
from uuid import UUID

import hashlib
from fastapi import APIRouter, Depends, HTTPException, Header, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db import AuditLog, Policy, Tenant, ApiKey

router = APIRouter(prefix="/v1/admin", tags=["admin"])

# Global DB dependency injector - will be set by main.py
_get_db: Callable | None = None

def set_get_db_dependency(get_db: Callable) -> None:
    """Set the get_db dependency for this router."""
    global _get_db
    _get_db = get_db

async def get_db_admin() -> AsyncSession:
    """Get database session dependency for admin routes."""
    if _get_db is None:
        raise RuntimeError("Admin router not initialized - get_db not set")
    # _get_db is an async generator function, so we need to iterate it
    async for session in _get_db():
        yield session


class PolicyConfig(BaseModel):
    """Policy configuration schema."""

    enforcement_mode: str
    daily_budget_usd: float
    monthly_budget_usd: float
    max_session_cost_usd: float
    max_iterations: int
    max_identical_calls: int
    allowed_models: List[str]
    allowed_aws_role_arns: List[str]


class PolicyCreateRequest(BaseModel):
    """Create policy request."""

    name: str
    config: PolicyConfig
    active: bool = True


class PolicyUpdateRequest(BaseModel):
    """Update policy request."""

    name: str | None = None
    config: PolicyConfig | None = None
    active: bool | None = None


class PolicyResponse(BaseModel):
    """Policy response."""

    id: UUID
    tenant_id: UUID
    name: str
    config: Dict[str, Any]
    active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MetricsSummary(BaseModel):
    """Metrics summary response."""

    total_requests_today: int
    allowed_requests_today: int
    blocked_requests_today: int
    shadow_violations_today: int
    total_spend_today_usd: float
    total_spend_month_usd: float
    active_tripped_sessions: int
    sts_credentials_issued_today: int
    policies_count: int
    tenants_count: int


class AuditLogEntry(BaseModel):
    """Audit log entry response."""

    id: UUID
    tenant_id: UUID
    agent_id: str | None
    session_id: str | None
    event_type: str
    payload: Dict[str, Any] | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuditLogResponse(BaseModel):
    """Paginated audit log response."""

    items: List[AuditLogEntry]
    total: int
    page: int
    page_size: int
    total_pages: int


async def require_admin_key(
    authorization: str = Header(...), db: AsyncSession = Depends(get_db_admin)
) -> Tenant:
    """
    Validate admin API key (Bearer token) and return tenant.

    For MVP, we use the same API key validation as gateway.
    In production, could have separate admin API keys with elevated permissions.
    """
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")

    key = authorization.replace("Bearer ", "")
    key_hash = hashlib.sha256(key.encode()).hexdigest()

    # Query API key
    result = await db.execute(
        select(ApiKey).where(ApiKey.key_hash == key_hash).limit(1)
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(status_code=401, detail="Invalid API key")

    # Load tenant
    result = await db.execute(select(Tenant).where(Tenant.id == api_key.tenant_id))
    tenant = result.scalar_one_or_none()

    if not tenant:
        raise HTTPException(status_code=401, detail="Tenant not found")

    return tenant


@router.post("/policies", response_model=PolicyResponse)
async def create_policy(
    request: PolicyCreateRequest,
    tenant: Tenant = Depends(require_admin_key),
    db: AsyncSession = Depends(get_db_admin),
) -> Dict[str, Any]:
    """Create a new policy for the tenant."""
    policy = Policy(
        tenant_id=tenant.id,
        name=request.name,
        config=request.config.model_dump(),
        active=request.active,
    )
    db.add(policy)
    await db.commit()
    await db.refresh(policy)
    return policy


@router.get("/policies", response_model=List[PolicyResponse])
async def list_policies(
    tenant: Tenant = Depends(require_admin_key),
    db: AsyncSession = Depends(get_db_admin),
) -> List[Policy]:
    """List all policies for the tenant."""
    result = await db.execute(
        select(Policy).where(Policy.tenant_id == tenant.id).order_by(desc(Policy.created_at))
    )
    return result.scalars().all()


@router.get("/policies/{policy_id}", response_model=PolicyResponse)
async def get_policy(
    policy_id: UUID,
    tenant: Tenant = Depends(require_admin_key),
    db: AsyncSession = Depends(get_db_admin),
) -> Policy:
    """Get a specific policy."""
    result = await db.execute(
        select(Policy).where(
            and_(Policy.id == policy_id, Policy.tenant_id == tenant.id)
        )
    )
    policy = result.scalar_one_or_none()

    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")

    return policy


@router.patch("/policies/{policy_id}", response_model=PolicyResponse)
async def update_policy(
    policy_id: UUID,
    request: PolicyUpdateRequest,
    tenant: Tenant = Depends(require_admin_key),
    db: AsyncSession = Depends(get_db_admin),
) -> Policy:
    """Update a policy."""
    result = await db.execute(
        select(Policy).where(
            and_(Policy.id == policy_id, Policy.tenant_id == tenant.id)
        )
    )
    policy = result.scalar_one_or_none()

    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")

    if request.name:
        policy.name = request.name
    if request.config:
        policy.config = request.config.model_dump()
    if request.active is not None:
        policy.active = request.active

    policy.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(policy)

    return policy


@router.delete("/policies/{policy_id}")
async def delete_policy(
    policy_id: UUID,
    tenant: Tenant = Depends(require_admin_key),
    db: AsyncSession = Depends(get_db_admin),
) -> Dict[str, str]:
    """Soft delete a policy."""
    result = await db.execute(
        select(Policy).where(
            and_(Policy.id == policy_id, Policy.tenant_id == tenant.id)
        )
    )
    policy = result.scalar_one_or_none()

    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")

    policy.active = False
    policy.updated_at = datetime.utcnow()
    await db.commit()

    return {"message": "Policy deleted"}


@router.get("/metrics/summary", response_model=MetricsSummary)
async def get_metrics_summary(
    tenant: Tenant = Depends(require_admin_key),
    db: AsyncSession = Depends(get_db_admin),
) -> Dict[str, Any]:
    """Get metrics summary for the tenant."""
    today = datetime.utcnow().date()
    start_of_month = today.replace(day=1)

    # Total requests today
    result = await db.execute(
        select(func.count(AuditLog.id)).where(
            and_(
                AuditLog.tenant_id == tenant.id,
                func.date(AuditLog.created_at) == today,
            )
        )
    )
    total_requests_today = result.scalar() or 0

    # Allowed requests today (count by decision field)
    result = await db.execute(
        select(func.count(AuditLog.id)).where(
            and_(
                AuditLog.tenant_id == tenant.id,
                func.date(AuditLog.created_at) == today,
                AuditLog.decision == "allow",
            )
        )
    )
    allowed_requests_today = result.scalar() or 0

    # Blocked requests today
    result = await db.execute(
        select(func.count(AuditLog.id)).where(
            and_(
                AuditLog.tenant_id == tenant.id,
                func.date(AuditLog.created_at) == today,
                AuditLog.decision == "deny",
            )
        )
    )
    blocked_requests_today = result.scalar() or 0

    # Shadow violations today
    result = await db.execute(
        select(func.count(AuditLog.id)).where(
            and_(
                AuditLog.tenant_id == tenant.id,
                func.date(AuditLog.created_at) == today,
                AuditLog.event_type == "shadow_violation",
            )
        )
    )
    shadow_violations_today = result.scalar() or 0

    # For now, skip cost calculations since payload might be null
    # These would query the JSONB cost_usd field when properly populated
    total_spend_today_usd = 0.0
    total_spend_month_usd = 0.0

    # Active tripped sessions (would query Redis in real impl)
    active_tripped_sessions = 0

    # STS credentials issued today
    result = await db.execute(
        select(func.count(AuditLog.id)).where(
            and_(
                AuditLog.tenant_id == tenant.id,
                func.date(AuditLog.created_at) == today,
                AuditLog.event_type == "sts_credentials_issued",
            )
        )
    )
    sts_credentials_issued_today = result.scalar() or 0

    # Policies count
    result = await db.execute(
        select(func.count(Policy.id)).where(
            and_(Policy.tenant_id == tenant.id, Policy.active == True)
        )
    )
    policies_count = result.scalar() or 0

    # Tenants count (for multi-tenant perspective)
    result = await db.execute(select(func.count(Tenant.id)))
    tenants_count = result.scalar() or 0

    return {
        "total_requests_today": total_requests_today,
        "allowed_requests_today": allowed_requests_today,
        "blocked_requests_today": blocked_requests_today,
        "shadow_violations_today": shadow_violations_today,
        "total_spend_today_usd": total_spend_today_usd,
        "total_spend_month_usd": total_spend_month_usd,
        "active_tripped_sessions": active_tripped_sessions,
        "sts_credentials_issued_today": sts_credentials_issued_today,
        "policies_count": policies_count,
        "tenants_count": tenants_count,
    }


@router.get("/audit-logs", response_model=AuditLogResponse)
async def get_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    event_type: str | None = Query(None),
    agent_id: UUID | None = Query(None),
    session_id: UUID | None = Query(None),
    days_back: int | None = Query(None, ge=1),
    tenant: Tenant = Depends(require_admin_key),
    db: AsyncSession = Depends(get_db_admin),
) -> Dict[str, Any]:
    """Get paginated and filterable audit logs."""
    query = select(AuditLog).where(AuditLog.tenant_id == tenant.id)

    if event_type:
        query = query.where(AuditLog.event_type == event_type)
    if agent_id:
        query = query.where(AuditLog.agent_id == agent_id)
    if session_id:
        query = query.where(AuditLog.session_id == session_id)
    if days_back:
        cutoff = datetime.utcnow() - timedelta(days=days_back)
        query = query.where(AuditLog.created_at >= cutoff)

    # Total count
    result = await db.execute(select(func.count(AuditLog.id)).select_from(query.subquery()))
    total = result.scalar() or 0

    # Paginated results
    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(desc(AuditLog.created_at))
        .offset(offset)
        .limit(page_size)
    )
    items = result.scalars().all()

    total_pages = (total + page_size - 1) // page_size

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }
