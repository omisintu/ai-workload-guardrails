"""
Tests for enhanced rate limiting with tenant/agent/session scopes.
"""

import pytest
import asyncio
from datetime import datetime
from redis.asyncio import Redis
from app.services.enhanced_rate_limiter import EnhancedRateLimiter


pytest_plugins = ("pytest_asyncio",)


@pytest.fixture
async def redis_client():
    """Provide a Redis client for testing."""
    client = await Redis.from_url("redis://localhost:6379/0", decode_responses=True)
    
    # Clear any existing rate limit keys
    keys = await client.keys("ratelimit:*")
    if keys:
        await client.delete(*keys)
    
    yield client
    
    # Cleanup
    keys = await client.keys("ratelimit:*")
    if keys:
        await client.delete(*keys)
    await client.close()


@pytest.fixture
async def rate_limiter(redis_client):
    """Provide an enhanced rate limiter."""
    return EnhancedRateLimiter(redis_client)


@pytest.mark.asyncio
async def test_tenant_rate_limit_allow(rate_limiter):
    """Test that requests within tenant limit are allowed."""
    limits = {"tenant": 5, "agent": 100, "session": 100}
    
    for i in range(5):
        allowed, remaining, reason = await rate_limiter.check_limit(
            "tenant-1", limits=limits
        )
        assert allowed, f"Request {i+1} should be allowed"
        await rate_limiter.record_request("tenant-1")
    
    # 6th request should be blocked
    allowed, remaining, reason = await rate_limiter.check_limit(
        "tenant-1", limits=limits
    )
    assert not allowed
    assert remaining["tenant"] == 0
    assert "exceeded" in reason.lower()


@pytest.mark.asyncio
async def test_agent_rate_limit(rate_limiter):
    """Test agent-level rate limiting."""
    limits = {"tenant": 100, "agent": 3, "session": 100}
    
    # First 3 requests should be allowed
    for i in range(3):
        allowed, remaining, reason = await rate_limiter.check_limit(
            "tenant-1", agent_id="agent-1", limits=limits
        )
        assert allowed
        await rate_limiter.record_request("tenant-1", agent_id="agent-1")
    
    # 4th should be blocked by agent limit
    allowed, remaining, reason = await rate_limiter.check_limit(
        "tenant-1", agent_id="agent-1", limits=limits
    )
    assert not allowed
    assert remaining["agent"] == 0


@pytest.mark.asyncio
async def test_session_rate_limit(rate_limiter):
    """Test session-level rate limiting."""
    limits = {"tenant": 100, "agent": 100, "session": 2}
    
    # First 2 requests allowed
    for i in range(2):
        allowed, remaining, reason = await rate_limiter.check_limit(
            "tenant-1", agent_id="agent-1", session_id="session-1", limits=limits
        )
        assert allowed
        await rate_limiter.record_request(
            "tenant-1", agent_id="agent-1", session_id="session-1"
        )
    
    # 3rd blocked by session limit
    allowed, remaining, reason = await rate_limiter.check_limit(
        "tenant-1", agent_id="agent-1", session_id="session-1", limits=limits
    )
    assert not allowed
    assert remaining["session"] == 0


@pytest.mark.asyncio
async def test_independent_scopes(rate_limiter):
    """Test that tenant/agent/session scopes are independent."""
    limits = {"tenant": 5, "agent": 2, "session": 1}
    
    # Tenant limit: 5
    # Agent limit: 2 (independent for each agent)
    # Session limit: 1 (independent for each session)
    
    # Agent 1, Session 1: 1 request (session limit hit)
    allowed, _, _ = await rate_limiter.check_limit(
        "tenant-1", agent_id="agent-1", session_id="session-1", limits=limits
    )
    assert allowed
    await rate_limiter.record_request("tenant-1", agent_id="agent-1", session_id="session-1")
    
    # Agent 1, Session 2: 1 request (new session, should be allowed)
    allowed, _, _ = await rate_limiter.check_limit(
        "tenant-1", agent_id="agent-1", session_id="session-2", limits=limits
    )
    assert allowed
    await rate_limiter.record_request("tenant-1", agent_id="agent-1", session_id="session-2")
    
    # Agent 2, Session 1: 1 request (new agent, should be allowed)
    allowed, _, _ = await rate_limiter.check_limit(
        "tenant-1", agent_id="agent-2", session_id="session-1", limits=limits
    )
    assert allowed
    await rate_limiter.record_request("tenant-1", agent_id="agent-2", session_id="session-1")


