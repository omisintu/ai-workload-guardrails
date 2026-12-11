"""
Tests for OpenTelemetry telemetry module.
"""

import pytest
from app.core.telemetry import TelemetryManager, init_telemetry


def test_telemetry_manager_init_traces_disabled():
    """Test TelemetryManager initialization with traces disabled."""
    manager = TelemetryManager(enable_traces=False)
    manager.init_tracing()
    # Should complete without error even with traces disabled
    assert manager.trace_provider is None


def test_telemetry_manager_init_metrics_disabled():
    """Test TelemetryManager initialization with metrics disabled."""
    manager = TelemetryManager(enable_metrics=False)
    manager.init_metrics()
    # Should complete without error even with metrics disabled
    assert manager.meter_provider is None


def test_telemetry_manager_init_with_defaults():
    """Test TelemetryManager initialization with default parameters."""
    manager = TelemetryManager(enable_traces=False, enable_metrics=False)
    manager.init_tracing()
    manager.init_metrics()
    # Should complete successfully
    assert manager.service_name == "ai-workload-guardrail"
    assert manager.jaeger_host == "localhost"
    assert manager.jaeger_port == 6831


def test_telemetry_manager_custom_service_name():
    """Test TelemetryManager with custom service name."""
    manager = TelemetryManager(
        service_name="custom-service",
        enable_traces=False,
        enable_metrics=False,
    )
    assert manager.service_name == "custom-service"


def test_telemetry_manager_custom_jaeger_config():
    """Test TelemetryManager with custom Jaeger configuration."""
    manager = TelemetryManager(
        jaeger_host="jaeger.example.com",
        jaeger_port=6832,
        enable_traces=False,
        enable_metrics=False,
    )
    assert manager.jaeger_host == "jaeger.example.com"
    assert manager.jaeger_port == 6832


def test_init_telemetry_function():
    """Test init_telemetry factory function."""
    manager = init_telemetry(enable_traces=False, enable_metrics=False)
    assert manager is not None
    assert isinstance(manager, TelemetryManager)
    assert manager.enable_traces is False
    assert manager.enable_metrics is False


def test_telemetry_manager_shutdown():
    """Test TelemetryManager shutdown."""
    manager = TelemetryManager(enable_traces=False, enable_metrics=False)
    manager.init_tracing()
    manager.init_metrics()
    # Should complete without error
    manager.shutdown()
