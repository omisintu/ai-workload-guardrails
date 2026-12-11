"""
Structured JSON logging configuration for production observability.
Integrates with ELK Stack, CloudWatch, and other log aggregation services.
"""

import json
import logging
import sys
import traceback
from datetime import datetime
from typing import Any, Dict, Optional
from pythonjsonlogger import jsonlogger
from app.core.config import settings


class StructuredLogFormatter(jsonlogger.JsonFormatter):
    """
    Custom JSON formatter that adds structured fields for observability.
    Outputs logs in ELK/CloudWatch compatible format.
    """

    def add_fields(self, log_record: Dict[str, Any], record: logging.LogRecord, message_dict: Dict[str, Any]) -> None:
        """Add custom fields to each log record."""
        super().add_fields(log_record, record, message_dict)

        # Add timestamp in ISO format
        log_record["timestamp"] = datetime.utcnow().isoformat() + "Z"

        # Add service metadata
        log_record["service"] = "ai-workload-guardrail"
        log_record["version"] = "0.1.0"
        log_record["environment"] = "development"  # Will be set from env

        # Add log level name (not just number)
        log_record["level"] = record.levelname

        # Add logger name for source tracking
        log_record["logger"] = record.name

        # Add execution context (module, function, line number)
        if record.module:
            log_record["module"] = record.module
        if record.funcName:
            log_record["function"] = record.funcName
        if record.lineno:
            log_record["line"] = record.lineno

        # Add process and thread information for distributed tracing
        log_record["process_id"] = record.process
        log_record["thread_id"] = record.thread
        log_record["thread_name"] = record.threadName

        # Add exception information if present
        if record.exc_info:
            log_record["exception"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else "Unknown",
                "message": str(record.exc_info[1]) if record.exc_info[1] else "",
                "stacktrace": traceback.format_exception(*record.exc_info) if record.exc_info else []
            }
            log_record["has_exception"] = True
        else:
            log_record["has_exception"] = False

        # Remove redundant fields added by base formatter
        log_record.pop("asctime", None)


class ContextualLogger(logging.LoggerAdapter):
    """
    Logger adapter that automatically includes contextual data in every log.
    Supports request_id, tenant_id, agent_id, session_id tracking.
    """

    def process(self, msg: str, kwargs: Dict[str, Any]) -> tuple:
        """Add contextual information to log messages."""
        # Include extra context fields in the log record
        if "extra" not in kwargs:
            kwargs["extra"] = {}

        # Add context from adapter's extra dict
        for key, value in self.extra.items():
            if value is not None:
                kwargs["extra"][key] = value

        return msg, kwargs


def setup_logging(log_level: str = "INFO", output_format: str = "json") -> logging.Logger:
    """
    Configure structured logging for the application.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        output_format: "json" for JSON output, "text" for human-readable

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger("ai_workload_guardrail")
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Remove any existing handlers to avoid duplicates
    logger.handlers.clear()

    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    if output_format == "json":
        # JSON formatting for structured logging
        formatter = StructuredLogFormatter(
            fmt="%(timestamp)s %(level)s %(message)s",
            json_ensure_ascii=False,
        )
    else:
        # Human-readable format for local development
        formatter = logging.Formatter(
            fmt="%(asctime)s - %(name)s - %(levelname)s - [%(funcName)s:%(lineno)d] - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )

    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Prevent propagation to root logger
    logger.propagate = False

    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance by name.

    Args:
        name: Logger name (typically __name__)

    Returns:
        Logger instance
    """
    return logging.getLogger(f"ai_workload_guardrail.{name}")


def get_contextual_logger(
    name: str,
    request_id: Optional[str] = None,
    tenant_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    session_id: Optional[str] = None,
) -> ContextualLogger:
    """
    Get a contextual logger that automatically includes tracing fields.

    Args:
        name: Logger name
        request_id: Request tracing ID
        tenant_id: Tenant identifier
        agent_id: Agent identifier
        session_id: Session identifier

    Returns:
        ContextualLogger with injected context
    """
    base_logger = get_logger(name)

    context = {
        "request_id": request_id,
        "tenant_id": tenant_id,
        "agent_id": agent_id,
        "session_id": session_id,
    }

    return ContextualLogger(base_logger, context)


# Initialize default logger on module import
root_logger = setup_logging(log_level=getattr(settings, "log_level", "INFO"))
