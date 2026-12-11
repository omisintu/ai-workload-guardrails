"""
Tests for Redis connection resilience module.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.redis_resilience import ResilientRedisConnection


@pytest.mark.asyncio
async def test_resilient_redis_initialization():
    """Test ResilientRedisConnection initialization."""
    conn = ResilientRedisConnection("redis://localhost:6379")
    assert conn.redis_url == "redis://localhost:6379"
    assert conn.max_retries == 3
    assert conn.retry_backoff == 1.0
    assert conn.health_check_interval == 30
    assert conn.client is None
    assert conn.is_healthy is False


@pytest.mark.asyncio
async def test_resilient_redis_custom_config():
    """Test ResilientRedisConnection with custom configuration."""
    conn = ResilientRedisConnection(
        "redis://localhost:6379",
        max_retries=5,
        retry_backoff=2.0,
        health_check_interval=60,
    )
    assert conn.max_retries == 5
    assert conn.retry_backoff == 2.0
    assert conn.health_check_interval == 60


@pytest.mark.asyncio
async def test_health_check_unavailable():
    """Test health check when client is not initialized."""
    conn = ResilientRedisConnection("redis://localhost:6379")
    result = await conn.health_check()
    assert result["status"] == "unavailable"
    assert result["details"]["reason"] == "Client not initialized"
    assert conn.is_healthy is False


@pytest.mark.asyncio
async def test_close_connection():
    """Test closing Redis connection."""
    conn = ResilientRedisConnection("redis://localhost:6379")
    # Mock client
    mock_client = AsyncMock()
    conn.client = mock_client
    conn.is_healthy = True

    await conn.close()
    mock_client.close.assert_called_once()
    assert conn.client is None
    assert conn.is_healthy is False


@pytest.mark.asyncio
async def test_consecutive_failures_tracking():
    """Test consecutive failure tracking."""
    conn = ResilientRedisConnection("redis://localhost:6379")
    assert conn.consecutive_failures == 0

    conn.consecutive_failures += 1
    assert conn.consecutive_failures == 1

    conn.consecutive_failures = 0
    assert conn.consecutive_failures == 0
