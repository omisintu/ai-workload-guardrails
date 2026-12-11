"""Tests for AWS STS credential issuance."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import fakeredis
import pytest

from app.services.guardrail_state import GuardrailState
from app.services.policy_engine import PolicyConfig
from app.services.sts_guardrail import issue_aws_credentials, verify_session_state


@pytest.fixture
def redis():
    """FakeredisFixture for testing."""
    r = fakeredis.FakeAsyncRedis(decode_responses=True)
    yield r


@pytest.fixture
def state(redis):
    """GuardrailState with FakeRedis."""
    return GuardrailState(redis)


@pytest.fixture
def test_policy():
    """Test policy with STS roles."""
    return PolicyConfig(
        enforcement_mode="enforce",
        daily_budget_usd=100,
        monthly_budget_usd=3000,
        max_session_cost_usd=50,
        allowed_models=["gpt-4o"],
        allowed_aws_role_arns=[
            "arn:aws:iam::123456789012:role/agent-role",
            "arn:aws:iam::123456789012:role/read-only-role",
        ],
    )


@pytest.mark.asyncio
async def test_issue_credentials_allowed(state, test_policy):
    """Test successful credential issuance."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/agent-role"

    with patch("app.services.sts_guardrail.boto3") as mock_boto3:
        mock_sts = MagicMock()
        mock_boto3.client.return_value = mock_sts

        mock_sts.assume_role.return_value = {
            "Credentials": {
                "AccessKeyId": "AKIAIOSFODNN7EXAMPLE",
                "SecretAccessKey": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
                "SessionToken": "token123",
                "Expiration": MagicMock(isoformat=MagicMock(return_value="2024-12-10T14:00:00Z")),
            }
        }

        allowed, reason, creds = await issue_aws_credentials(
            state, test_policy, tenant_id, agent_id, session_id, role_arn, duration_seconds=900
        )

        assert allowed
        assert reason == "credential_issued"
        assert creds is not None
        assert creds["access_key_id"] == "AKIAIOSFODNN7EXAMPLE"
        assert creds["session_token"] == "token123"


@pytest.mark.asyncio
async def test_issue_credentials_role_not_allowed(state, test_policy):
    """Test rejection when role not in policy allowlist."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/unauthorized-role"

    allowed, reason, creds = await issue_aws_credentials(
        state, test_policy, tenant_id, agent_id, session_id, role_arn
    )

    assert not allowed
    assert reason == "role_arn_not_allowed"
    assert creds is None


@pytest.mark.asyncio
async def test_issue_credentials_session_locked(state, test_policy):
    """Test rejection when session circuit breaker is tripped."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/agent-role"

    # Trip circuit breaker by setting the lock key
    await state.redis.set(f"loop:breaker:{tenant_id}:{session_id}", "1", ex=60)

    allowed, reason, creds = await issue_aws_credentials(
        state, test_policy, tenant_id, agent_id, session_id, role_arn
    )

    assert not allowed
    assert reason == "session_locked"
    assert creds is None


@pytest.mark.asyncio
async def test_issue_credentials_session_budget_exhausted(state, test_policy):
    """Test rejection when session budget exhausted."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/agent-role"

    # Exhaust session budget
    await state.redis.set(f"budget:session:{tenant_id}:{agent_id}:{session_id}", "0", ex=3600)

    allowed, reason, creds = await issue_aws_credentials(
        state, test_policy, tenant_id, agent_id, session_id, role_arn
    )

    assert not allowed
    assert reason == "session_budget_exhausted"
    assert creds is None


@pytest.mark.asyncio
async def test_issue_credentials_daily_budget_exhausted(state, test_policy):
    """Test rejection when daily budget exhausted."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/agent-role"

    # Exhaust daily budget
    await state.redis.set(f"budget:daily:{tenant_id}", "0", ex=86400)

    allowed, reason, creds = await issue_aws_credentials(
        state, test_policy, tenant_id, agent_id, session_id, role_arn
    )

    assert not allowed
    assert reason == "daily_budget_exhausted"
    assert creds is None


