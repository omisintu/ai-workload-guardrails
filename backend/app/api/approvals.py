"""API endpoints for tool approval workflows."""

import uuid
from datetime import datetime
from typing import Literal, Callable, AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db import ToolApprovalRequest, AuditLog, Tenant
from app.services.tool_guardrail import ToolGuardrail

router = APIRouter(prefix="/v1/approvals", tags=["approvals"])

# Placeholder for DI - will be populated from main.py
_get_db_func: Callable[[], AsyncGenerator[AsyncSession, None]] | None = None


def set_get_db_dependency(get_db_func: Callable[[], AsyncGenerator[AsyncSession, None]]):
    """Set the database dependency injection function."""
    global _get_db_func
    _get_db_func = get_db_func


async def get_db() -> AsyncSession:
    """Get database session dependency - delegates to injected function."""
    if _get_db_func is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database not initialized",
        )
    async for session in _get_db_func():
        return session


class ApprovalResponse(BaseModel):
    """Response for a tool approval request."""
    id: str
    tenant_id: str
    agent_id: str
    request_id: str
    tool_call_id: str
    tool_name: str
    tool_arguments: dict
    status: str  # PENDING | APPROVED | REJECTED | EXPIRED
    created_at: str
    expires_at: str
    reviewed_by: str | None = None
    reviewed_at: str | None = None


class ResolveApprovalRequest(BaseModel):
    """Payload to resolve an approval request."""
    decision: Literal["APPROVED", "REJECTED"]
    reviewer: str  # Email or user ID


def _approval_to_response(approval: ToolApprovalRequest) -> ApprovalResponse:
    """Convert database model to API response."""
    return ApprovalResponse(
        id=str(approval.id),
        tenant_id=str(approval.tenant_id),
        agent_id=approval.agent_id,
        request_id=approval.request_id,
        tool_call_id=approval.tool_call_id,
        tool_name=approval.tool_name,
        tool_arguments=approval.tool_arguments,
        status=approval.status,
        created_at=approval.created_at.isoformat() if approval.created_at else "",
        expires_at=approval.expires_at.isoformat() if approval.expires_at else "",
        reviewed_by=approval.reviewed_by,
        reviewed_at=approval.reviewed_at.isoformat() if approval.reviewed_at else None,
    )


@router.get("", response_model=list[ApprovalResponse])
@router.get("/", response_model=list[ApprovalResponse])
async def list_all_approvals(db: AsyncSession = Depends(get_db)) -> list[ApprovalResponse]:
    """
    GET /v1/approvals
    
    Retrieve all approval requests (pending and historical).
    Used by the Next.js dashboard approval queue.
    """
    result = await db.execute(
        select(ToolApprovalRequest).order_by(ToolApprovalRequest.created_at.desc())
    )
    approvals = result.scalars().all()
    return [_approval_to_response(a) for a in approvals]


@router.get("/{approval_id}", response_model=ApprovalResponse)
async def get_approval_status(
    approval_id: str,
    db: AsyncSession = Depends(get_db),
) -> ApprovalResponse:
    """
    GET /v1/approvals/{approval_id}
    
    Retrieve the status of a tool approval request.
    Returns: approval details including current status.
    """
    result = await db.execute(
        select(ToolApprovalRequest).where(ToolApprovalRequest.id == uuid.UUID(approval_id))
    )
    approval = result.scalars().first()

    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Approval request not found: {approval_id}",
        )

    return _approval_to_response(approval)


@router.post("/{approval_id}/resolve", response_model=ApprovalResponse)
async def resolve_approval(
    approval_id: str,
    payload: ResolveApprovalRequest,
    db: AsyncSession = Depends(get_db),
) -> ApprovalResponse:
    """
    POST /v1/approvals/{approval_id}/resolve
    
    Resolve an approval request (approve or reject).
    Compatible with both Next.js UI and Slack interactive payloads.
    
    Request:
        {
            "decision": "APPROVED" | "REJECTED",
            "reviewer": "user@company.com"
        }
    
    Response:
        {
            "id": "...",
            "status": "APPROVED" | "REJECTED",
            "reviewed_by": "user@company.com",
            "reviewed_at": "ISO timestamp"
        }
    """
    # Fetch the approval request
    result = await db.execute(
        select(ToolApprovalRequest).where(ToolApprovalRequest.id == uuid.UUID(approval_id))
    )
    approval = result.scalars().first()

    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Approval request not found: {approval_id}",
        )

    # Update status and reviewer
    approval.status = payload.decision
    approval.reviewed_by = payload.reviewer
    approval.reviewed_at = datetime.utcnow()

    # Create audit log for the approval resolution
    audit_log = AuditLog(
        id=uuid.uuid4(),
        tenant_id=approval.tenant_id,
        agent_id=approval.agent_id,
        session_id=approval.request_id,
        event_type="approval_resolved",
        decision=payload.decision,
        payload={
            "approval_id": str(approval.id),
            "tool_name": approval.tool_name,
            "decision": payload.decision,
            "reviewer": payload.reviewer,
            "tool_arguments": approval.tool_arguments,
        },
    )
    db.add(approval)
    db.add(audit_log)
    await db.commit()

    return _approval_to_response(approval)

