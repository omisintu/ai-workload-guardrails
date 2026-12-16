from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from redis.asyncio import Redis

from app.api.gateway import router as gateway_router
from app.api.aws_credentials import router as aws_router
from app.api.admin import router as admin_router, set_get_db_dependency as set_admin_db
from app.api.api_keys import router as api_keys_router, get_async_session as api_keys_get_session
from app.api.health import router as health_router, _stub_get_db, _stub_get_redis
from app.api.compliance import router as compliance_router, set_get_db_dependency as set_compliance_db
from app.api.approvals import router as approvals_router, set_get_db_dependency as set_approvals_db
from app.core.config import settings
from app.core.logging import setup_logging, get_logger
from app.core.exceptions import setup_exception_handlers
from app.core.telemetry import init_telemetry
from app.middleware.request_tracing import request_tracing_middleware, get_trace_context
from app.middleware.security import setup_security_headers, setup_cors
from app.services.notifier import Notifier
from app.services.rate_limiter import RateLimiter

# Initialize structured logging
logger = setup_logging(
    log_level=settings.log_level if settings else "INFO",
    output_format=settings.log_format if settings else "json"
)
app_logger = get_logger(__name__)

# Global instances
db_engine = None
db_session_factory = None
redis_client = None
notifier = None
rate_limiter = None
telemetry_manager = None


async def get_db() -> AsyncIterator[AsyncSession]:
    """Database session dependency."""
    async with db_session_factory() as session:
        yield session


async def get_redis() -> Redis:
    """Redis client dependency."""
    return redis_client


async def get_notifier() -> Notifier:
    """Notifier dependency."""
    return notifier


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    global db_engine, db_session_factory, redis_client, notifier, rate_limiter, telemetry_manager

    # Startup
    app_logger.info("Starting AI Workload Guardrail application")

    # Initialize OpenTelemetry
    telemetry_manager = init_telemetry(
        enable_traces=settings.enable_tracing,
        enable_metrics=settings.enable_metrics,
    )

    db_engine = create_async_engine(
        settings.database_url,
        echo=False,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_recycle=settings.db_pool_recycle,
        pool_pre_ping=settings.db_pool_pre_ping,
        echo_pool=settings.db_echo_pool,
        connect_args={
            "timeout": settings.db_connect_timeout,
            "command_timeout": 60,
            "server_settings": {
                "application_name": "ai-workload-guardrail",
            },
        },
    )
    app_logger.info(
        "Database engine created",
        extra={
            "pool_size": settings.db_pool_size,
            "max_overflow": settings.db_max_overflow,
            "pool_recycle": settings.db_pool_recycle,
            "pool_pre_ping": settings.db_pool_pre_ping,
        }
    )

    # Instrument SQLAlchemy
    if telemetry_manager:
        telemetry_manager.instrument_sqlalchemy(db_engine)

    db_session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    redis_client = await Redis.from_url(settings.redis_url, decode_responses=True)
    app_logger.info("Redis client connected")

    # Store engine and redis in app state for diagnostics access
    app.state.db_engine = db_engine
    app.state.redis_client = redis_client

    # Instrument Redis
    if telemetry_manager:
        telemetry_manager.instrument_redis()

    notifier = Notifier(settings.slack_webhook_url, redis_client)
    rate_limiter = RateLimiter(redis_client)
    app_logger.info("Notifier and rate limiter initialized")

    # Inject dependencies - override by function reference
    app.dependency_overrides[get_db] = get_db
    app.dependency_overrides[get_redis] = get_redis
    app.dependency_overrides[get_notifier] = get_notifier
    app.dependency_overrides[_stub_get_db] = get_db
    app.dependency_overrides[_stub_get_redis] = get_redis
    app.dependency_overrides[api_keys_get_session] = get_db

    # Wire approval, compliance, and admin endpoints with database dependency
    set_admin_db(get_db)
    set_approvals_db(get_db)
    set_compliance_db(get_db)

    app_logger.info("Application startup complete")
    yield

    # Shutdown
    app_logger.info("Shutting down application")
    if telemetry_manager:
        telemetry_manager.shutdown()
    if redis_client:
        await redis_client.close()
        app_logger.info("Redis connection closed")
    if db_engine:
        await db_engine.dispose()
        app_logger.info("Database engine disposed")
    app_logger.info("Application shutdown complete")


app = FastAPI(
    title="AI Workload Guardrail",
    description="High-throughput AI Workload Protection Gateway",
    version="0.1.0",
    lifespan=lifespan,
)

# Setup security (CORS, headers) - should be early but after app creation
setup_cors(app)
setup_security_headers(app)

# Instrument FastAPI with OpenTelemetry (if enabled)
if settings and settings.enable_tracing:
    telemetry_manager_temp = init_telemetry(
        enable_traces=True,
        enable_metrics=False,
    )
    if telemetry_manager_temp:
        telemetry_manager_temp.instrument_fastapi(app)
        app_logger.info("FastAPI instrumented for OpenTelemetry tracing")


# Setup exception handlers
setup_exception_handlers(app)

# Request tracing middleware (should be first to capture all requests)
@app.middleware("http")
async def tracing_middleware_wrapper(request: Request, call_next):
    """Wrap request tracing middleware."""
    return await request_tracing_middleware(request, call_next)
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """Apply rate limiting to API endpoints."""
    # Skip rate limiting for health check endpoints and when rate_limiter not initialized (tests)
    if rate_limiter is None or request.url.path in ["/health", "/v1/health", "/v1/ready", "/v1/diagnostics"]:
        return await call_next(request)
    
    trace_context = get_trace_context()
    
    # Extract tenant/api key for rate limiting
    auth_header = request.headers.get("Authorization", "unknown")
    tenant_id = trace_context.get("tenant_id", "default")
    
    # Rate limit key: combination of tenant and auth
    rate_limit_key = f"{tenant_id}:{auth_header}"
    
    # Check rate limit (100 req/min per tenant)
    if not await rate_limiter.is_allowed(rate_limit_key, limit=100):
        app_logger.warning(
            "Rate limit exceeded",
            extra={
                "tenant_id": tenant_id,
                "rate_limit_key": rate_limit_key,
                "limit": 100,
                **trace_context
            }
        )
        return JSONResponse(
            status_code=429,
            content={
                "error": "rate_limit_exceeded",
                "message": "Too many requests. Rate limit: 100 requests per minute.",
                "retry_after": 60
            }
        )
    
    # Get remaining for response header
    remaining = await rate_limiter.get_remaining(rate_limit_key, limit=100)
    
    response = await call_next(request)
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    response.headers["X-RateLimit-Limit"] = "100"
    response.headers["X-RateLimit-Reset"] = str(int(__import__('time').time()) + 60)
    
    return response


# Include routers
app.include_router(gateway_router)
app.include_router(aws_router)
app.include_router(admin_router)
app.include_router(api_keys_router)
app.include_router(compliance_router)
app.include_router(approvals_router)
app.include_router(health_router)


@app.get("/health")
async def simple_health():
    """Simple health check endpoint (no dependency injection)."""
    return {"status": "healthy"}

