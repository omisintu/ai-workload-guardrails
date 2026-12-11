"""
Pytest configuration and fixtures for backend tests.
Sets up environment variables for testing before any module imports.
"""

import os
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from unittest.mock import AsyncMock, MagicMock
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def setup_test_env():
    """Set up environment variables for testing."""
    os.environ.setdefault("GUARDRAIL_DATABASE_URL", "postgresql+asyncpg://guardrail:guardrail@localhost:5432/guardrail")
    os.environ.setdefault("GUARDRAIL_REDIS_URL", "redis://localhost:6379/0")
    os.environ.setdefault("GUARDRAIL_UPSTREAM_BASE_URL", "https://api.openai.com/v1")
    os.environ.setdefault("GUARDRAIL_UPSTREAM_API_KEY", "sk-test-key-local-dev")
    os.environ.setdefault("GUARDRAIL_AWS_REGION", "us-east-1")
    os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
    os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
    os.environ.setdefault("GUARDRAIL_LOG_LEVEL", "WARNING")  # Suppress logs during tests
    os.environ.setdefault("GUARDRAIL_LOG_FORMAT", "text")  # Use text format for test readability
    os.environ.setdefault("GUARDRAIL_ENVIRONMENT", "development")
    os.environ.setdefault("GUARDRAIL_ALLOWED_ORIGINS", "")
    os.environ.setdefault("GUARDRAIL_ENABLE_HTTPS_REDIRECT", "false")
    os.environ.setdefault("GUARDRAIL_MAX_REQUEST_SIZE_MB", "10")


@pytest.fixture
async def client():
    """Provide a test client for FastAPI app."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def db_session():
    """Provide a test database session."""
    from app.core.config import settings
    
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
    
    async with SessionLocal() as session:
        yield session
    
    await engine.dispose()


@pytest.fixture
async def mock_redis(mocker):
    """Mock Redis client for testing."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=None)
    mock_client.set = AsyncMock(return_value=True)
    mock_client.incr = AsyncMock(return_value=1)
    mock_client.expire = AsyncMock(return_value=True)
    mock_client.eval = AsyncMock(return_value={"allowed": True, "reason": "ok"})
    mock_client.close = AsyncMock()
    return mock_client

