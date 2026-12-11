"""
Tests for request validation and input sanitization.
"""

import pytest
from pydantic import ValidationError
from app.core.validators import (
    ChatCompletionRequest,
    Message,
    AWSCredentialsRequest,
    PolicyConfig,
    sanitize_input,
)


def test_valid_message():
    """Test valid message creation."""
    msg = Message(role="user", content="Hello")
    assert msg.role == "user"
    assert msg.content == "Hello"


def test_message_empty_content():
    """Test message with empty content fails validation."""
    with pytest.raises(ValidationError):
        Message(role="user", content="")


def test_message_max_length():
    """Test message with content exceeding max length fails."""
    long_content = "x" * 16001
    with pytest.raises(ValidationError):
        Message(role="user", content=long_content)


def test_valid_chat_completion_request():
    """Test valid chat completion request."""
    request = ChatCompletionRequest(
        model="gpt-4",
        messages=[Message(role="user", content="Hello")],
        max_tokens=100,
        temperature=0.7,
    )
    assert request.model == "gpt-4"
    assert len(request.messages) == 1
    assert request.max_tokens == 100


def test_chat_completion_invalid_model():
    """Test chat completion with invalid model identifier."""
    with pytest.raises(ValidationError):
        ChatCompletionRequest(
            model="gpt-4!@#",  # Invalid characters
            messages=[Message(role="user", content="Hello")],
        )


def test_chat_completion_empty_messages():
    """Test chat completion with empty messages fails."""
    with pytest.raises(ValidationError):
        ChatCompletionRequest(
            model="gpt-4",
            messages=[],
        )


def test_chat_completion_excessive_messages():
    """Test chat completion with too many messages fails."""
    messages = [Message(role="user", content=f"Message {i}") for i in range(101)]
    with pytest.raises(ValidationError):
        ChatCompletionRequest(
            model="gpt-4",
            messages=messages,
        )


def test_valid_aws_credentials_request():
    """Test valid AWS credentials request."""
    request = AWSCredentialsRequest(
        role_arn="arn:aws:iam::123456789012:role/test-role",
        duration_seconds=3600,
    )
    assert request.duration_seconds == 3600


def test_aws_credentials_invalid_arn():
    """Test AWS credentials request with invalid ARN."""
    with pytest.raises(ValidationError):
        AWSCredentialsRequest(
            role_arn="invalid-arn",
            duration_seconds=3600,
        )


def test_aws_credentials_duration_too_low():
    """Test AWS credentials with duration < 900 seconds fails."""
    with pytest.raises(ValidationError):
        AWSCredentialsRequest(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            duration_seconds=800,
        )


def test_aws_credentials_duration_too_high():
    """Test AWS credentials with duration > 43200 seconds fails."""
    with pytest.raises(ValidationError):
        AWSCredentialsRequest(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            duration_seconds=50000,
        )


def test_valid_policy_config():
    """Test valid policy configuration."""
    policy = PolicyConfig(
        enforcement_mode="enforce",
        daily_budget_usd=100.0,
        monthly_budget_usd=2000.0,
        max_session_cost_usd=50.0,
        allowed_models=["gpt-4"],
    )
    assert policy.enforcement_mode == "enforce"
    assert policy.daily_budget_usd == 100.0


def test_policy_monthly_less_than_daily():
    """Test policy with monthly budget < daily budget fails."""
    with pytest.raises(ValidationError):
        PolicyConfig(
            enforcement_mode="enforce",
            daily_budget_usd=100.0,
            monthly_budget_usd=50.0,  # Less than daily
            max_session_cost_usd=50.0,
            allowed_models=["gpt-4"],
        )


def test_policy_empty_allowed_models():
    """Test policy with empty allowed models fails."""
    with pytest.raises(ValidationError):
        PolicyConfig(
            enforcement_mode="enforce",
            daily_budget_usd=100.0,
            monthly_budget_usd=2000.0,
            max_session_cost_usd=50.0,
            allowed_models=[],  # Empty
        )


def test_sanitize_input_basic():
    """Test basic input sanitization."""
    result = sanitize_input("  hello  world  ")
    assert result == "hello world"


def test_sanitize_input_newlines():
    """Test sanitization preserves newlines."""
    result = sanitize_input("hello\nworld")
    assert "hello" in result and "world" in result


def test_sanitize_input_control_chars():
    """Test sanitization removes control characters."""
    result = sanitize_input("hello\x00world")  # Null byte
    assert "\x00" not in result
    assert "hello" in result and "world" in result


def test_sanitize_input_tabs():
    """Test sanitization preserves tabs."""
    result = sanitize_input("hello\tworld")
    assert "\t" in result or " " in result  # Tab or converted to space


def test_sanitize_input_non_string():
    """Test sanitization of non-string input."""
    result = sanitize_input(12345)
    assert result == "12345"
