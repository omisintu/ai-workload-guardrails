"""
Rate limiting service using Redis and sliding window algorithm.
"""

from typing import Optional
from redis.asyncio import Redis
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class RateLimiter:
    """Redis-based rate limiter with sliding window algorithm."""

    def __init__(self, redis_client: Redis):
        self.redis = redis_client
        # Default limits: 100 requests per minute per API key
        self.requests_per_minute = 100
        self.window_seconds = 60

    async def is_allowed(self, key: str, limit: Optional[int] = None) -> bool:
        """
        Check if a request is allowed under rate limit.
        
        Args:
            key: Rate limit key (e.g., "api_key:xyz", "tenant:abc")
            limit: Override default limit for this check
            
        Returns:
            True if request is allowed, False if rate limited
        """
        limit = limit or self.requests_per_minute
        redis_key = f"rate_limit:{key}"
        now = datetime.utcnow().timestamp()

        try:
            # Remove old entries outside the window
            await self.redis.zremrangebyscore(
                redis_key, 
                0, 
                now - self.window_seconds
            )

            # Count current requests in window
            count = await self.redis.zcard(redis_key)

            if count >= limit:
                logger.warning(f"Rate limit exceeded for key: {key} ({count}/{limit})")
                return False

            # Add current request
            await self.redis.zadd(redis_key, {str(now): now})

            # Set expiration on the key
            await self.redis.expire(redis_key, self.window_seconds + 1)

            return True

        except Exception as e:
            logger.error(f"Rate limiter error for key {key}: {e}")
            # Fail open - allow request if redis fails
            return True

    async def get_remaining(self, key: str, limit: Optional[int] = None) -> int:
        """
        Get remaining requests for a key in current window.
        
        Args:
            key: Rate limit key
            limit: Override default limit
            
        Returns:
            Number of requests remaining (can be negative if over limit)
        """
        limit = limit or self.requests_per_minute
        redis_key = f"rate_limit:{key}"
        now = datetime.utcnow().timestamp()

        try:
            # Remove old entries
            await self.redis.zremrangebyscore(
                redis_key,
                0,
                now - self.window_seconds
            )

            count = await self.redis.zcard(redis_key)
            return max(0, limit - count)

        except Exception as e:
            logger.error(f"Error getting remaining for key {key}: {e}")
            return limit
