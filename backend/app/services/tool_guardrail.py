"""Tool-call guardrails service for human-in-the-loop approval."""

import json
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.db import ToolApprovalRequest
from app.services.policy_engine import PolicyConfig

logger = get_logger(__name__)


class ToolCallEvaluationResult:
    """Result of tool-call policy evaluation."""
    
    class Decision:
        ALLOW = "ALLOW"
        DENY = "DENY"
        REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    
    def __init__(
        self,
        decision: str,
        reason: str | None = None,
        approval_id: str | None = None,
    ):
        self.decision = decision
        self.reason = reason
        self.approval_id = approval_id  # UUID if REQUIRE_APPROVAL


class ToolGuardrail:
    """Evaluate tool calls against policy."""
    
    def __init__(self, approval_ttl_seconds: int = 3600):
        self.approval_ttl_seconds = approval_ttl_seconds
    
    def evaluate(
        self,
        policy: PolicyConfig | None,
        tool_name: str,
        tool_arguments: dict[str, Any],
    ) -> tuple[str, str | None]:
        """
        Evaluate if tool call is allowed, blocked, or requires approval.
        Returns: (decision, reason)
        
        decision: ALLOW | DENY | REQUIRE_APPROVAL
        reason: explanation if not ALLOW
        """
        if policy is None:
            return "DENY", "no_active_policy"
        
        # Check if tool is blocked
        if tool_name in policy.blocked_tools:
            return "DENY", f"tool_blocked: {tool_name}"
        
        # Check approval rules
        for rule in policy.approval_required_rules:
            if self._matches_approval_rule(tool_name, tool_arguments, rule):
                return "REQUIRE_APPROVAL", f"approval_required_for_{tool_name}"
        
        return "ALLOW", None
    
    def _matches_approval_rule(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        rule: "ToolPolicy",  # From policy_engine.py
    ) -> bool:
        """Check if tool call matches an approval rule."""
        if rule.tool_name != tool_name:
            return False
        
        if rule.argument is None:
            # Tool name alone triggers approval
            return True
        
        # Check argument threshold
        if rule.argument not in arguments:
            return False
        
        arg_value = arguments[rule.argument]
        threshold = rule.threshold
        operator = rule.operator
        
        if threshold is None or operator is None:
            return False
        
        try:
            arg_numeric = float(arg_value)
        except (TypeError, ValueError):
            return False
        
        # Evaluate comparison
        if operator == ">":
            return arg_numeric > threshold
        elif operator == "<":
            return arg_numeric < threshold
        elif operator == ">=":
            return arg_numeric >= threshold
        elif operator == "<=":
            return arg_numeric <= threshold
        elif operator == "==":
            return arg_numeric == threshold
        elif operator == "!=":
            return arg_numeric != threshold
        
        return False
    
    async def create_approval_request(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        agent_id: str,
        request_id: str,
        tool_call_id: str,
        tool_name: str,
        tool_arguments: dict[str, Any],
    ) -> uuid.UUID:
        """Create a new tool approval request."""
        approval = ToolApprovalRequest(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            agent_id=agent_id,
            request_id=request_id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            tool_arguments=tool_arguments,
            status="PENDING",
            expires_at=datetime.utcnow() + timedelta(seconds=self.approval_ttl_seconds),
        )
        session.add(approval)
        await session.flush()
        
        logger.info(
            "created_tool_approval",
            extra={
                "approval_id": str(approval.id),
                "tenant_id": str(tenant_id),
                "tool_name": tool_name,
            },
        )
        
        return approval.id
    
    async def get_approval_request(
        self,
        session: AsyncSession,
        approval_id: uuid.UUID,
    ) -> ToolApprovalRequest | None:
        """Retrieve an approval request by ID."""
        from sqlalchemy import select
        
        result = await session.execute(
            select(ToolApprovalRequest).where(ToolApprovalRequest.id == approval_id)
        )
        return result.scalar_one_or_none()
    
    async def resolve_approval_request(
        self,
        session: AsyncSession,
        approval_id: uuid.UUID,
        decision: str,  # APPROVED | REJECTED
        reviewer: str,
    ) -> bool:
        """
        Resolve an approval request.
        Returns: True if successful, False if approval not found or already resolved
        """
        approval = await self.get_approval_request(session, approval_id)
        
        if not approval:
            logger.warning(f"approval_not_found: {approval_id}")
            return False
        
        if approval.status != "PENDING":
            logger.warning(
                f"approval_already_resolved: {approval_id}, status={approval.status}"
            )
            return False
        
        approval.status = decision
        approval.reviewed_by = reviewer
        approval.reviewed_at = datetime.utcnow()
        
        await session.flush()
        
        logger.info(
            "resolved_tool_approval",
            extra={
                "approval_id": str(approval.id),
                "decision": decision,
                "reviewer": reviewer,
            },
        )
        
        return True
    
    async def list_pending_approvals(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
    ) -> list[ToolApprovalRequest]:
        """List all pending approval requests for a tenant."""
        from sqlalchemy import select
        
        result = await session.execute(
            select(ToolApprovalRequest)
            .where(ToolApprovalRequest.tenant_id == tenant_id)
            .where(ToolApprovalRequest.status == "PENDING")
            .order_by(ToolApprovalRequest.created_at.desc())
        )
        return result.scalars().all()
    
    async def cleanup_expired_approvals(
        self,
        session: AsyncSession,
    ) -> int:
        """Mark expired approval requests as EXPIRED. Returns count."""
        from sqlalchemy import select, update
        
        now = datetime.utcnow()
        
        # Find expired PENDING approvals
        result = await session.execute(
            update(ToolApprovalRequest)
            .where(ToolApprovalRequest.status == "PENDING")
            .where(ToolApprovalRequest.expires_at < now)
            .values(status="EXPIRED")
        )
        
        count = result.rowcount
        
        if count > 0:
            logger.info(f"expired_tool_approvals: {count}")
        
        return count
