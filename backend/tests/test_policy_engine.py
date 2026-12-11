import pytest
from pydantic import ValidationError

from app.services.policy_engine import PolicyConfig, evaluate

ROLE = "arn:aws:iam::123456789012:role/agent"


def pol(**kw) -> PolicyConfig:
    return PolicyConfig(
        **{"enforcement_mode": "enforce", "allowed_models": ["gpt-4o"], "max_session_cost_usd": 1.0,
           "max_iterations": 5, "allowed_aws_role_arns": [ROLE], **kw}
    )


def test_allows_compliant_request():
    d = evaluate(pol(), model="gpt-4o", session_cost_usd=0.5, session_iterations=5, aws_role_arn=ROLE)
    assert d.allowed and not d.violations and not d.shadow_violation


def test_enforce_denies_each_violation():
    cases = [
        ({"model": "gpt-5"}, "model_not_allowed:gpt-5"),
        ({"session_cost_usd": 1.01}, "session_cost_exceeded"),
        ({"session_iterations": 6}, "max_iterations_exceeded"),
        ({"aws_role_arn": "arn:other"}, "aws_role_not_allowed:arn:other"),
    ]
    for kwargs, violation in cases:
        d = evaluate(pol(), **kwargs)
        assert not d.allowed and d.violations == (violation,)


def test_shadow_allows_but_reports():
    d = evaluate(pol(enforcement_mode="shadow"), model="gpt-5", session_iterations=99)
    assert d.allowed and d.shadow_violation and len(d.violations) == 2


def test_empty_allowed_models_means_any_and_unset_limits_ignored():
    d = evaluate(PolicyConfig(enforcement_mode="enforce"), model="anything", session_cost_usd=1e6)
    assert d.allowed


def test_role_denied_when_none_configured():
    assert not evaluate(PolicyConfig(enforcement_mode="enforce"), aws_role_arn=ROLE).allowed


def test_no_policy_fails_closed():
    d = evaluate(None, model="gpt-4o")
    assert not d.allowed and d.violations == ("no_active_policy",)


def test_config_validation_from_jsonb_dict():
    with pytest.raises(ValidationError):
        PolicyConfig.model_validate({"enforcement_mode": "audit"})
    assert PolicyConfig.model_validate({}).enforcement_mode == "shadow"