@pytest.mark.asyncio
async def test_issue_credentials_monthly_budget_exhausted(state, test_policy):
    """Test rejection when monthly budget exhausted."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/agent-role"

    # Exhaust monthly budget
    await state.redis.set(f"budget:monthly:{tenant_id}", "0", ex=2592000)

    allowed, reason, creds = await issue_aws_credentials(
        state, test_policy, tenant_id, agent_id, session_id, role_arn
    )

    assert not allowed
    assert reason == "monthly_budget_exhausted"
    assert creds is None


@pytest.mark.asyncio
async def test_issue_credentials_no_policy(state):
    """Test rejection when no policy exists."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/agent-role"

    allowed, reason, creds = await issue_aws_credentials(state, None, tenant_id, agent_id, session_id, role_arn)

    assert not allowed
    assert reason == "no_policy"
    assert creds is None


@pytest.mark.asyncio
async def test_issue_credentials_empty_role_allowlist(state):
    """Test that empty allowlist means any role allowed."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/any-role"

    policy = PolicyConfig(
        enforcement_mode="enforce",
        allowed_aws_role_arns=[],  # Empty = allow any
    )

    with patch("app.services.sts_guardrail.boto3") as mock_boto3:
        mock_sts = MagicMock()
        mock_boto3.client.return_value = mock_sts

        mock_sts.assume_role.return_value = {
            "Credentials": {
                "AccessKeyId": "AKIAIOSFODNN7EXAMPLE",
                "SecretAccessKey": "secret",
                "SessionToken": "token",
                "Expiration": MagicMock(isoformat=MagicMock(return_value="2024-12-10T14:00:00Z")),
            }
        }

        allowed, reason, creds = await issue_aws_credentials(
            state, policy, tenant_id, agent_id, session_id, role_arn
        )

        assert allowed
        assert reason == "credential_issued"


@pytest.mark.asyncio
async def test_issue_credentials_duration_capped(state, test_policy):
    """Test that duration_seconds is capped at 900."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/agent-role"

    with patch("app.services.sts_guardrail.boto3") as mock_boto3:
        mock_sts = MagicMock()
        mock_boto3.client.return_value = mock_sts

        mock_sts.assume_role.return_value = {
            "Credentials": {
                "AccessKeyId": "AKIAIOSFODNN7EXAMPLE",
                "SecretAccessKey": "secret",
                "SessionToken": "token",
                "Expiration": MagicMock(isoformat=MagicMock(return_value="2024-12-10T14:00:00Z")),
            }
        }

        # Request 1800 seconds (should be capped to 900)
        allowed, reason, creds = await issue_aws_credentials(
            state, test_policy, tenant_id, agent_id, session_id, role_arn, duration_seconds=1800
        )

        assert allowed
        # Verify STS was called with capped duration
        mock_sts.assume_role.assert_called_once()
        call_args = mock_sts.assume_role.call_args
        assert call_args[1]["DurationSeconds"] == 900


@pytest.mark.asyncio
async def test_issue_credentials_session_tags(state, test_policy):
    """Test that session tags are injected correctly."""
    tenant_id = "tenant-123"
    agent_id = "agent-456"
    session_id = "session-789"
    role_arn = "arn:aws:iam::123456789012:role/agent-role"

    with patch("app.services.sts_guardrail.boto3") as mock_boto3:
        mock_sts = MagicMock()
        mock_boto3.client.return_value = mock_sts

        mock_sts.assume_role.return_value = {
            "Credentials": {
                "AccessKeyId": "AKIAIOSFODNN7EXAMPLE",
                "SecretAccessKey": "secret",
                "SessionToken": "token",
                "Expiration": MagicMock(isoformat=MagicMock(return_value="2024-12-10T14:00:00Z")),
            }
        }

        allowed, reason, creds = await issue_aws_credentials(
            state, test_policy, tenant_id, agent_id, session_id, role_arn
        )

        assert allowed
        # Verify tags were injected
        call_args = mock_sts.assume_role.call_args
        tags = call_args[1]["Tags"]
        tag_dict = {t["Key"]: t["Value"] for t in tags}
        assert tag_dict["tenant_id"] == tenant_id
        assert tag_dict["agent_id"] == agent_id
        assert tag_dict["session_id"] == session_id
        assert "issued_at" in tag_dict


