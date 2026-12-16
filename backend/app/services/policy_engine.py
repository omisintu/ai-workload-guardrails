from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field


class ToolPolicy(BaseModel):
    """Policy configuration for tool/function calling."""
    tool_name: str
    argument: str | None = None
    operator: Literal[">", "<", ">=", "<=", "==", "!="] | None = None
    threshold: float | None = None


class PolicyConfig(BaseModel):
    enforcement_mode: Literal["shadow", "enforce"] = "shadow"
    daily_budget_usd: float | None = Field(default=None, ge=0)
    monthly_budget_usd: float | None = Field(default=None, ge=0)
    max_session_cost_usd: float | None = Field(default=None, ge=0)
    max_iterations: int | None = Field(default=None, ge=1)
    allowed_models: list[str] = Field(default_factory=list)  # empty = any model
    allowed_aws_role_arns: list[str] = Field(default_factory=list)  # empty = none permitted
    
    # Feature 1: PII & Secrets Redaction
    pii_redaction_enabled: bool = False
    secret_scanning_enabled: bool = True
    allowed_regions: list[str] = Field(default_factory=list)  # empty = all regions allowed
    allowed_providers: list[str] = Field(default_factory=list)  # empty = all providers allowed (openai, bedrock, etc.)
    
    # Feature 2: Tool-Call Guardrails
    blocked_tools: list[str] = Field(default_factory=list)
    approval_required_rules: list[ToolPolicy] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Decision:
    allowed: bool  # whether the request may proceed
    violations: tuple[str, ...] = field(default_factory=tuple)
    mode: Literal["shadow", "enforce"] = "enforce"

    @property
    def shadow_violation(self) -> bool:
        return bool(self.violations) and self.allowed


def evaluate(
    policy: PolicyConfig | None,
    *,
    model: str | None = None,
    session_cost_usd: float = 0.0,
    session_iterations: int = 0,
    aws_role_arn: str | None = None,
) -> Decision:
    """Deterministic, side-effect-free policy check. No active policy => deny (fail closed)."""
    if policy is None:
        return Decision(False, ("no_active_policy",))

    v: list[str] = []
    if model is not None and policy.allowed_models and model not in policy.allowed_models:
        v.append(f"model_not_allowed:{model}")
    if policy.max_session_cost_usd is not None and session_cost_usd > policy.max_session_cost_usd:
        v.append("session_cost_exceeded")
    if policy.max_iterations is not None and session_iterations > policy.max_iterations:
        v.append("max_iterations_exceeded")
    if aws_role_arn is not None and aws_role_arn not in policy.allowed_aws_role_arns:
        v.append(f"aws_role_not_allowed:{aws_role_arn}")

    allowed = not v or policy.enforcement_mode == "shadow"
    return Decision(allowed, tuple(v), policy.enforcement_mode)
