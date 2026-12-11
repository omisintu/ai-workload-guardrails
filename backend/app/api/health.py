"""
Health check and diagnostics endpoints for monitoring system status.
"""

from typing import Any, Dict
from datetime import datetime
from sqlalchemy import text
from fastapi import Depends, APIRouter, Request
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis
from app.core.logging import get_logger
from app.middleware.request_tracing import get_trace_context
from app.services.db_diagnostics import get_pool_status, get_database_metrics, get_slow_queries

logger = get_logger(__name__)

router = APIRouter(prefix="/v1", tags=["health"])

# Import the actual dependency functions from main to avoid circular imports
# These will be injected via dependency_overrides
def _stub_get_db() -> AsyncSession:
    """Placeholder - will be overridden."""
    return None  # type: ignore


def _stub_get_redis() -> Redis:
    """Placeholder - will be overridden."""
    return None  # type: ignore


@router.get("/health/detailed")
async def health_detailed(
    db: AsyncSession = Depends(_stub_get_db),
    redis: Redis = Depends(_stub_get_redis),
) -> Dict[str, Any]:
    """
    Detailed health check endpoint.
    Verifies connectivity to all critical dependencies.
    
    Returns:
        Health status of all system components
    """
    trace_context = get_trace_context()
    timestamp = datetime.utcnow().isoformat() + "Z"

    health_status = {
        "status": "healthy",
        "timestamp": timestamp,
        "version": "0.1.0",
        "components": {
            "api": "healthy",
            "database": "unknown",
            "redis": "unknown",
        },
        "metrics": {
            "uptime_seconds": 0,
            "request_id": trace_context.get("request_id"),
        }
    }

    # Check database connectivity
    if db:
        try:
            await db.execute(text("SELECT 1"))
            health_status["components"]["database"] = "healthy"
            logger.info("Database health check passed")
        except Exception as e:
            health_status["components"]["database"] = "unhealthy"
            health_status["status"] = "degraded"
            logger.error(f"Database health check failed: {str(e)}")
    else:
        health_status["components"]["database"] = "unknown"

    # Check Redis connectivity
    if redis:
        try:
            await redis.ping()
            health_status["components"]["redis"] = "healthy"
            logger.info("Redis health check passed")
        except Exception as e:
            health_status["components"]["redis"] = "unhealthy"
            health_status["status"] = "degraded"
            logger.error(f"Redis health check failed: {str(e)}")
    else:
        health_status["components"]["redis"] = "unknown"

    return health_status


@router.get("/diagnostics")
async def diagnostics(
    db: AsyncSession = Depends(_stub_get_db),
    redis: Redis = Depends(_stub_get_redis),
) -> Dict[str, Any]:
    """
    Diagnostics endpoint for debugging system health.
    Provides detailed metrics and configuration information.
    
    Returns:
        Detailed diagnostic information
    """
    trace_context = get_trace_context()
    timestamp = datetime.utcnow().isoformat() + "Z"

    diagnostics_info = {
        "timestamp": timestamp,
        "request_context": trace_context,
        "components": {
            "database": {
                "status": "unknown",
                "details": {}
            },
            "redis": {
                "status": "unknown",
                "details": {}
            }
        }
    }

    # Get database diagnostics
    if db:
        try:
            result = await db.execute(text("SELECT version()"))
            version = result.scalar()
            diagnostics_info["components"]["database"]["status"] = "connected"
            diagnostics_info["components"]["database"]["details"] = {
                "version": version
            }
            logger.info("Database diagnostics retrieved")
        except Exception as e:
            diagnostics_info["components"]["database"]["status"] = "error"
            diagnostics_info["components"]["database"]["details"] = {
                "error": str(e)
            }
            logger.error(f"Database diagnostics failed: {str(e)}")

    # Get Redis diagnostics
    if redis:
        try:
            info = await redis.info()
            diagnostics_info["components"]["redis"]["status"] = "connected"
            diagnostics_info["components"]["redis"]["details"] = {
                "version": info.get("redis_version"),
                "used_memory_mb": info.get("used_memory", 0) // 1024 // 1024,
                "connected_clients": info.get("connected_clients"),
                "commands_processed": info.get("total_commands_processed"),
            }
            logger.info("Redis diagnostics retrieved")
        except Exception as e:
            diagnostics_info["components"]["redis"]["status"] = "error"
            diagnostics_info["components"]["redis"]["details"] = {
                "error": str(e)
            }
            logger.error(f"Redis diagnostics failed: {str(e)}")

    return diagnostics_info


@router.get("/ready")
async def readiness(
    db: AsyncSession = Depends(_stub_get_db),
    redis: Redis = Depends(_stub_get_redis),
) -> Dict[str, Any]:
    """
    Kubernetes-style readiness probe.
    Returns 200 only if all critical dependencies are healthy.
    
    Returns:
        Readiness status and details
    """
    ready = True
    checks = {
        "api": True,
        "database": True,
        "redis": True,
    }

    # Check database
    if db:
        try:
            await db.execute(text("SELECT 1"))
            checks["database"] = True
        except Exception as e:
            checks["database"] = False
            ready = False
            logger.error(f"Readiness check failed: database error: {str(e)}")
    else:
        checks["database"] = False
        ready = False



@router.get("/pool-diagnostics")
async def pool_diagnostics(request: Request) -> Dict[str, Any]:
    """
    Database connection pool diagnostics.
    Shows pool status, server metrics, and slow queries.
    
    Returns:
        Detailed pool and database metrics
    """
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    # Access db_engine from app state (set in main.py's lifespan)
    app = request.app
    db_engine = getattr(app.state, 'db_engine', None)
    
    result = {
        "timestamp": timestamp,
        "pool": await get_pool_status(db_engine),
        "metrics": await get_database_metrics(db_engine),
        "slow_queries": await get_slow_queries(db_engine),
    }
    
    logger.info("Pool diagnostics retrieved")
    return result


@router.get("/redis-health")
async def redis_health(request: Request) -> Dict[str, Any]:
    """
    Redis connection health check and diagnostics.
    Shows connectivity, version, memory usage, and operation metrics.
    
    Returns:
        Redis health status and detailed metrics
    """
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    # Access redis_client from app state
    app = request.app
    redis_client = getattr(app.state, 'redis_client', None)
    
    result = {
        "timestamp": timestamp,
        "status": "unavailable",
        "details": {},
    }
    
    if not redis_client:
        result["details"]["reason"] = "Redis client not initialized"
        return result
    
    try:
        # Ping test
        await redis_client.ping()
        
        # Get server info
        info = await redis_client.info()
        result["status"] = "healthy"
        result["details"] = {
            "version": info.get("redis_version"),
            "uptime_seconds": info.get("uptime_in_seconds"),
            "connected_clients": info.get("connected_clients"),
            "used_memory_mb": info.get("used_memory", 0) // 1024 // 1024,
            "max_memory_mb": info.get("maxmemory", 0) // 1024 // 1024,
            "total_commands_processed": info.get("total_commands_processed"),
            "instantaneous_ops_per_sec": info.get("instantaneous_ops_per_sec"),
            "keyspace": {k: v for k, v in info.items() if k.startswith("db")},
        }
        logger.info("Redis health check passed")
        
    except Exception as e:
        result["status"] = "unhealthy"
        result["details"]["error"] = str(e)
        logger.error(f"Redis health check failed: {str(e)}")
    
    return result