@pytest.mark.asyncio
async def test_issue_credentials_role_session_name_deterministic(state, test_policy):
    """Test that RoleSessionName is deterministic and within 64 char limit."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/agent-role"

    with patch("app.services.sts_guardrail.boto3") as mock_boto3:
        mock_sts = MagicMock()
        mock_boto3.client.return_value = mock_sts

        mock_sts.assume_role.return_value = {
            "Credentials": {
                "AccessKeyId": "AKIAIOSFODNN7EXAMPLE",
                "SecretAccessKey": "secret",
                "SessionToken": "token",
                "Expiration": MagicMock(isoformat=MagicMock(return_value="2024-12-10T14:00:00Z")),
            }
        }

        await issue_aws_credentials(state, test_policy, tenant_id, agent_id, session_id, role_arn)

        call_args = mock_sts.assume_role.call_args
        role_session_name = call_args[1]["RoleSessionName"]
        assert len(role_session_name) <= 64
        assert tenant_id[:8] in role_session_name
        assert agent_id[:16] in role_session_name


@pytest.mark.asyncio
async def test_issue_credentials_sts_error(state, test_policy):
    """Test handling of STS API errors."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())
    role_arn = "arn:aws:iam::123456789012:role/agent-role"

    with patch("app.services.sts_guardrail.boto3") as mock_boto3:
        mock_sts = MagicMock()
        mock_boto3.client.return_value = mock_sts

        # Simulate STS error
        from botocore.exceptions import ClientError

        error_response = {"Error": {"Code": "AccessDenied", "Message": "User is not authorized"}}
        mock_sts.assume_role.side_effect = ClientError(error_response, "AssumeRole")

        allowed, reason, creds = await issue_aws_credentials(
            state, test_policy, tenant_id, agent_id, session_id, role_arn
        )

        assert not allowed
        assert "sts_error" in reason
        assert "AccessDenied" in reason
        assert creds is None


@pytest.mark.asyncio
async def test_verify_session_state_allowed(state):
    """Test verify_session_state returns allowed for valid session."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())

    allowed, reason = await verify_session_state(state, tenant_id, agent_id, session_id)

    assert allowed
    assert reason == "allowed"


@pytest.mark.asyncio
async def test_verify_session_state_locked(state):
    """Test verify_session_state returns locked when circuit breaker tripped."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())

    # Trip circuit breaker
    await state.redis.set(f"loop:breaker:{tenant_id}:{session_id}", "1", ex=60)

    allowed, reason = await verify_session_state(state, tenant_id, agent_id, session_id)

    assert not allowed
    assert reason == "session_locked"


@pytest.mark.asyncio
async def test_verify_session_state_budget_exhausted(state):
    """Test verify_session_state returns budget exhausted."""
    tenant_id = str(uuid.uuid4())
    agent_id = "agent1"
    session_id = str(uuid.uuid4())

    # Set budget to zero
    await state.redis.set(f"budget:session:{tenant_id}:{agent_id}:{session_id}", "0", ex=3600)

    allowed, reason = await verify_session_state(state, tenant_id, agent_id, session_id)

    assert not allowed
    assert reason == "session_budget_exhausted"


@pytest.mark.asyncio
async def test_is_session_locked(state):
    """Test is_session_locked detection."""
    session_id = str(uuid.uuid4())
    tenant_id = "tenant-123"

    # Initially not locked
    is_locked = await state.is_session_locked(session_id)
    assert not is_locked

    # Lock the session
    await state.redis.set(f"loop:breaker:{tenant_id}:{session_id}", "1", ex=60)

    # Now locked
    is_locked = await state.is_session_locked(session_id)
    assert is_locked


@pytest.mark.asyncio
async def test_is_session_locked_multiple_tenants(state):
    """Test is_session_locked works across multiple tenants."""
    session_id = str(uuid.uuid4())
    tenant_id_1 = "tenant-1"
    tenant_id_2 = "tenant-2"

    # Lock in tenant 1
    await state.redis.set(f"loop:breaker:{tenant_id_1}:{session_id}", "1", ex=60)

    # Session is locked (breaker exists for this session ID, any tenant)
    is_locked = await state.is_session_locked(session_id)
    assert is_locked

    # Clean up tenant 1
    await state.redis.delete(f"loop:breaker:{tenant_id_1}:{session_id}")

    # Unlock in tenant 1, but add in tenant 2
    await state.redis.set(f"loop:breaker:{tenant_id_2}:{session_id}", "1", ex=60)

    # Still locked
    is_locked = await state.is_session_locked(session_id)
    assert is_locked
