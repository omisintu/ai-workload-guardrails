"""
Redis connection resilience and monitoring.
Provides automatic reconnection, health checking, and pool management.
"""

from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import asyncio
from redis.asyncio import Redis
from redis.exceptions import ConnectionError, TimeoutError as RedisTimeoutError
from app.core.logging import get_logger

logger = get_logger(__name__)


class ResilientRedisConnection:
    """Manages Redis connection with automatic reconnection and health monitoring."""

    def __init__(
        self,
        redis_url: str,
        max_retries: int = 3,
        retry_backoff: float = 1.0,
        health_check_interval: int = 30,
    ):
        """
        Initialize resilient Redis connection.

        Args:
            redis_url: Redis connection URL
            max_retries: Maximum connection retry attempts
            retry_backoff: Exponential backoff multiplier for retries
            health_check_interval: Health check interval in seconds
        """
        self.redis_url = redis_url
        self.max_retries = max_retries
        self.retry_backoff = retry_backoff
        self.health_check_interval = health_check_interval
        self.client: Optional[Redis] = None
        self.last_health_check: Optional[datetime] = None
        self.consecutive_failures = 0
        self.is_healthy = False

    async def connect(self) -> Optional[Redis]:
        """
        Establish Redis connection with retries.

        Returns:
            Redis client or None if connection failed
        """
        for attempt in range(self.max_retries):
            try:
                self.client = await Redis.from_url(
                    self.redis_url,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_keepalive=True,
                    socket_keepalive_options={
                        1: 1,  # TCP_KEEPIDLE
                        2: 1,  # TCP_KEEPINTVL
                        3: 3,  # TCP_KEEPCNT
                    } if hasattr(Redis, 'socket_keepalive_options') else None,
                )

                # Test connection
                await self.client.ping()
                self.is_healthy = True
                self.consecutive_failures = 0
                logger.info(f"Redis connected successfully (attempt {attempt + 1})")
                return self.client

            except (ConnectionError, RedisTimeoutError, Exception) as e:
                self.consecutive_failures += 1
                wait_time = self.retry_backoff ** attempt
                logger.warning(
                    f"Redis connection failed (attempt {attempt + 1}/{self.max_retries})",
                    extra={
                        "error": str(e),
                        "wait_seconds": wait_time,
                        "consecutive_failures": self.consecutive_failures,
                    }
                )

                if attempt < self.max_retries - 1:
                    await asyncio.sleep(wait_time)
                else:
                    self.is_healthy = False
                    logger.error(
                        "Redis connection failed after all retries",
                        extra={"consecutive_failures": self.consecutive_failures}
                    )

        return None

    async def health_check(self) -> Dict[str, Any]:
        """
        Perform Redis health check.

        Returns:
            Health status and metrics
        """
        now = datetime.utcnow()

        # Check if health check is due
        if (self.last_health_check is not None and
            (now - self.last_health_check).total_seconds() < self.health_check_interval):
            return {
                "status": "healthy" if self.is_healthy else "degraded",
                "skipped": True,
                "last_check": self.last_health_check.isoformat() + "Z",
            }

        self.last_health_check = now
        result = {
            "timestamp": now.isoformat() + "Z",
            "status": "unknown",
            "details": {},
        }

        if not self.client:
            result["status"] = "unavailable"
            result["details"]["reason"] = "Client not initialized"
            self.is_healthy = False
            return result

        try:
            # Ping test
            await self.client.ping()

            # Get server info
            info = await self.client.info()
            result["status"] = "healthy"
            result["details"] = {
                "version": info.get("redis_version"),
                "uptime_seconds": info.get("uptime_in_seconds"),
                "connected_clients": info.get("connected_clients"),
                "used_memory_mb": info.get("used_memory", 0) // 1024 // 1024,
                "total_commands_processed": info.get("total_commands_processed"),
                "instantaneous_ops_per_sec": info.get("instantaneous_ops_per_sec"),
                "keyspace": self._extract_keyspace(info),
            }
            self.is_healthy = True
            self.consecutive_failures = 0

        except (ConnectionError, RedisTimeoutError, Exception) as e:
            self.consecutive_failures += 1
            result["status"] = "unhealthy"
            result["details"]["error"] = str(e)
            result["details"]["consecutive_failures"] = self.consecutive_failures
            self.is_healthy = False

            # Attempt reconnection if failures exceed threshold
            if self.consecutive_failures >= 3:
                logger.warning("Redis health check failed 3 times, attempting reconnect")
                await self.reconnect()

        return result

    async def reconnect(self) -> bool:
        """
        Attempt to reconnect to Redis.

        Returns:
            True if reconnection successful, False otherwise
        """
        try:
            if self.client:
                await self.client.close()
        except Exception as e:
            logger.warning(f"Error closing Redis connection: {str(e)}")

        self.client = None
        result = await self.connect()
        return result is not None

    async def close(self) -> None:
        """Close Redis connection."""
        if self.client:
            try:
                await self.client.close()
                logger.info("Redis connection closed")
            except Exception as e:
                logger.warning(f"Error closing Redis connection: {str(e)}")
        self.client = None
        self.is_healthy = False

    def _extract_keyspace(self, info: Dict[str, Any]) -> Dict[str, Any]:
        """Extract keyspace statistics from Redis info."""
        keyspace = {}
        for key, value in info.items():
            if key.startswith("db"):
                try:
                    keyspace[key] = value
                except Exception:
                    pass
        return keyspace

    async def execute_with_retry(self, func, *args, **kwargs):
        """
        Execute Redis command with automatic retry and reconnection.

        Args:
            func: Redis command function
            *args: Positional arguments
            **kwargs: Keyword arguments

        Returns:
            Command result or None if failed
        """
        for attempt in range(self.max_retries):
            try:
                if not self.client or not self.is_healthy:
                    await self.reconnect()

                if not self.client:
                    return None

                return await func(*args, **kwargs)

            except (ConnectionError, RedisTimeoutError) as e:
                logger.warning(
                    f"Redis command failed (attempt {attempt + 1}/{self.max_retries})",
                    extra={"error": str(e), "func": func.__name__}
                )

                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_backoff ** attempt)
                    await self.reconnect()
                else:
                    logger.error(
                        f"Redis command failed after {self.max_retries} retries",
                        extra={"func": func.__name__}
                    )
                    return None

        return None
