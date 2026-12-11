"""
OpenTelemetry instrumentation for distributed tracing.
Provides lightweight tracing for requests, database operations, and Redis calls.
"""

from typing import Optional
from app.core.logging import get_logger

logger = get_logger(__name__)


class TelemetryManager:
    """Manages OpenTelemetry initialization and shutdown."""

    def __init__(
        self,
        service_name: str = "ai-workload-guardrail",
        jaeger_host: str = "localhost",
        jaeger_port: int = 6831,
        enable_traces: bool = True,
        enable_metrics: bool = True,
    ):
        """
        Initialize telemetry manager.

        Args:
            service_name: Service name for traces
            jaeger_host: Jaeger agent host
            jaeger_port: Jaeger agent port
            enable_traces: Enable distributed tracing
            enable_metrics: Enable metrics collection
        """
        self.service_name = service_name
        self.jaeger_host = jaeger_host
        self.jaeger_port = jaeger_port
        self.enable_traces = enable_traces
        self.enable_metrics = enable_metrics
        self.trace_provider: Optional[object] = None
        self.meter_provider: Optional[object] = None
        self._import_ok = False

    def _check_imports(self) -> bool:
        """Check if OpenTelemetry packages are available."""
        if self._import_ok:
            return True

        try:
            import opentelemetry  # noqa
            import opentelemetry.trace  # noqa
            import opentelemetry.metrics  # noqa
            self._import_ok = True
            return True
        except ImportError as e:
            logger.warning(f"OpenTelemetry not fully configured: {str(e)}")
            return False

    def init_tracing(self) -> None:
        """Initialize distributed tracing with Jaeger."""
        if not self.enable_traces:
            logger.info("Distributed tracing disabled")
            return

        if not self._check_imports():
            logger.warning("OpenTelemetry imports not available, tracing disabled")
            return

        try:
            from opentelemetry import trace
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor
            from opentelemetry.exporter.jaeger.thrift import JaegerExporter
            from opentelemetry.sdk.resources import SERVICE_NAME, Resource

            # Create Jaeger exporter
            jaeger_exporter = JaegerExporter(
                agent_host_name=self.jaeger_host,
                agent_port=self.jaeger_port,
            )

            # Create trace provider with resource
            resource = Resource.create({SERVICE_NAME: self.service_name})
            self.trace_provider = TracerProvider(resource=resource)
            self.trace_provider.add_span_processor(BatchSpanProcessor(jaeger_exporter))

            # Set as global trace provider
            trace.set_tracer_provider(self.trace_provider)

            logger.info(
                "OpenTelemetry tracing initialized",
                extra={
                    "service": self.service_name,
                    "jaeger_host": self.jaeger_host,
                    "jaeger_port": self.jaeger_port,
                }
            )
        except Exception as e:
            logger.warning(f"Failed to initialize OpenTelemetry tracing: {str(e)}")

    def init_metrics(self) -> None:
        """Initialize metrics collection."""
        if not self.enable_metrics:
            logger.info("Metrics collection disabled")
            return

        if not self._check_imports():
            logger.warning("OpenTelemetry imports not available, metrics disabled")
            return

        try:
            from opentelemetry import metrics
            from opentelemetry.sdk.metrics import MeterProvider

            # For now, use a simple in-memory metrics provider
            # In production, replace with Prometheus or other exporters
            self.meter_provider = MeterProvider()
            metrics.set_meter_provider(self.meter_provider)

            logger.info("OpenTelemetry metrics initialized")
        except Exception as e:
            logger.warning(f"Failed to initialize OpenTelemetry metrics: {str(e)}")

    def instrument_fastapi(self, app) -> None:
        """Instrument FastAPI application."""
        if not self.enable_traces or not self._check_imports():
            return

        try:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

            FastAPIInstrumentor.instrument_app(
                app,
                tracer_provider=self.trace_provider,
            )
            logger.info("FastAPI instrumented for tracing")
        except Exception as e:
            logger.warning(f"Failed to instrument FastAPI: {str(e)}")

    def instrument_sqlalchemy(self, engine) -> None:
        """Instrument SQLAlchemy engine."""
        if not self.enable_traces or not self._check_imports():
            return

        try:
            from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

            SQLAlchemyInstrumentor().instrument(
                engine_or_connection=engine,
                tracer_provider=self.trace_provider,
            )
            logger.info("SQLAlchemy instrumented for tracing")
        except Exception as e:
            logger.warning(f"Failed to instrument SQLAlchemy: {str(e)}")

    def instrument_redis(self) -> None:
        """Instrument Redis client."""
        if not self.enable_traces or not self._check_imports():
            return

        try:
            from opentelemetry.instrumentation.redis import RedisInstrumentor

            RedisInstrumentor().instrument(
                tracer_provider=self.trace_provider,
            )
            logger.info("Redis instrumented for tracing")
        except Exception as e:
            logger.warning(f"Failed to instrument Redis: {str(e)}")

    def instrument_httpx(self) -> None:
        """Instrument HTTPX client."""
        if not self.enable_traces or not self._check_imports():
            return

        try:
            from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

            HTTPXClientInstrumentor().instrument(
                tracer_provider=self.trace_provider,
            )
            logger.info("HTTPX instrumented for tracing")
        except Exception as e:
            logger.warning(f"Failed to instrument HTTPX: {str(e)}")

    def shutdown(self) -> None:
        """Shutdown telemetry."""
        if self.trace_provider:
            try:
                self.trace_provider.force_flush()
                logger.info("OpenTelemetry trace provider flushed")
            except Exception as e:
                logger.warning(f"Failed to flush trace provider: {str(e)}")

        if self.meter_provider:
            try:
                self.meter_provider.force_flush()
                logger.info("OpenTelemetry meter provider flushed")
            except Exception as e:
                logger.warning(f"Failed to flush meter provider: {str(e)}")


def init_telemetry(
    enable_traces: bool = True,
    enable_metrics: bool = True,
) -> TelemetryManager:
    """
    Initialize OpenTelemetry.

    Args:
        enable_traces: Enable distributed tracing
        enable_metrics: Enable metrics collection

    Returns:
        TelemetryManager instance
    """
    manager = TelemetryManager(
        enable_traces=enable_traces,
        enable_metrics=enable_metrics,
    )
    manager.init_tracing()
    manager.init_metrics()
    return manager

