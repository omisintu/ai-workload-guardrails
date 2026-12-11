"""
Enhanced rate limiting service with tenant and agent-level limits.
Uses Redis for distributed rate limit tracking across multiple gateway instances.
"""

from typing import Optional, Dict, Tuple
from datetime import datetime, timedelta
import hashlib

from redis.asyncio import Redis
from app.core.logging import get_logger

logger = get_logger(__name__)


class EnhancedRateLimiter:
    """
    Enhanced rate limiter supporting multiple limit windows and scopes.
    Uses Redis sorted sets for sliding window rate limiting.
    """

    def __init__(self, redis_client: Redis):
        self.redis = redis_client
        self.prefix = "ratelimit:"

    def _make_key(self, scope: str, identifier: str, window: str = "minute") -> str:
        """Create a Redis key for a rate limit scope."""
        return f"{self.prefix}{scope}:{identifier}:{window}"

    async def check_limit(
        self,
        tenant_id: str,
        agent_id: Optional[str] = None,
        session_id: Optional[str] = None,
        limits: Optional[Dict[str, int]] = None,
    ) -> Tuple[bool, Dict[str, int], str]:
        """
        Check if a request is within rate limits.
        
        Returns:
            (allowed: bool, remaining: dict, reason: str)
            - allowed: True if request should be allowed
            - remaining: Dict with remaining counts for each scope
            - reason: Explanation if blocked
        """
        if limits is None:
            limits = {
                "tenant": 1000,  # 1000 req/min per tenant
                "agent": 100,    # 100 req/min per agent
                "session": 50,   # 50 req/min per session
            }

        now = datetime.utcnow().timestamp()
        window_start = now - 60  # 1-minute sliding window

        remaining = {}
        blocked_reason = None

        # Check tenant limit
        if "tenant" in limits:
            tenant_key = self._make_key("tenant", tenant_id)
            await self.redis.zremrangebyscore(tenant_key, 0, window_start)
            count = await self.redis.zcard(tenant_key)
            remaining["tenant"] = max(0, limits["tenant"] - count)

            if count >= limits["tenant"]:
                blocked_reason = f"Tenant rate limit exceeded: {count}/{limits['tenant']} requests in last minute"

        # Check agent limit (if applicable)
        if agent_id and "agent" in limits and not blocked_reason:
            agent_key = self._make_key("agent", f"{tenant_id}:{agent_id}")
            await self.redis.zremrangebyscore(agent_key, 0, window_start)
            count = await self.redis.zcard(agent_key)
            remaining["agent"] = max(0, limits["agent"] - count)

            if count >= limits["agent"]:
                blocked_reason = f"Agent rate limit exceeded: {count}/{limits['agent']} requests in last minute"

        # Check session limit (if applicable)
        if session_id and "session" in limits and not blocked_reason:
            session_key = self._make_key("session", f"{tenant_id}:{agent_id or 'none'}:{session_id}")
            await self.redis.zremrangebyscore(session_key, 0, window_start)
            count = await self.redis.zcard(session_key)
            remaining["session"] = max(0, limits["session"] - count)

            if count >= limits["session"]:
                blocked_reason = f"Session rate limit exceeded: {count}/{limits['session']} requests in last minute"

        allowed = blocked_reason is None
        reason = blocked_reason or "within limits"

        logger.debug(
            "Rate limit check",
            extra={
                "tenant_id": tenant_id,
                "agent_id": agent_id,
                "session_id": session_id,
                "allowed": allowed,
                "remaining": remaining,
                "reason": reason,
            }
        )

        return allowed, remaining, reason

    async def record_request(
        self,
        tenant_id: str,
        agent_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> None:
        """
        Record a request in rate limit counters.
        Call this after check_limit returns True.
        """
        now = datetime.utcnow().timestamp()
        
        # Record at tenant level
        tenant_key = self._make_key("tenant", tenant_id)
        await self.redis.zadd(tenant_key, {str(now): now})
        await self.redis.expire(tenant_key, 60)  # Expire after 1 minute

        # Record at agent level
        if agent_id:
            agent_key = self._make_key("agent", f"{tenant_id}:{agent_id}")
            await self.redis.zadd(agent_key, {str(now): now})
            await self.redis.expire(agent_key, 60)

        # Record at session level
        if session_id:
            session_key = self._make_key("session", f"{tenant_id}:{agent_id or 'none'}:{session_id}")
            await self.redis.zadd(session_key, {str(now): now})
            await self.redis.expire(session_key, 60)

    async def get_remaining(
        self,
        tenant_id: str,
        agent_id: Optional[str] = None,
        session_id: Optional[str] = None,
        limits: Optional[Dict[str, int]] = None,
    ) -> Dict[str, int]:
        """Get current remaining counts for all scopes."""
        _, remaining, _ = await self.check_limit(tenant_id, agent_id, session_id, limits)
        return remaining

    async def reset_tenant_limit(self, tenant_id: str) -> None:
        """Reset rate limit for a tenant (admin operation)."""
        await self.redis.delete(self._make_key("tenant", tenant_id))
        logger.info("Tenant rate limit reset", extra={"tenant_id": tenant_id})

    async def reset_agent_limit(self, tenant_id: str, agent_id: str) -> None:
        """Reset rate limit for an agent."""
        await self.redis.delete(self._make_key("agent", f"{tenant_id}:{agent_id}"))
        logger.info(
            "Agent rate limit reset",
            extra={"tenant_id": tenant_id, "agent_id": agent_id}
        )

    async def reset_session_limit(self, tenant_id: str, agent_id: str, session_id: str) -> None:
        """Reset rate limit for a session."""
        await self.redis.delete(
            self._make_key("session", f"{tenant_id}:{agent_id}:{session_id}")
        )
        logger.info(
            "Session rate limit reset",
            extra={"tenant_id": tenant_id, "agent_id": agent_id, "session_id": session_id}
        )
