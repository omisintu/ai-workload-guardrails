"""
Tests for the notifier service with deduplication.
"""

import pytest
from unittest.mock import AsyncMock, patch
from redis.asyncio import Redis

from app.services.notifier import Notifier, send_slack_alert


@pytest.fixture
def mock_redis(mocker):
    """Mock Redis client."""
    redis = AsyncMock(spec=Redis)
    redis.exists = AsyncMock(return_value=False)
    redis.setex = AsyncMock()
    return redis


@pytest.fixture
def notifier(mock_redis):
    """Create notifier instance with mock Redis."""
    return Notifier(
        slack_webhook_url="https://hooks.slack.com/services/test",
        redis=mock_redis,
    )


@pytest.mark.asyncio
async def test_send_alert_success(notifier, mock_redis):
    """Test successful Slack alert send."""
    with patch("httpx.AsyncClient.post") as mock_post:
        mock_response = AsyncMock()
        mock_response.raise_for_status = AsyncMock()
        mock_post.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_response
        )

        result = await notifier.send(
            alert_type="policy_violation",
            title="Policy Violation",
            message="Request blocked due to policy violation",
            severity="critical",
            metadata={"tenant_id": "test-tenant", "reason": "Budget exceeded"},
            skip_dedup=True,
        )

        assert result is True


@pytest.mark.asyncio
async def test_send_alert_deduplication(notifier, mock_redis):
    """Test alert deduplication (should not send if already sent in 5 min)."""
    # First call: not deduplicated
    mock_redis.exists.return_value = False

    with patch("httpx.AsyncClient") as mock_client:
        mock_post = AsyncMock()
        mock_response = AsyncMock()
        mock_response.raise_for_status = AsyncMock()
        mock_post.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_response
        )
        mock_client.return_value.__aenter__.return_value.post = mock_post

        # First send should succeed
        result1 = await notifier.send(
            alert_type="policy_violation",
            title="Same Title",
            message="Message",
            severity="error",
            metadata={"tenant_id": "tenant-1"},
        )
        assert result1 is True

    # Second call: deduplicated (same alert_type, title, tenant_id)
    mock_redis.exists.return_value = True
    result2 = await notifier.send(
        alert_type="policy_violation",
        title="Same Title",
        message="Different Message",
        severity="error",
        metadata={"tenant_id": "tenant-1"},
    )
    assert result2 is False


@pytest.mark.asyncio
async def test_send_alert_different_alerts_not_deduplicated(notifier, mock_redis):
    """Test that different alerts are not deduplicated."""
    mock_redis.exists.return_value = False

    with patch("httpx.AsyncClient") as mock_client:
        mock_post = AsyncMock()
        mock_response = AsyncMock()
        mock_response.raise_for_status = AsyncMock()
        mock_post.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_response
        )
        mock_client.return_value.__aenter__.return_value.post = mock_post

        # Different alert types should not be deduplicated
        result1 = await notifier.send(
            alert_type="policy_violation",
            title="Test",
            message="Msg",
            severity="error",
            metadata={"tenant_id": "tenant-1"},
        )

        result2 = await notifier.send(
            alert_type="budget_exceeded",
            title="Test",
            message="Msg",
            severity="error",
            metadata={"tenant_id": "tenant-1"},
        )

        assert result1 is True
        assert result2 is True


@pytest.mark.asyncio
async def test_send_alert_skip_dedup(notifier, mock_redis):
    """Test skip_dedup flag bypasses deduplication."""
    mock_redis.exists.return_value = True  # Would normally block

    with patch("httpx.AsyncClient") as mock_client:
        mock_post = AsyncMock()
        mock_response = AsyncMock()
        mock_response.raise_for_status = AsyncMock()
        mock_post.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_response
        )
        mock_client.return_value.__aenter__.return_value.post = mock_post

        # skip_dedup should allow send even if exists in Redis
        result = await notifier.send(
            alert_type="sts_error",
            title="STS Error",
            message="STS API error",
            severity="critical",
            metadata={"reason": "Invalid role ARN"},
            skip_dedup=True,
        )

        assert result is True


@pytest.mark.asyncio
async def test_send_alert_no_webhook_url(mock_redis):
    """Test that alert is not sent if webhook URL is None."""
    notifier = Notifier(slack_webhook_url=None, redis=mock_redis)

    result = await notifier.send(
        alert_type="policy_violation",
        title="Test",
        message="Msg",
        severity="error",
        metadata={},
    )

    assert result is False


@pytest.mark.asyncio
async def test_send_alert_http_error(notifier, mock_redis):
    """Test graceful handling of HTTP errors."""
    mock_redis.exists.return_value = False

    with patch("httpx.AsyncClient") as mock_client:
        mock_post = AsyncMock()
        mock_post.side_effect = Exception("Connection failed")
        mock_client.return_value.__aenter__.return_value.post = mock_post

        # Should return False on error (not raise)
        result = await notifier.send(
            alert_type="policy_violation",
            title="Test",
            message="Msg",
            severity="error",
            metadata={},
        )

        assert result is False


@pytest.mark.asyncio
async def test_severity_to_color(notifier):
    """Test severity to color mapping."""
    assert notifier._severity_to_color("info") == "#36a64f"
    assert notifier._severity_to_color("warning") == "#ff9900"
    assert notifier._severity_to_color("error") == "#ff0000"
    assert notifier._severity_to_color("critical") == "#8b0000"


def test_build_payload(notifier):
    """Test Slack payload construction."""
    payload = notifier._build_payload(
        title="Test Title",
        message="Test Message",
        color="#ff0000",
        metadata={
            "tenant_id": "tenant-123",
            "agent_id": "agent-456",
            "reason": "Budget exceeded",
        },
    )

    assert payload["attachments"][0]["title"] == "Test Title"
    assert payload["attachments"][0]["text"] == "Test Message"
    assert payload["attachments"][0]["color"] == "#ff0000"
    assert len(payload["attachments"][0]["fields"]) >= 3


@pytest.mark.asyncio
async def test_send_slack_alert_helper(mock_redis):
    """Test async helper function."""
    notifier = Notifier(
        slack_webhook_url="https://hooks.slack.com/services/test",
        redis=mock_redis,
    )
    mock_redis.exists.return_value = False

    with patch("httpx.AsyncClient") as mock_client:
        mock_post = AsyncMock()
        mock_response = AsyncMock()
        mock_response.raise_for_status = AsyncMock()
        mock_post.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_response
        )
        mock_client.return_value.__aenter__.return_value.post = mock_post

        # Should not raise
        await send_slack_alert(
            alert_type="policy_violation",
            title="Test",
            message="Msg",
            severity="error",
            metadata={},
            notifier=notifier,
        )
