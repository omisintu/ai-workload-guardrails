"""
Tests for database connection pool diagnostics.
"""

import pytest
from app.services.db_diagnostics import get_pool_status, get_database_metrics, get_slow_queries


@pytest.mark.asyncio
async def test_get_pool_status_unavailable():
    """Test get_pool_status with unavailable engine."""
    result = await get_pool_status(None)
    assert result["status"] == "unavailable"


@pytest.mark.asyncio
async def test_get_database_metrics_unavailable():
    """Test get_database_metrics with unavailable engine."""
    result = await get_database_metrics(None)
    assert result["status"] == "unavailable"


@pytest.mark.asyncio
async def test_get_slow_queries_unavailable():
    """Test get_slow_queries with unavailable engine."""
    result = await get_slow_queries(None)
    assert result["status"] == "unavailable"
