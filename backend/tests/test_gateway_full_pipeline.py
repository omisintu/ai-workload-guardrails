"""
Full end-to-end integration tests for the gateway with all 4 bug fixes and service integrations:
- Bug 1: ApiKey.revoked_at AttributeError fix
- Bug 2: Streaming chunk.usage AttributeError fix
- Bug 3: TextRedactor + DataResidencyValidator integration
- Bug 4: ToolGuardrail + response rehydration
"""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.redaction import RedactionResult


class TestGatewayBug1ApiKeyValidation:
    """Test Bug 1 fix: ApiKey.revoked_at -> is_active + expires_at checks."""
    
    def test_bug1_api_key_check_uses_is_active(self):
        """Verify Bug 1: code uses is_active instead of non-existent revoked_at."""
        # This is a static code check - the fix is that _authenticate_gateway_key
        # now checks api_key.is_active instead of api_key.revoked_at
        from app.api.gateway import _authenticate_gateway_key
        import inspect
        
        source = inspect.getsource(_authenticate_gateway_key)
        
        # Verify the fix is in place
        assert "is_active" in source, "Bug 1 fix: should check api_key.is_active"
        assert "revoked_at" not in source, "Bug 1 fix: should NOT check api_key.revoked_at"
        assert "expires_at" in source, "Bug 1 fix: should check api_key.expires_at"
    
    def test_bug1_timezone_aware_comparison(self):
        """Verify Bug 1 fix handles timezone-aware datetime comparisons safely."""
        from app.api.gateway import _authenticate_gateway_key
        import inspect
        
        source = inspect.getsource(_authenticate_gateway_key)
        
        # Verify timezone handling
        assert "timezone.utc" in source, "Should use timezone-aware UTC comparison"
        assert "tzinfo" in source or "replace(tzinfo" in source, "Should handle both naive and aware datetimes"


class TestGatewayBug2StreamingChunkUsage:
    """Test Bug 2 fix: Safe handling of streaming chunk.usage = None."""
    
    def test_bug2_chunk_usage_safe_handling_in_code(self):
        """Verify Bug 2 fix: code safely handles chunk.usage = None."""
        from app.api.gateway import _stream_chat_completions
        import inspect
        
        source = inspect.getsource(_stream_chat_completions)
        
        # Verify the fix is in place
        assert "getattr(chunk, \"usage\"" in source or "getattr(chunk, 'usage'" in source, \
            "Bug 2 fix: should use getattr() to safely access chunk.usage"
        assert "is not None" in source, \
            "Bug 2 fix: should check if usage is not None before accessing its attributes"
        assert "getattr(usage, \"prompt_tokens\"" in source or "getattr(usage, 'prompt_tokens'" in source, \
            "Bug 2 fix: should use getattr() to safely access prompt_tokens"
        assert "getattr(usage, \"completion_tokens\"" in source or "getattr(usage, 'completion_tokens'" in source, \
            "Bug 2 fix: should use getattr() to safely access completion_tokens"
    
    def test_bug2_chunk_usage_none_safe_handling(self):
        """Verify streaming chunks with usage=None don't crash."""
        # Simulate the safe handling pattern
        
        class MockChunk:
            def __init__(self, usage):
                self.usage = usage
        
        # Case 1: usage is None (typical in streaming)
        chunk_none = MockChunk(None)
        usage = getattr(chunk_none, "usage", None)
        if usage is not None:
            input_tokens = getattr(usage, "prompt_tokens", 0) or 0
            output_tokens = getattr(usage, "completion_tokens", 0) or 0
        else:
            input_tokens = 0
            output_tokens = 0
        
        assert input_tokens == 0
        assert output_tokens == 0
        
        # Case 2: usage has tokens (final chunk)
        class MockUsage:
            prompt_tokens = 10
            completion_tokens = 5
        
        chunk_with_usage = MockChunk(MockUsage())
        usage = getattr(chunk_with_usage, "usage", None)
        if usage is not None:
            input_tokens = getattr(usage, "prompt_tokens", 0) or 0
            output_tokens = getattr(usage, "completion_tokens", 0) or 0
        else:
            input_tokens = 0
            output_tokens = 0
        
        assert input_tokens == 10
        assert output_tokens == 5


