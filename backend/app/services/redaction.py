"""PII and secret redaction service with deterministic placeholder mapping."""

import json
import re
from dataclasses import dataclass
from typing import Any

try:
    from presidio_analyzer import AnalyzerEngine
    from presidio_anonymizer import AnonymizerEngine
    PRESIDIO_AVAILABLE = True
except ImportError:
    PRESIDIO_AVAILABLE = False


@dataclass
class RedactionResult:
    """Result of redaction with original -> placeholder mapping."""
    redacted_text: str
    mapping: dict[str, str]  # placeholder -> original value
    detected_pii_count: int


class SecretRedactor:
    """Deterministic regex-based secret detection (high-confidence patterns)."""
    
    # High-confidence patterns
    PATTERNS = {
        "AWS_ACCESS_KEY": r"AKIA[0-9A-Z]{16}",
        "AWS_SECRET_KEY": r"(?i)aws_secret_access_key\s*=\s*[^\s]+",
        "BEARER_TOKEN": r"(?i)bearer\s+[A-Za-z0-9\-._~+/]+=*",
        "OPENAI_KEY": r"sk-[A-Za-z0-9]{20,}",  # At least 20 chars after sk-
        "PRIVATE_KEY_HEADER": r"-----BEGIN [A-Z0-9 ]+ PRIVATE KEY-----",
        "CREDIT_CARD": r"\b(?:\d{4}[\s\-]?){3}\d{4}\b",
    }
    
    def __init__(self):
        self.counter = 0
    
    def redact(self, text: str, enabled: bool = True) -> RedactionResult:
        """Find and redact secrets with deterministic placeholders."""
        if not enabled or not text:
            return RedactionResult(text, {}, 0)
        
        redacted = text
        mapping = {}
        count = 0
        
        for secret_type, pattern in self.PATTERNS.items():
            matches = re.finditer(pattern, text)
            for match in matches:
                original = match.group(0)
                # Use deterministic placeholder based on secret type
                placeholder = f"<{secret_type}_{count + 1}>"
                mapping[placeholder] = original
                redacted = redacted.replace(original, placeholder, 1)
                count += 1
        
        return RedactionResult(redacted, mapping, count)


class PIIRedactor:
    """PII detection using Presidio (with fallback regex)."""
    
    def __init__(self):
        self.counter = 0
        self.analyzer = None
        self.anonymizer = None
        
        if PRESIDIO_AVAILABLE:
            try:
                self.analyzer = AnalyzerEngine()
                self.anonymizer = AnonymizerEngine()
            except Exception:
                # Fallback if model loading fails
                self.analyzer = None
                self.anonymizer = None
    
    def redact(self, text: str, enabled: bool = True) -> RedactionResult:
        """Detect and redact PII with deterministic placeholders."""
        if not enabled or not text:
            return RedactionResult(text, {}, 0)
        
        if self.analyzer and self.anonymizer:
            return self._redact_with_presidio(text)
        else:
            return self._redact_with_fallback_regex(text)
    
    def _redact_with_presidio(self, text: str) -> RedactionResult:
        """Use Presidio for PII detection."""
        try:
            results = self.analyzer.analyze(text=text, language="en")
        except Exception:
            # Fallback if analysis fails
            return self._redact_with_fallback_regex(text)
        
        mapping = {}
        redacted = text
        pii_map = {}  # Store detected entities by type
        
        # Sort by span to avoid offset issues
        for result in sorted(results, key=lambda x: x.start, reverse=True):
            entity_type = result.entity_type
            original = text[result.start:result.end]
            
            # Create deterministic placeholder
            if entity_type not in pii_map:
                pii_map[entity_type] = 0
            pii_map[entity_type] += 1
            
            placeholder = f"<{entity_type}_{pii_map[entity_type]}>"
            mapping[placeholder] = original
            
            # Replace from end to beginning to preserve offsets
            redacted = redacted[:result.start] + placeholder + redacted[result.end:]
        
        return RedactionResult(redacted, mapping, sum(pii_map.values()))
    
    def _redact_with_fallback_regex(self, text: str) -> RedactionResult:
        """Fallback regex patterns for email, phone, SSN."""
        mapping = {}
        redacted = text
        count = 0
        
        # Email regex
        email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
        for match in re.finditer(email_pattern, text):
            original = match.group(0)
            count += 1
            placeholder = f"<EMAIL_{count}>"
            mapping[placeholder] = original
            redacted = redacted.replace(original, placeholder, 1)
        
        # US Phone
        phone_pattern = r"\b(?:\d{3}[-.]?\d{3}[-.]?\d{4}|\(?\d{3}\)?\s?\d{3}[-.]?\d{4})\b"
        for match in re.finditer(phone_pattern, text):
            original = match.group(0)
            count += 1
            placeholder = f"<PHONE_{count}>"
            mapping[placeholder] = original
            redacted = redacted.replace(original, placeholder, 1)
        
        # US SSN
        ssn_pattern = r"\b\d{3}-\d{2}-\d{4}\b"
        for match in re.finditer(ssn_pattern, text):
            original = match.group(0)
            count += 1
            placeholder = f"<SSN_{count}>"
            mapping[placeholder] = original
            redacted = redacted.replace(original, placeholder, 1)
        
        return RedactionResult(redacted, mapping, count)


class TextRedactor:
    """Main redaction orchestrator combining secrets + PII."""
    
    def __init__(self):
        self.secret_redactor = SecretRedactor()
        self.pii_redactor = PIIRedactor()
    
    def redact(
        self,
        text: str,
        secret_scanning_enabled: bool = True,
        pii_redaction_enabled: bool = False,
    ) -> RedactionResult:
        """Redact both secrets and PII sequentially."""
        if not text:
            return RedactionResult(text, {}, 0)
        
        # Step 1: Redact secrets
        secret_result = self.secret_redactor.redact(text, secret_scanning_enabled)
        
        # Step 2: Redact PII from already-redacted secret text
        pii_result = self.pii_redactor.redact(
            secret_result.redacted_text, pii_redaction_enabled
        )
        
        # Merge mappings
        combined_mapping = {**secret_result.mapping, **pii_result.mapping}
        total_count = secret_result.detected_pii_count + pii_result.detected_pii_count
        
        return RedactionResult(
            pii_result.redacted_text,
            combined_mapping,
            total_count,
        )
    
    def rehydrate(self, text: str, mapping: dict[str, str]) -> str:
        """Replace placeholders back with original values."""
        if not text or not mapping:
            return text
        
        rehydrated = text
        for placeholder, original in mapping.items():
            rehydrated = rehydrated.replace(placeholder, original)
        
        return rehydrated


class DataResidencyValidator:
    """Validate provider and region against allowed lists."""
    
    @staticmethod
    def validate(
        provider: str,
        region: str,
        allowed_providers: list[str],
        allowed_regions: list[str],
    ) -> tuple[bool, str | None]:
        """
        Validate that provider and region are allowed.
        Returns (is_allowed, reason_if_denied).
        """
        # Empty list = all allowed
        if allowed_providers and provider not in allowed_providers:
            return False, f"DATA_RESIDENCY_VIOLATION: provider '{provider}' not in {allowed_providers}"
        
        if allowed_regions and region not in allowed_regions:
            return False, f"DATA_RESIDENCY_VIOLATION: region '{region}' not in {allowed_regions}"
        
        return True, None
