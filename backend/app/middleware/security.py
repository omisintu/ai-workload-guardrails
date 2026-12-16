"""
Security headers and CORS middleware.
Implements industry-standard security headers and CORS policies.
"""

from typing import List
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)


def setup_security_headers(app: FastAPI) -> None:
    """
    Setup security headers middleware.
    
    Implements:
    - X-Content-Type-Options: nosniff (prevent MIME type sniffing)
    - X-Frame-Options: DENY (prevent clickjacking)
    - X-XSS-Protection: 1; mode=block (enable XSS filter)
    - Strict-Transport-Security (HSTS, only in production)
    - Content-Security-Policy: restrictive defaults
    - Referrer-Policy: strict-no-referrer (privacy)
    """

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        """Add security headers to all responses."""
        response = await call_next(request)
        
        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        
        # Prevent clickjacking attacks
        response.headers["X-Frame-Options"] = "DENY"
        
        # Enable XSS filter in older browsers
        response.headers["X-XSS-Protection"] = "1; mode=block"
        
        # Strict referrer policy for privacy
        response.headers["Referrer-Policy"] = "strict-no-referrer"
        
        # Permissions policy (formerly Feature-Policy)
        response.headers["Permissions-Policy"] = (
            "accelerometer=(), camera=(), geolocation=(), "
            "gyroscope=(), magnetometer=(), microphone=(), "
            "payment=(), usb=()"
        )
        
        # Content Security Policy: restrictive defaults
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self'; "
            "connect-src 'self' http://localhost:3000 http://localhost:8000; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'"
        )
        
        # HSTS: only in production
        if settings and settings.environment == "production":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )
        
        # Remove server identification header
        if "Server" in response.headers:
            del response.headers["Server"]
        
        return response

    logger.info("Security headers middleware configured")


def setup_cors(app: FastAPI) -> None:
    """
    Setup CORS middleware with restrictive defaults.
    
    Allows:
    - Frontend URLs (configurable via environment)
    - Standard HTTP methods
    - Required headers for API calls
    """
    
    # Parse allowed origins from settings
    allowed_origins: List[str] = []
    if settings and settings.allowed_origins:
        allowed_origins = [
            origin.strip() 
            for origin in settings.allowed_origins.split(",")
        ]
    
    # Always allow localhost in development
    if not settings or settings.environment != "production":
        allowed_origins.extend([
            "http://localhost:3000",
            "http://localhost:8000",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:8000",
        ])
    
    # Remove duplicates
    allowed_origins = list(set(allowed_origins))
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Tenant-ID",
            "X-Agent-ID",
            "X-Session-ID",
            "X-Request-ID",
        ],
        expose_headers=[
            "X-Request-ID",
            "X-Trace-ID",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
        ],
        max_age=3600,  # Cache preflight for 1 hour
    )
    
    logger.info(
        "CORS middleware configured",
        extra={
            "allowed_origins_count": len(allowed_origins),
            "environment": settings.environment if settings else "unknown",
        }
    )
