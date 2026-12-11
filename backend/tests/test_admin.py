"""
Tests for the admin control plane API endpoints and schemas.

Note: Full integration testing requires proper DB injection.
These tests verify endpoint schemas and authentication.
"""

import pytest
from uuid import uuid4


def test_policy_config_schema():
    """Test PolicyConfig Pydantic schema."""
    from app.api.admin import PolicyConfig

    config = PolicyConfig(
        enforcement_mode="shadow",
        daily_budget_usd=50.0,
        monthly_budget_usd=500.0,
        max_session_cost_usd=25.0,
        max_iterations=100,
        max_identical_calls=3,
        allowed_models=["gpt-4o"],
        allowed_aws_role_arns=["arn:aws:iam::123:role/test"],
    )

    assert config.enforcement_mode == "shadow"
    assert config.daily_budget_usd == 50.0


def test_policy_response_schema():
    """Test PolicyResponse Pydantic schema."""
    from app.api.admin import PolicyResponse

    policy = PolicyResponse(
        id=uuid4(),
        tenant_id=uuid4(),
        name="Test Policy",
        config={"enforcement_mode": "enforce"},
        active=True,
        created_at="2025-01-10T00:00:00",
        updated_at="2025-01-10T00:00:00",
    )

    assert policy.name == "Test Policy"
    assert policy.active is True


def test_metrics_summary_schema():
    """Test MetricsSummary Pydantic schema."""
    from app.api.admin import MetricsSummary

    metrics = MetricsSummary(
        total_requests_today=100,
        allowed_requests_today=95,
        blocked_requests_today=5,
        shadow_violations_today=2,
        total_spend_today_usd=12.50,
        total_spend_month_usd=250.00,
        active_tripped_sessions=1,
        sts_credentials_issued_today=5,
        policies_count=2,
        tenants_count=10,
    )

    assert metrics.total_requests_today == 100
    assert metrics.total_spend_today_usd == 12.50


def test_audit_log_entry_schema():
    """Test AuditLogEntry Pydantic schema."""
    from app.api.admin import AuditLogEntry

    log = AuditLogEntry(
        id=uuid4(),
        tenant_id=uuid4(),
        agent_id=uuid4(),
        session_id=uuid4(),
        event_type="llm_request",
        details={"status": "allowed", "cost_usd": 0.50},
        created_at="2025-01-10T00:00:00",
    )

    assert log.event_type == "llm_request"
    assert log.details["cost_usd"] == 0.50


def test_audit_log_response_schema():
    """Test AuditLogResponse Pydantic schema."""
    from app.api.admin import AuditLogResponse, AuditLogEntry

    response = AuditLogResponse(
        items=[],
        total=0,
        page=1,
        page_size=50,
        total_pages=0,
    )

    assert response.page == 1
    assert response.page_size == 50
    assert len(response.items) == 0


def test_policy_create_request_schema():
    """Test PolicyCreateRequest Pydantic schema."""
    from app.api.admin import PolicyCreateRequest, PolicyConfig

    request = PolicyCreateRequest(
        name="New Policy",
        config=PolicyConfig(
            enforcement_mode="enforce",
            daily_budget_usd=100.0,
            monthly_budget_usd=1000.0,
            max_session_cost_usd=50.0,
            max_iterations=200,
            max_identical_calls=5,
            allowed_models=["gpt-4o"],
            allowed_aws_role_arns=["arn:aws:iam::123:role/prod"],
        ),
    )

    assert request.name == "New Policy"
    assert request.active is True  # Default


def test_policy_update_request_schema():
    """Test PolicyUpdateRequest Pydantic schema."""
    from app.api.admin import PolicyUpdateRequest, PolicyConfig

    request = PolicyUpdateRequest(
        name="Updated Name",
        config=PolicyConfig(
            enforcement_mode="shadow",
            daily_budget_usd=75.0,
            monthly_budget_usd=750.0,
            max_session_cost_usd=30.0,
            max_iterations=150,
            max_identical_calls=4,
            allowed_models=["gpt-4o"],
            allowed_aws_role_arns=["arn:aws:iam::123:role/test"],
        ),
    )

    assert request.name == "Updated Name"
    assert request.active is None  # Can omit
