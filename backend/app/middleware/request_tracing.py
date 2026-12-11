"""
Request ID tracing middleware for distributed tracing and request correlation.
Automatically tracks requests end-to-end for debugging and performance analysis.
"""

import uuid
from contextvars import ContextVar
from typing import Optional
from fastapi import Request
from app.core.logging import get_logger

logger = get_logger(__name__)

# Context variables for storing request metadata
request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
tenant_id_var: ContextVar[Optional[str]] = ContextVar("tenant_id", default=None)
agent_id_var: ContextVar[Optional[str]] = ContextVar("agent_id", default=None)
session_id_var: ContextVar[Optional[str]] = ContextVar("session_id", default=None)


def get_request_id() -> Optional[str]:
    """Get the current request ID from context."""
    return request_id_var.get()


def get_tenant_id() -> Optional[str]:
    """Get the current tenant ID from context."""
    return tenant_id_var.get()


def get_agent_id() -> Optional[str]:
    """Get the current agent ID from context."""
    return agent_id_var.get()


def get_session_id() -> Optional[str]:
    """Get the current session ID from context."""
    return session_id_var.get()


def get_trace_context() -> dict:
    """Get complete trace context for logging."""
    return {
        "request_id": get_request_id(),
        "tenant_id": get_tenant_id(),
        "agent_id": get_agent_id(),
        "session_id": get_session_id(),
    }


async def request_tracing_middleware(request: Request, call_next):
    """
    Middleware to track request IDs and correlation IDs across the request lifecycle.
    
    Extracts or generates:
    - request_id: Unique ID for each request (from X-Request-ID or generated)
    - tenant_id: From X-Tenant-ID header
    - agent_id: From X-Agent-ID header
    - session_id: From X-Session-ID header
    
    Stores these in context variables for access in handlers/services.
    Adds them to response headers for client correlation.
    """
    
    # Extract or generate request ID
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    tenant_id = request.headers.get("X-Tenant-ID") or "unknown"
    agent_id = request.headers.get("X-Agent-ID")
    session_id = request.headers.get("X-Session-ID")
    
    # Store in context for access throughout request lifecycle
    token_rid = request_id_var.set(request_id)
    token_tid = tenant_id_var.set(tenant_id)
    token_aid = agent_id_var.set(agent_id)
    token_sid = session_id_var.set(session_id)
    
    try:
        # Log request start with tracing context
        logger.info(
            f"{request.method} {request.url.path}",
            extra={
                "request_id": request_id,
                "tenant_id": tenant_id,
                "agent_id": agent_id,
                "session_id": session_id,
                "method": request.method,
                "path": request.url.path,
                "query_params": dict(request.query_params),
                "event": "request_start"
            }
        )
        
        # Process request
        response = await call_next(request)
        
        # Add trace headers to response for client tracking
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Trace-ID"] = f"{tenant_id}:{request_id}"
        
        # Log request completion with status and timing
        logger.info(
            f"{request.method} {request.url.path} - {response.status_code}",
            extra={
                "request_id": request_id,
                "tenant_id": tenant_id,
                "agent_id": agent_id,
                "session_id": session_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "event": "request_complete"
            }
        )
        
        return response
        
    except Exception as e:
        # Log any unhandled exceptions with trace context
        logger.error(
            f"Request failed: {str(e)}",
            extra={
                "request_id": request_id,
                "tenant_id": tenant_id,
                "agent_id": agent_id,
                "session_id": session_id,
                "method": request.method,
                "path": request.url.path,
                "error": str(e),
                "event": "request_error"
            }
        )
        raise
        
    finally:
        # Reset context variables
        request_id_var.reset(token_rid)
        tenant_id_var.reset(token_tid)
        agent_id_var.reset(token_aid)
        session_id_var.reset(token_sid)
