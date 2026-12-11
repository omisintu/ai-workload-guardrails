"""
Database connection pool diagnostics and monitoring.
"""

from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy import text
from app.core.logging import get_logger

logger = get_logger(__name__)


async def get_pool_status(engine: AsyncEngine) -> Dict[str, Any]:
    """
    Get database connection pool status.

    Args:
        engine: SQLAlchemy async engine

    Returns:
        Pool statistics and status
    """
    if not engine:
        return {"status": "unavailable"}

    pool = engine.pool
    if not pool:
        return {"status": "no_pool"}

    try:
        # Get pool statistics
        return {
            "status": "healthy",
            "pool_size": pool.size() if hasattr(pool, "size") else "N/A",
            "checked_out": pool.checkedout() if hasattr(pool, "checkedout") else "N/A",
            "overflow": pool.overflow() if hasattr(pool, "overflow") else "N/A",
            "total_connections": pool.size() + pool.overflow() if hasattr(pool, "size") and hasattr(pool, "overflow") else "N/A",
        }
    except Exception as e:
        logger.error(f"Failed to get pool status: {str(e)}")
        return {"status": "error", "error": str(e)}


async def get_database_metrics(engine: AsyncEngine) -> Dict[str, Any]:
    """
    Get detailed database server metrics.

    Args:
        engine: SQLAlchemy async engine

    Returns:
        Database metrics including connection count, cache stats, etc.
    """
    if not engine:
        return {"status": "unavailable"}

    try:
        # For async engines, we need to use a proper connection from the pool
        async with engine.begin() as conn:
            # PostgreSQL active connections
            result = await conn.execute(text("""
                SELECT 
                    count(*) as total_connections,
                    sum(case when state = 'active' then 1 else 0 end) as active,
                    sum(case when state = 'idle' then 1 else 0 end) as idle,
                    sum(case when state = 'idle in transaction' then 1 else 0 end) as idle_in_transaction
                FROM pg_stat_activity
                WHERE datname = current_database()
            """))
            conn_stats = result.mappings().first()

            # PostgreSQL cache hit ratio
            result = await conn.execute(text("""
                SELECT 
                    sum(heap_blks_read) as heap_read,
                    sum(heap_blks_hit) as heap_hit,
                    sum(idx_blks_read) as idx_read,
                    sum(idx_blks_hit) as idx_hit
                FROM pg_statio_user_tables
            """))
            cache_stats = result.mappings().first()

            heap_hit_ratio = 0.0
            if cache_stats and cache_stats['heap_hit'] and cache_stats['heap_read']:
                total = cache_stats['heap_hit'] + cache_stats['heap_read']
                if total > 0:
                    heap_hit_ratio = cache_stats['heap_hit'] / total * 100

            return {
                "status": "healthy",
                "connections": {
                    "total": conn_stats['total_connections'] if conn_stats else 0,
                    "active": conn_stats['active'] if conn_stats else 0,
                    "idle": conn_stats['idle'] if conn_stats else 0,
                    "idle_in_transaction": conn_stats['idle_in_transaction'] if conn_stats else 0,
                },
                "cache": {
                    "heap_hit_ratio_percent": round(heap_hit_ratio, 2),
                    "heap_hits": cache_stats['heap_hit'] if cache_stats else 0,
                    "heap_reads": cache_stats['heap_read'] if cache_stats else 0,
                    "index_hits": cache_stats['idx_hit'] if cache_stats else 0,
                    "index_reads": cache_stats['idx_read'] if cache_stats else 0,
                }
            }
    except Exception as e:
        logger.error(f"Failed to get database metrics: {str(e)}")
        return {"status": "error", "error": str(e)}


async def get_slow_queries(engine: AsyncEngine, threshold_ms: float = 100.0) -> Dict[str, Any]:
    """
    Get queries that took longer than threshold.

    Args:
        engine: SQLAlchemy async engine
        threshold_ms: Query duration threshold in milliseconds

    Returns:
        List of slow queries
    """
    if not engine:
        return {"status": "unavailable"}

    try:
        async with engine.begin() as conn:
            # Requires pg_stat_statements extension
            result = await conn.execute(text(f"""
                SELECT 
                    query,
                    calls,
                    total_time,
                    mean_time,
                    max_time,
                    rows
                FROM pg_stat_statements
                WHERE mean_time > {threshold_ms}
                ORDER BY mean_time DESC
                LIMIT 10
            """))
            
            queries = []
            for row in result.mappings():
                queries.append({
                    "query": row['query'][:100],  # Truncate for safety
                    "calls": row['calls'],
                    "total_time_ms": round(row['total_time'], 2),
                    "mean_time_ms": round(row['mean_time'], 2),
                    "max_time_ms": round(row['max_time'], 2),
                    "rows": row['rows'],
                })

            return {
                "status": "healthy",
                "slow_queries": queries,
                "threshold_ms": threshold_ms,
            }
    except Exception as e:
        # pg_stat_statements may not be enabled
        logger.debug(f"Could not retrieve slow queries: {str(e)}")
        return {"status": "unavailable", "reason": "pg_stat_statements not enabled"}