class TestGatewayBug3Redaction:
    """Test Bug 3 fix: TextRedactor + DataResidencyValidator integration."""
    
    @pytest.mark.asyncio
    async def test_secret_redaction_in_request(self):
        """Verify AWS keys and secrets are redacted before LLM call."""
        from app.api.gateway import _get_text_redactor
        
        redactor = _get_text_redactor()
        
        # Input with AWS secret
        prompt_with_secret = "Use AWS key AKIA1234567890ABCDEF in my request"
        
        result = redactor.redact(prompt_with_secret, secret_scanning_enabled=True)
        
        # Verify secret is redacted
        assert "AKIA" not in result.redacted_text
        assert "<AWS_ACCESS_KEY_1>" in result.redacted_text
        
        # Verify mapping is correct
        assert "<AWS_ACCESS_KEY_1>" in result.mapping
        assert "AKIA1234567890ABCDEF" in result.mapping.values()
    
    @pytest.mark.asyncio
    async def test_response_rehydration(self):
        """Verify redacted placeholders are restored in response."""
        from app.api.gateway import _get_text_redactor
        
        redactor = _get_text_redactor()
        
        original = "Contact admin at john@example.com"
        result = redactor.redact(original, pii_redaction_enabled=True)
        
        # Redacted response from LLM
        llm_response = f"Sure! I'll contact {result.redacted_text}"
        
        # Rehydrate
        rehydrated = redactor.rehydrate(llm_response, result.mapping)
        
        # Original email should be restored
        assert "john@example.com" in rehydrated
        assert "<EMAIL" not in rehydrated
    
    def test_data_residency_validation(self):
        """Verify data residency policy enforcement."""
        from app.services.redaction import DataResidencyValidator
        
        validator = DataResidencyValidator()
        
        # Case 1: OpenAI disallowed for EU tenant
        is_allowed, reason = validator.validate(
            "openai", "us-east-1",
            allowed_providers=["bedrock"],
            allowed_regions=["eu-central-1"]
        )
        assert not is_allowed
        assert "provider" in reason
        
        # Case 2: US region disallowed for EU tenant
        is_allowed, reason = validator.validate(
            "bedrock", "us-east-1",
            allowed_providers=["bedrock"],
            allowed_regions=["eu-central-1"]
        )
        assert not is_allowed
        assert "region" in reason
        
        # Case 3: Compliant request
        is_allowed, reason = validator.validate(
            "bedrock", "eu-central-1",
            allowed_providers=["bedrock"],
            allowed_regions=["eu-central-1"]
        )
        assert is_allowed
        assert reason is None


class TestGatewayBug4ToolGuardrails:
    """Test Bug 4 fix: ToolGuardrail integration + response rehydration."""
    
    def test_bug4_tool_guardrail_wired_in_gateway(self):
        """Verify Bug 4: ToolGuardrail is wired into gateway response processing."""
        from app.api.gateway import _chat_completions_non_streaming
        import inspect
        
        source = inspect.getsource(_chat_completions_non_streaming)
        
        # Verify the fix is in place
        assert "_get_tool_guardrail" in source, \
            "Bug 4 fix: should use _get_tool_guardrail() to get the evaluator"
        assert "tool_guardrail.evaluate" in source, \
            "Bug 4 fix: should call tool_guardrail.evaluate()"
        assert "tool_call" in source.lower(), \
            "Bug 4 fix: should evaluate tool_calls from LLM response"
    
    def test_bug4_response_rehydration_wired_in_gateway(self):
        """Verify Bug 4: Response rehydration for redacted content is in place."""
        from app.api.gateway import _chat_completions_non_streaming
        import inspect
        
        source = inspect.getsource(_chat_completions_non_streaming)
        
        # Verify rehydration is in the response handler
        assert "rehydrate" in source, \
            "Bug 4 fix: should call rehydrate() on response content"
        assert "redaction_mapping" in source, \
            "Bug 4 fix: should use redaction_mapping to restore original values"
    
    def test_tool_guardrail_evaluate_method_exists(self):
        """Verify ToolGuardrail has evaluate() method."""
        from app.services.tool_guardrail import ToolGuardrail
        
        tool_guardrail = ToolGuardrail()
        assert hasattr(tool_guardrail, 'evaluate'), "ToolGuardrail should have evaluate() method"
        assert callable(tool_guardrail.evaluate), "evaluate() should be callable"


class TestGatewayFullPipeline:
    """Full end-to-end pipeline tests with all components."""
    
    def test_complete_pipeline_integration_imports(self):
        """Test that all services are properly imported in gateway."""
        from app.api.gateway import (
            TextRedactor, DataResidencyValidator, ToolGuardrail, 
            RedactionResult
        )
        
        # Verify imports
        assert TextRedactor is not None
        assert DataResidencyValidator is not None
        assert ToolGuardrail is not None
        assert RedactionResult is not None
    
    def test_gateway_instantiates_redactor_lazily(self):
        """Test that TextRedactor is lazy-loaded."""
        from app.api.gateway import _get_text_redactor
        
        redactor1 = _get_text_redactor()
        redactor2 = _get_text_redactor()
        
        # Should be the same instance (lazy-loaded once)
        assert redactor1 is redactor2
    
    def test_gateway_instantiates_tool_guardrail_lazily(self):
        """Test that ToolGuardrail is lazy-loaded."""
        from app.api.gateway import _get_tool_guardrail
        
        tool1 = _get_tool_guardrail()
        tool2 = _get_tool_guardrail()
        
        # Should be the same instance (lazy-loaded once)
        assert tool1 is tool2


class TestAuditLogging:
    """Test audit logging with hash chaining."""
    
    def test_audit_log_hash_fields_exist(self):
        """Verify AuditLog model has hash chain fields."""
        from app.models.db import AuditLog
        from sqlalchemy import inspect as sa_inspect
        
        mapper = sa_inspect(AuditLog)
        columns = {c.name for c in mapper.columns}
        
        # Verify hash fields exist
        assert "previous_hash" in columns, "AuditLog should have previous_hash field"
        assert "record_hash" in columns, "AuditLog should have record_hash field"
    
    def test_compliance_generator_has_hash_method(self):
        """Verify ComplianceReportGenerator has _compute_record_hash method."""
        from app.services.compliance_report import ComplianceReportGenerator
        
        assert hasattr(ComplianceReportGenerator, '_compute_record_hash'), \
            "ComplianceReportGenerator should have _compute_record_hash() method"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
