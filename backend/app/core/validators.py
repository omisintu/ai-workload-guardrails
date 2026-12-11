"""
Request validation and input sanitization.
Provides schemas for validating guardrail API requests and sanitizing inputs.
"""

from typing import List, Optional, Literal
from pydantic import BaseModel, Field, field_validator, ConfigDict
from pydantic.types import constr
import re
from app.core.logging import get_logger

logger = get_logger(__name__)


class Message(BaseModel):
    """OpenAI-compatible message object."""
    
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "role": "user",
            "content": "What is the capital of France?"
        }
    })
    
    role: Literal["system", "user", "assistant"] = Field(
        ..., 
        description="Role of the message sender"
    )
    content: str = Field(
        ..., 
        min_length=1,
        max_length=16000,
        description="Message content (1-16000 chars)"
    )


class ChatCompletionRequest(BaseModel):
    """OpenAI-compatible chat completion request with guardrail validation."""
    
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "model": "gpt-4",
            "messages": [
                {
                    "role": "user",
                    "content": "Hello, how are you?"
                }
            ],
            "max_tokens": 2048,
            "temperature": 0.7,
            "stream": False
        }
    })
    
    model: str = Field(
        ..., 
        min_length=1,
        max_length=100,
        description="Model identifier"
    )
    messages: List[Message] = Field(
        ..., 
        min_length=1,
        max_length=100,
        description="Array of message objects (1-100 messages)"
    )
    max_tokens: Optional[int] = Field(
        None, 
        ge=1,
        le=4096,
        description="Maximum tokens in response (1-4096)"
    )
    temperature: Optional[float] = Field(
        None,
        ge=0.0,
        le=2.0,
        description="Sampling temperature (0.0-2.0)"
    )
    top_p: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Nucleus sampling parameter (0.0-1.0)"
    )
    stream: Optional[bool] = Field(
        False,
        description="Enable streaming responses"
    )
    
    @field_validator("model")
    @classmethod
    def validate_model(cls, v: str) -> str:
        """Validate model identifier format."""
        # Allow alphanumeric, hyphens, underscores, dots
        if not re.match(r"^[a-zA-Z0-9._-]+$", v):
            raise ValueError("Invalid model identifier format")
        return v
    
    @field_validator("messages")
    @classmethod
    def validate_messages(cls, v: List[Message]) -> List[Message]:
        """Validate message array."""
        # Check total message length
        total_chars = sum(len(msg.content) for msg in v)
        if total_chars > 100000:
            raise ValueError("Total message content exceeds 100,000 characters")
        return v


class AWSCredentialsRequest(BaseModel):
    """Request for STS temporary AWS credentials."""
    
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "role_arn": "arn:aws:iam::123456789012:role/guardrail-agent-role",
            "duration_seconds": 3600
        }
    })
    
    role_arn: str = Field(
        ..., 
        min_length=20,
        max_length=2048,
        description="AWS IAM role ARN to assume"
    )
    duration_seconds: int = Field(
        3600,
        ge=900,
        le=43200,
        description="Credential duration in seconds (900-43200)"
    )
    
    @field_validator("role_arn")
    @classmethod
    def validate_arn(cls, v: str) -> str:
        """Validate AWS ARN format."""
        if not re.match(r"^arn:aws:iam::[0-9]{12}:role/[a-zA-Z0-9_.\-/]+$", v):
            raise ValueError("Invalid AWS IAM role ARN format")
        return v


class PolicyConfig(BaseModel):
    """Policy configuration for a tenant."""
    
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "enforcement_mode": "enforce",
            "daily_budget_usd": 100.0,
            "monthly_budget_usd": 2000.0,
            "max_session_cost_usd": 50.0,
            "max_iterations": 20,
            "max_identical_calls": 3,
            "allowed_models": ["gpt-4", "gpt-3.5-turbo"],
            "allowed_aws_role_arns": ["arn:aws:iam::123456789012:role/agent-role"]
        }
    })
    
    enforcement_mode: Literal["shadow", "enforce"] = Field(
        "shadow",
        description="Policy enforcement mode: shadow (log only) or enforce (block)"
    )
    daily_budget_usd: float = Field(
        ...,
        ge=0.01,
        le=1000000,
        description="Daily budget in USD (0.01-1000000)"
    )
    monthly_budget_usd: float = Field(
        ...,
        ge=0.01,
        le=10000000,
        description="Monthly budget in USD (0.01-10000000)"
    )
    max_session_cost_usd: float = Field(
        ...,
        ge=0.01,
        le=100000,
        description="Maximum cost per session in USD (0.01-100000)"
    )
    max_iterations: int = Field(
        10,
        ge=1,
        le=1000,
        description="Maximum iterations per session (1-1000)"
    )
    max_identical_calls: int = Field(
        3,
        ge=1,
        le=100,
        description="Maximum identical calls within loop TTL (1-100)"
    )
    allowed_models: List[str] = Field(
        ...,
        min_length=1,
        max_length=100,
        description="List of allowed model identifiers (1-100 models)"
    )
    allowed_aws_role_arns: Optional[List[str]] = Field(
        None,
        description="List of allowed AWS IAM role ARNs"
    )
    
    @field_validator("daily_budget_usd", "monthly_budget_usd")
    @classmethod
    def validate_budgets(cls, v: float) -> float:
        """Ensure budgets are reasonable."""
        if v <= 0:
            raise ValueError("Budget must be positive")
        return round(v, 2)
    
    @field_validator("monthly_budget_usd")
    @classmethod
    def monthly_exceeds_daily(cls, v: float, info) -> float:
        """Ensure monthly budget >= daily budget."""
        if "daily_budget_usd" in info.data and v < info.data["daily_budget_usd"]:
            raise ValueError("Monthly budget must be >= daily budget")
        return v
    
    @field_validator("allowed_aws_role_arns")
    @classmethod
    def validate_arns(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        """Validate AWS ARNs if provided."""
        if v:
            for arn in v:
                if not re.match(r"^arn:aws:iam::[0-9]{12}:role/[a-zA-Z0-9_.\-/]+$", arn):
                    raise ValueError(f"Invalid AWS IAM role ARN format: {arn}")
        return v


def sanitize_input(value: str) -> str:
    """
    Sanitize user input by removing control characters and limiting length.
    
    Args:
        value: Input string to sanitize
        
    Returns:
        Sanitized string
    """
    if not isinstance(value, str):
        return str(value)
    
    # Remove null bytes and other control characters (except newlines, tabs)
    sanitized = "".join(
        char for char in value 
        if char.isprintable() or char in ("\n", "\t", "\r")
    )
    
    # Trim excessive whitespace
    sanitized = " ".join(sanitized.split())
    
    return sanitized

