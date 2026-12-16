"""Tests for Feature 2: Tool-Call Guardrails (Human-in-the-Loop Approval)."""

import pytest
from datetime import datetime, timedelta
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.tool_guardrail import ToolGuardrail
from app.services.policy_engine import PolicyConfig


@pytest.fixture
def tool_guardrail_service():
    """Create ToolGuardrail service instance."""
    return ToolGuardrail()


class TestToolEvaluation:
    """Test tool policy evaluation logic."""
    
    def test_blocked_tool_returns_deny(self, tool_guardrail_service):
        """Test that blocked tools are immediately denied."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=["delete_database", "drop_table"],
            approval_required_rules=[],
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="delete_database",
            tool_arguments={"table": "users"},
        )
        
        assert decision == "DENY"
        assert "blocked" in reason.lower()
    
    def test_allowed_tool_with_no_rules(self, tool_guardrail_service):
        """Test that tools not in blocked list and without rules return ALLOW."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=["delete_database"],
            approval_required_rules=[],
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="read_user",
            tool_arguments={"user_id": "123"},
        )
        
        assert decision == "ALLOW"
        assert reason is None
    
    def test_approval_threshold_greater_than(self, tool_guardrail_service):
        """Test approval threshold with > operator."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=[],
            approval_required_rules=[
                {
                    "tool_name": "issue_refund",
                    "argument": "amount",
                    "operator": ">",
                    "threshold": 500,
                }
            ],
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="issue_refund",
            tool_arguments={"amount": 1200, "reason": "customer complaint"},
        )
        
        assert decision == "REQUIRE_APPROVAL"
    
    def test_approval_threshold_below_limit_allows(self, tool_guardrail_service):
        """Test approval threshold: amount below limit allows execution."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=[],
            approval_required_rules=[
                {
                    "tool_name": "issue_refund",
                    "argument": "amount",
                    "operator": ">",
                    "threshold": 500,
                }
            ],
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="issue_refund",
            tool_arguments={"amount": 100, "reason": "small refund"},
        )
        
        assert decision == "ALLOW"
        assert reason is None
    
    def test_all_comparison_operators(self, tool_guardrail_service):
        """Test all 6 comparison operators: >, <, >=, <=, ==, !=."""
        test_cases = [
            (">", {"test_val": 100}, 50, "REQUIRE_APPROVAL"),
            ("<", {"test_val": 50}, 100, "REQUIRE_APPROVAL"),
            (">=", {"test_val": 100}, 100, "REQUIRE_APPROVAL"),
            ("<=", {"test_val": 100}, 150, "REQUIRE_APPROVAL"),
            ("==", {"test_val": 100.0}, 100, "REQUIRE_APPROVAL"),
            ("!=", {"test_val": 100}, 150, "REQUIRE_APPROVAL"),
        ]
        
        for operator, arguments, threshold, expected in test_cases:
            policy = PolicyConfig(
                tenant_id="tenant-1",
                enforcement_mode="enforce",
                blocked_tools=[],
                approval_required_rules=[
                    {
                        "tool_name": "test_tool",
                        "argument": "test_val",
                        "operator": operator,
                        "threshold": threshold,
                    }
                ],
            )
            
            decision, _ = tool_guardrail_service.evaluate(
                policy=policy,
                tool_name="test_tool",
                tool_arguments=arguments,
            )
            
            assert decision == expected, f"Operator {operator} failed"
    
    def test_missing_argument_in_rule_allows(self, tool_guardrail_service):
        """Test that missing arguments in tool call don't trigger approval rules."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=[],
            approval_required_rules=[
                {
                    "tool_name": "transfer_funds",
                    "argument": "amount",
                    "operator": ">",
                    "threshold": 1000,
                }
            ],
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="transfer_funds",
            tool_arguments={"recipient": "user@example.com"},
        )
        
        # Should allow if argument is missing
        assert decision == "ALLOW"
    
    def test_no_policy_denies_access(self, tool_guardrail_service):
        """Test that requests with no policy are denied."""
        decision, reason = tool_guardrail_service.evaluate(
            policy=None,
            tool_name="read_user",
            tool_arguments={},
        )
        
        assert decision == "DENY"


class TestEndToEndWorkflows:
    """Test end-to-end tool-call workflows."""
    
    def test_delete_database_blocked_immediately(self, tool_guardrail_service):
        """Test that delete_database is blocked immediately."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=["delete_database", "drop_table"],
            approval_required_rules=[],
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="delete_database",
            tool_arguments={"database": "production", "confirm": True},
        )
        
        assert decision == "DENY"
        assert "blocked" in reason.lower()
    
    def test_issue_refund_requires_approval(self, tool_guardrail_service):
        """Test that high-value refund requires approval."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=[],
            approval_required_rules=[
                {
                    "tool_name": "issue_refund",
                    "argument": "amount",
                    "operator": ">",
                    "threshold": 500,
                }
            ],
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="issue_refund",
            tool_arguments={"amount": 1200, "reason": "customer complaint"},
        )
        
        assert decision == "REQUIRE_APPROVAL"
    
    def test_low_value_refund_allowed(self, tool_guardrail_service):
        """Test that low-value refund is allowed without approval."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=[],
            approval_required_rules=[
                {
                    "tool_name": "issue_refund",
                    "argument": "amount",
                    "operator": ">",
                    "threshold": 500,
                }
            ],
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="issue_refund",
            tool_arguments={"amount": 100, "reason": "defective product"},
        )
        
        assert decision == "ALLOW"
        assert reason is None
    
    def test_multiple_blocked_tools(self, tool_guardrail_service):
        """Test policy with multiple blocked tools."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=["delete_database", "drop_table", "truncate_table", "purge_data"],
            approval_required_rules=[],
        )
        
        # Test each blocked tool
        for tool in ["delete_database", "drop_table", "truncate_table", "purge_data"]:
            decision, reason = tool_guardrail_service.evaluate(
                policy=policy,
                tool_name=tool,
                tool_arguments={},
            )
            assert decision == "DENY", f"{tool} should be blocked"


class TestMultiplePolicies:
    """Test policy combinations."""
    
    def test_blocked_takes_precedence_over_approval_rules(
        self, tool_guardrail_service
    ):
        """Test that blocked status overrides approval rules."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=["delete_database"],
            approval_required_rules=[
                {
                    "tool_name": "delete_database",
                    "argument": "amount",
                    "operator": "<",
                    "threshold": 100,
                }
            ],
        )
        
        # Even though amount < 100, the tool is blocked
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="delete_database",
            tool_arguments={"amount": 50},
        )
        
        assert decision == "DENY"
    
    def test_multiple_approval_rules_any_match(self, tool_guardrail_service):
        """Test that any matching approval rule triggers approval."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=[],
            approval_required_rules=[
                {
                    "tool_name": "transfer_funds",
                    "argument": "amount",
                    "operator": ">",
                    "threshold": 1000,
                },
                {
                    "tool_name": "transfer_funds",
                    "argument": "risk_level",
                    "operator": "==",
                    "threshold": 5,
                },
            ],
        )
        
        # Matches first rule (amount > 1000)
        decision1, _ = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="transfer_funds",
            tool_arguments={"amount": 2000, "risk_level": 1},
        )
        assert decision1 == "REQUIRE_APPROVAL"
        
        # Matches second rule (risk_level == 5)
        decision2, _ = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="transfer_funds",
            tool_arguments={"amount": 100, "risk_level": 5},
        )
        assert decision2 == "REQUIRE_APPROVAL"


class TestShadowMode:
    """Test shadow mode behavior (observability without enforcement)."""
    
    def test_shadow_mode_still_evaluates_blocked_tools(
        self, tool_guardrail_service
    ):
        """Test that shadow mode still evaluates but doesn't enforce blocking."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="shadow",
            blocked_tools=["delete_database"],
            approval_required_rules=[],
        )
        
        # Policy evaluation still returns DENY decision
        # Enforcement is handled at the API layer
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="delete_database",
            tool_arguments={"table": "users"},
        )
        
        assert decision == "DENY"
        assert "blocked" in reason.lower()
    
    def test_shadow_mode_still_evaluates_approvals(
        self, tool_guardrail_service
    ):
        """Test that shadow mode still identifies approval-required calls."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="shadow",
            blocked_tools=[],
            approval_required_rules=[
                {
                    "tool_name": "issue_refund",
                    "argument": "amount",
                    "operator": ">",
                    "threshold": 500,
                }
            ],
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="issue_refund",
            tool_arguments={"amount": 1200},
        )
        
        assert decision == "REQUIRE_APPROVAL"


class TestErrorHandling:
    """Test error handling and edge cases."""
    
    def test_non_numeric_argument_treated_as_safe(
        self, tool_guardrail_service
    ):
        """Test that non-numeric arguments in numeric rules are safe-defaulted."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=[],
            approval_required_rules=[
                {
                    "tool_name": "process_data",
                    "argument": "count",
                    "operator": ">",
                    "threshold": 100,
                }
            ],
        )
        
        # count is a string, not numeric
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="process_data",
            tool_arguments={"count": "many"},
        )
        
        # Should allow (safe default for unparseable arguments)
        assert decision == "ALLOW"
    
    def test_empty_arguments_dict(self, tool_guardrail_service):
        """Test tool call with empty arguments."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=[],
            approval_required_rules=[],
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="get_status",
            tool_arguments={},
        )
        
        assert decision == "ALLOW"
        assert reason is None
    
    def test_empty_approval_rules_list(self, tool_guardrail_service):
        """Test policy with empty approval rules list."""
        policy = PolicyConfig(
            tenant_id="tenant-1",
            enforcement_mode="enforce",
            blocked_tools=[],
            approval_required_rules=[],  # Empty list (not None)
        )
        
        decision, reason = tool_guardrail_service.evaluate(
            policy=policy,
            tool_name="read_user",
            tool_arguments={"user_id": "123"},
        )
        
        assert decision == "ALLOW"
        assert reason is None
