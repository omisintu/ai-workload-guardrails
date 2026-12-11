"""
Comprehensive error handling for the application.
Provides structured error responses and logging for all exception types.
"""

from typing import Any, Dict, Optional
from fastapi import Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from app.core.logging import get_logger
from app.middleware.request_tracing import get_trace_context

logger = get_logger(__name__)


class GuardrailException(Exception):
    """Base exception for all guardrail-specific errors."""

    def __init__(
        self,
        message: str,
        error_code: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)

    def to_response(self) -> Dict[str, Any]:
        """Convert exception to JSON response format."""
        return {
            "error": self.error_code,
            "message": self.message,
            "status": self.status_code,
            "details": self.details,
        }


class AuthenticationError(GuardrailException):
    """Raised when authentication fails."""

    def __init__(self, message: str = "Authentication failed", details: Optional[Dict] = None):
        super().__init__(
            message=message,
            error_code="auth_error",
            status_code=status.HTTP_401_UNAUTHORIZED,
            details=details,
        )


class AuthorizationError(GuardrailException):
    """Raised when user lacks required permissions."""

    def __init__(self, message: str = "Insufficient permissions", details: Optional[Dict] = None):
        super().__init__(
            message=message,
            error_code="authorization_error",
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )


class ResourceNotFoundError(GuardrailException):
    """Raised when a requested resource is not found."""

    def __init__(self, resource: str, resource_id: str):
        super().__init__(
            message=f"{resource} with ID '{resource_id}' not found",
            error_code="resource_not_found",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"resource": resource, "resource_id": resource_id},
        )


class ValidationError(GuardrailException):
    """Raised when input validation fails."""

    def __init__(self, message: str, field: Optional[str] = None, details: Optional[Dict] = None):
        super().__init__(
            message=message,
            error_code="validation_error",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details={**(details or {}), "field": field} if field else details,
        )


class RateLimitError(GuardrailException):
    """Raised when rate limit is exceeded."""

    def __init__(self, message: str = "Rate limit exceeded", retry_after: int = 60):
        super().__init__(
            message=message,
            error_code="rate_limit_exceeded",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details={"retry_after": retry_after},
        )


class BudgetExceededError(GuardrailException):
    """Raised when budget limits are exceeded."""

    def __init__(self, limit_type: str, current: float, limit: float):
        super().__init__(
            message=f"{limit_type} budget exceeded",
            error_code="budget_exceeded",
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            details={
                "limit_type": limit_type,
                "current_spend": current,
                "limit": limit,
            },
        )


class LoopDetectedError(GuardrailException):
    """Raised when a runaway loop is detected."""

    def __init__(self, reason: str, details: Optional[Dict] = None):
        super().__init__(
            message=f"Runaway loop detected: {reason}",
            error_code="loop_detected",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class ServiceError(GuardrailException):
    """Raised for general service errors."""

    def __init__(self, service: str, message: str, details: Optional[Dict] = None):
        super().__init__(
            message=f"{service} error: {message}",
            error_code="service_error",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details={**(details or {}), "service": service},
        )


async def guardrail_exception_handler(request: Request, exc: GuardrailException) -> JSONResponse:
    """Handle GuardrailException and return proper error response."""
    trace_context = get_trace_context()

    # Log the error with trace context
    logger.warning(
        f"Guardrail exception: {exc.error_code}",
        extra={
            "error_code": exc.error_code,
            "message": exc.message,
            "status_code": exc.status_code,
            "details": exc.details,
            "path": request.url.path,
            "method": request.method,
            **trace_context,
        }
    )

    response_data = exc.to_response()
    response_data["request_id"] = trace_context.get("request_id")
    response_data["tenant_id"] = trace_context.get("tenant_id")

    return JSONResponse(status_code=exc.status_code, content=response_data)


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unexpected exceptions."""
    trace_context = get_trace_context()

    # Log the error with full context (avoid "message" key in extra - it conflicts with logging)
    logger.error(
        f"Unexpected error: {type(exc).__name__}",
        extra={
            "error_type": type(exc).__name__,
            "error_message": str(exc),  # Rename to avoid conflict
            "path": request.url.path,
            "method": request.method,
            **trace_context,
        }
    )

    # Return generic error response (don't expose internal details)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "internal_server_error",
            "message": "An unexpected error occurred",
            "request_id": trace_context.get("request_id"),
            "tenant_id": trace_context.get("tenant_id"),
        }
    )


async def database_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Handle database-related exceptions."""
    trace_context = get_trace_context()

    logger.error(
        f"Database error: {type(exc).__name__}",
        extra={
            "error_type": type(exc).__name__,
            "message": str(exc),
            "path": request.url.path,
            "method": request.method,
            **trace_context,
        }
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "database_error",
            "message": "A database error occurred",
            "request_id": trace_context.get("request_id"),
            "tenant_id": trace_context.get("tenant_id"),
        }
    )


def setup_exception_handlers(app):
    """
    Register all exception handlers with the FastAPI app.

    Args:
        app: FastAPI application instance
    """
    app.add_exception_handler(GuardrailException, guardrail_exception_handler)
    app.add_exception_handler(SQLAlchemyError, database_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)