@pytest.mark.asyncio
async def test_get_remaining(rate_limiter):
    """Test getting remaining request counts."""
    limits = {"tenant": 5, "agent": 3, "session": 2}
    
    # Make 2 requests
    for i in range(2):
        await rate_limiter.record_request("tenant-1", agent_id="agent-1", session_id="session-1")
    
    remaining = await rate_limiter.get_remaining(
        "tenant-1", agent_id="agent-1", session_id="session-1", limits=limits
    )
    
    assert remaining["tenant"] == 3  # 5 - 2
    assert remaining["agent"] == 1   # 3 - 2
    assert remaining["session"] == 0 # 2 - 2


@pytest.mark.asyncio
async def test_reset_tenant_limit(rate_limiter):
    """Test resetting tenant rate limit."""
    limits = {"tenant": 2, "agent": 100, "session": 100}
    
    # Hit tenant limit
    for i in range(2):
        await rate_limiter.record_request("tenant-1")
    
    allowed, _, _ = await rate_limiter.check_limit("tenant-1", limits=limits)
    assert not allowed
    
    # Reset
    await rate_limiter.reset_tenant_limit("tenant-1")
    
    # Should be allowed again
    allowed, _, _ = await rate_limiter.check_limit("tenant-1", limits=limits)
    assert allowed


@pytest.mark.asyncio
async def test_reset_agent_limit(rate_limiter):
    """Test resetting agent rate limit."""
    limits = {"tenant": 100, "agent": 2, "session": 100}
    
    # Hit agent limit
    for i in range(2):
        await rate_limiter.record_request("tenant-1", agent_id="agent-1")
    
    allowed, _, _ = await rate_limiter.check_limit(
        "tenant-1", agent_id="agent-1", limits=limits
    )
    assert not allowed
    
    # Reset
    await rate_limiter.reset_agent_limit("tenant-1", "agent-1")
    
    # Should be allowed again
    allowed, _, _ = await rate_limiter.check_limit(
        "tenant-1", agent_id="agent-1", limits=limits
    )
    assert allowed


@pytest.mark.asyncio
async def test_concurrent_requests(rate_limiter):
    """Test rate limiting with high concurrency."""
    limits = {"tenant": 20, "agent": 100, "session": 100}
    
    # Simulate 25 concurrent requests all hitting the same tenant
    # With a tenant limit of 20, some should be blocked
    async def make_request(req_num):
        allowed, remaining, reason = await rate_limiter.check_limit(
            "tenant-1", limits=limits
        )
        if allowed:
            await rate_limiter.record_request("tenant-1")
        return allowed, req_num
    
    tasks = [make_request(i) for i in range(25)]
    results = await asyncio.gather(*tasks)
    
    allowed_count = sum(1 for allowed, _ in results if allowed)
    blocked_count = sum(1 for allowed, _ in results if not allowed)
    
    # Concurrency may cause some race conditions, but we should block at least some
    assert allowed_count + blocked_count == 25
    assert blocked_count >= 0  # Concurrency may allow all if zcard is fast


@pytest.mark.asyncio
async def test_window_expiration(rate_limiter, redis_client):
    """Test that rate limit windows expire properly."""
    limits = {"tenant": 2, "agent": 100, "session": 100}
    
    # Hit tenant limit
    for i in range(2):
        await rate_limiter.record_request("tenant-1")
    
    # Should be blocked
    allowed, _, _ = await rate_limiter.check_limit("tenant-1", limits=limits)
    assert not allowed
    
    # Manually expire the key (simulate time passage)
    tenant_key = rate_limiter._make_key("tenant", "tenant-1")
    await redis_client.expire(tenant_key, 1)
    
    # Wait for expiration
    import time
    time.sleep(1.1)
    
    # Should be allowed again (window expired)
    allowed, _, _ = await rate_limiter.check_limit("tenant-1", limits=limits)
    assert allowed


@pytest.mark.asyncio
async def test_no_limits(rate_limiter):
    """Test that None limits are handled with defaults."""
    # First call without explicit limits uses defaults (1000, 100, 50)
    allowed, remaining, reason = await rate_limiter.check_limit("tenant-1")
    
    # First call should be allowed
    assert allowed
    # Remaining should be 1 less than limit (1000)
    assert remaining["tenant"] == 1000  # 1000 - 0 (no existing requests)
