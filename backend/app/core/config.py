from functools import lru_cache
from pydantic import Field

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="GUARDRAIL_", extra="ignore")

    database_url: str = Field(..., validation_alias="GUARDRAIL_DATABASE_URL")
    redis_url: str = Field(..., validation_alias="GUARDRAIL_REDIS_URL")
    upstream_base_url: str = Field("https://api.openai.com/v1", validation_alias="GUARDRAIL_UPSTREAM_BASE_URL")
    upstream_api_key: str = Field(..., validation_alias="GUARDRAIL_UPSTREAM_API_KEY")
    aws_region: str = "us-east-1"
    sts_session_ttl_seconds: int = 900
    slack_webhook_url: str = ""
    loop_ttl_seconds: int = 60
    max_identical_calls: int = 3
    
    # Logging configuration
    log_level: str = "INFO"
    log_format: str = "json"

    # OpenTelemetry configuration
    enable_tracing: bool = False  # Default: disabled (enable via GUARDRAIL_ENABLE_TRACING=true)
    enable_metrics: bool = False  # Default: disabled (enable via GUARDRAIL_ENABLE_METRICS=true)
    jaeger_host: str = "localhost"
    jaeger_port: int = 6831

    # Database connection pooling configuration
    db_pool_size: int = 20  # Number of persistent connections to keep
    db_max_overflow: int = 10  # Additional temporary connections beyond pool_size
    db_pool_recycle: int = 3600  # Recycle connections after 1 hour
    db_pool_pre_ping: bool = True  # Test connection before using (verify still alive)
    db_echo_pool: bool = False  # Log pool checkouts/checkins (verbose)
    db_connect_timeout: int = 10  # Connection timeout in seconds

    # Security configuration
    environment: str = "development"  # development, staging, production
    allowed_origins: str = ""  # Comma-separated CORS origins (e.g., "https://app.example.com,https://admin.example.com")
    enable_https_redirect: bool = False  # Enable HTTPS redirect middleware
    max_request_size_mb: int = 10  # Maximum request body size in MB


@lru_cache
def get_settings() -> Settings:
    return Settings()


# Try to load settings at module level, but allow tests to override via monkeypatch
try:
    settings = get_settings()
except Exception:
    # If settings fail to load (e.g., in test environment without .env), use a default
    settings = None

