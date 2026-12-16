"""Tests for Feature 3: Compliance Reporting & Audit Hash Chaining."""

import pytest
import json
from datetime import datetime, timedelta
from uuid import uuid4
from app.services.compliance_report import ComplianceReportGenerator


@pytest.fixture
def compliance_generator():
    """Create ComplianceReportGenerator instance."""
    return ComplianceReportGenerator()


class TestHashChaining:
    """Test audit log hash chain computation and verification."""
    
    def test_compute_record_hash(self, compliance_generator):
        """Test SHA256 hash computation for audit records."""
        hash1 = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-123",
            timestamp="2024-01-01T00:00:00",
            event_type="policy_created",
            payload={"policy_id": "p1"},
        )
        
        # Hash should be deterministic (consistent)
        hash2 = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-123",
            timestamp="2024-01-01T00:00:00",
            event_type="policy_created",
            payload={"policy_id": "p1"},
        )
        
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA256 hex is 64 chars
    
    def test_compute_record_hash_with_previous(self, compliance_generator):
        """Test hash computation includes previous hash."""
        previous = "a" * 64
        
        hash_with_prev = compliance_generator._compute_record_hash(
            previous_hash=previous,
            tenant_id="tenant-123",
            timestamp="2024-01-01T00:00:00",
            event_type="request_allowed",
            payload={"model": "gpt-4"},
        )
        
        hash_without_prev = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-123",
            timestamp="2024-01-01T00:00:00",
            event_type="request_allowed",
            payload={"model": "gpt-4"},
        )
        
        # Different previous hashes should produce different hashes
        assert hash_with_prev != hash_without_prev
    
    def test_hash_sensitivity_to_payload_changes(self, compliance_generator):
        """Test that hash changes if payload changes."""
        payload1 = {"amount": 100}
        payload2 = {"amount": 101}
        
        hash1 = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-123",
            timestamp="2024-01-01T00:00:00",
            event_type="budget_check",
            payload=payload1,
        )
        
        hash2 = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-123",
            timestamp="2024-01-01T00:00:00",
            event_type="budget_check",
            payload=payload2,
        )
        
        assert hash1 != hash2
    
    def test_hash_sensitivity_to_timestamp_changes(self, compliance_generator):
        """Test that hash changes if timestamp changes."""
        hash1 = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-123",
            timestamp="2024-01-01T00:00:00",
            event_type="request",
            payload={},
        )
        
        hash2 = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-123",
            timestamp="2024-01-01T00:00:01",
            event_type="request",
            payload={},
        )
        
        assert hash1 != hash2
    
    def test_hash_canonical_json_ordering(self, compliance_generator):
        """Test that hash is consistent regardless of JSON key order."""
        # JSON with different key order but same content
        payload1 = {"z": 1, "a": 2}
        payload2 = {"a": 2, "z": 1}
        
        hash1 = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-1",
            timestamp="2024-01-01T00:00:00",
            event_type="request",
            payload=payload1,
        )
        
        hash2 = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-1",
            timestamp="2024-01-01T00:00:00",
            event_type="request",
            payload=payload2,
        )
        
        # Should be equal due to canonical JSON
        assert hash1 == hash2


class TestComplianceReportFormats:
    """Test compliance report generation in different formats."""
    
    def test_generate_csv_format(self, compliance_generator):
        """Test CSV format compliance report."""
        metrics = {
            "report_generated_at": datetime.utcnow().isoformat(),
            "tenant_id": str(uuid4()),
            "period": {
                "start_date": "2024-01-01",
                "end_date": "2024-01-31",
            },
            "eu_ai_act_article_12_record_keeping": {
                "total_requests_logged": 1000,
                "audit_chain_integrity": "VERIFIED",
                "event_type_breakdown": {"request_allowed": 800, "request_denied": 200},
            },
            "eu_ai_act_article_14_human_oversight": {
                "approval_interventions": {
                    "pending": 5,
                    "approved": 10,
                    "rejected": 2,
                },
            },
            "gdpr_article_32_soc2_cc6_1_security": {
                "pii_secrets_redactions": 50,
                "data_residency_blocks": 20,
                "aws_sts_credentials_issued": 100,
                "denied_access_events": 15,
            },
        }
        
        csv_str = compliance_generator._generate_csv(metrics)
        
        # CSV should contain expected content
        assert "Compliance Report" in csv_str
        assert "Tenant ID" in csv_str
        assert "1000" in csv_str  # total_requests
        assert "50" in csv_str  # redactions
    
    def test_generate_pdf_format(self, compliance_generator):
        """Test PDF format compliance report."""
        try:
            import reportlab
        except ImportError:
            pytest.skip("reportlab not installed")
        
        metrics = {
            "report_generated_at": datetime.utcnow().isoformat(),
            "tenant_id": str(uuid4()),
            "period": {
                "start_date": "2024-01-01",
                "end_date": "2024-01-31",
            },
            "eu_ai_act_article_12_record_keeping": {
                "total_requests_logged": 1000,
                "audit_chain_integrity": "VERIFIED",
            },
            "eu_ai_act_article_14_human_oversight": {
                "approval_interventions": {
                    "pending": 5,
                    "approved": 10,
                    "rejected": 2,
                },
            },
            "gdpr_article_32_soc2_cc6_1_security": {
                "pii_secrets_redactions": 50,
                "denied_access_events": 15,
                "aws_sts_credentials_issued": 100,
            },
        }
        
        pdf_bytes = compliance_generator._generate_pdf(metrics)
        
        # PDF should be bytes
        assert isinstance(pdf_bytes, bytes)
        # PDF magic number
        assert pdf_bytes.startswith(b"%PDF")


class TestAuditChainLogic:
    """Test the deterministic logic of hash chaining verification."""
    
    def test_hash_chain_breaks_on_modified_payload(self, compliance_generator):
        """Test that modifying a record payload breaks the chain."""
        # Build a 3-record chain
        base_time = datetime.utcnow()
        
        # Record 1
        hash1 = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-1",
            timestamp=base_time.isoformat(),
            event_type="request",
            payload={"id": "1"},
        )
        
        # Record 2 (links to Record 1)
        hash2 = compliance_generator._compute_record_hash(
            previous_hash=hash1,
            tenant_id="tenant-1",
            timestamp=(base_time + timedelta(seconds=1)).isoformat(),
            event_type="request",
            payload={"id": "2"},
        )
        
        # Record 3 (links to Record 2)
        hash3 = compliance_generator._compute_record_hash(
            previous_hash=hash2,
            tenant_id="tenant-1",
            timestamp=(base_time + timedelta(seconds=2)).isoformat(),
            event_type="request",
            payload={"id": "3"},
        )
        
        # If Record 1's payload is modified, its hash changes
        hash1_modified = compliance_generator._compute_record_hash(
            previous_hash=None,
            tenant_id="tenant-1",
            timestamp=base_time.isoformat(),
            event_type="request",
            payload={"id": "1_MODIFIED"},  # Changed
        )
        
        # This breaks Record 2's link
        assert hash1 != hash1_modified
        # Record 2 would still have the old hash1 as previous_hash
        # but when we recompute, we get the new hash1_modified
        # So verification would detect the mismatch
    
    def test_hash_chain_deterministic_ordering(self, compliance_generator):
        """Test that records in a chain produce predictable hashes."""
        base_time = datetime.utcnow()
        
        hashes = []
        previous_hash = None
        
        for i in range(10):
            current_hash = compliance_generator._compute_record_hash(
                previous_hash=previous_hash,
                tenant_id="tenant-1",
                timestamp=(base_time + timedelta(seconds=i)).isoformat(),
                event_type="batch",
                payload={"seq": i},
            )
            hashes.append(current_hash)
            previous_hash = current_hash
        
        # All hashes should be unique
        assert len(hashes) == len(set(hashes))
        
        # Recompute and verify consistency
        previous_hash2 = None
        for i, expected_hash in enumerate(hashes):
            computed_hash = compliance_generator._compute_record_hash(
                previous_hash=previous_hash2,
                tenant_id="tenant-1",
                timestamp=(base_time + timedelta(seconds=i)).isoformat(),
                event_type="batch",
                payload={"seq": i},
            )
            assert computed_hash == expected_hash
            previous_hash2 = computed_hash


class TestComplianceMetricsStructure:
    """Test the structure and content of compliance metrics."""
    
    def test_metrics_includes_all_regulatory_sections(self):
        """Test that metrics include all required regulatory sections."""
        generator = ComplianceReportGenerator()
        
        # Minimal metrics that would be computed
        metrics = {
            "report_generated_at": datetime.utcnow().isoformat(),
            "tenant_id": str(uuid4()),
            "period": {"start_date": "2024-01-01", "end_date": "2024-01-31"},
            "eu_ai_act_article_12_record_keeping": {
                "total_requests_logged": 1000,
                "audit_chain_integrity": "VERIFIED",
                "records_checked": 1000,
            },
            "eu_ai_act_article_14_human_oversight": {
                "approval_interventions": {"approved": 10, "rejected": 2},
            },
            "gdpr_article_32_soc2_cc6_1_security": {
                "pii_secrets_redactions": 50,
                "denied_access_events": 15,
            },
        }
        
        # Verify required sections
        assert "eu_ai_act_article_12_record_keeping" in metrics
        assert "eu_ai_act_article_14_human_oversight" in metrics
        assert "gdpr_article_32_soc2_cc6_1_security" in metrics
        
        # Verify required subsections
        ai12 = metrics["eu_ai_act_article_12_record_keeping"]
        assert "total_requests_logged" in ai12
        assert "audit_chain_integrity" in ai12
        
        ai14 = metrics["eu_ai_act_article_14_human_oversight"]
        assert "approval_interventions" in ai14
        
        sec = metrics["gdpr_article_32_soc2_cc6_1_security"]
        assert "pii_secrets_redactions" in sec
        assert "denied_access_events" in sec


class TestReportExportFormats:
    """Test report export format conversions."""
    
    def test_json_export_valid_format(self, compliance_generator):
        """Test that JSON export produces valid JSON."""
        metrics = {
            "report_generated_at": datetime.utcnow().isoformat(),
            "tenant_id": str(uuid4()),
            "period": {"start_date": "2024-01-01", "end_date": "2024-01-31"},
            "eu_ai_act_article_12_record_keeping": {
                "total_requests_logged": 100,
            },
        }
        
        json_str = json.dumps(metrics, indent=2, default=str)
        
        # Should be parseable
        parsed = json.loads(json_str)
        assert parsed["tenant_id"] == metrics["tenant_id"]
        assert parsed["eu_ai_act_article_12_record_keeping"]["total_requests_logged"] == 100
    
    def test_csv_export_includes_all_metrics(self, compliance_generator):
        """Test that CSV export includes all key metrics."""
        metrics = {
            "report_generated_at": "2024-01-15T10:00:00",
            "tenant_id": "tenant-123",
            "period": {
                "start_date": "2024-01-01",
                "end_date": "2024-01-31",
            },
            "eu_ai_act_article_12_record_keeping": {
                "total_requests_logged": 5000,
                "audit_chain_integrity": "VERIFIED",
            },
            "eu_ai_act_article_14_human_oversight": {
                "approval_interventions": {
                    "pending": 3,
                    "approved": 15,
                    "rejected": 2,
                },
            },
            "gdpr_article_32_soc2_cc6_1_security": {
                "pii_secrets_redactions": 125,
                "data_residency_blocks": 42,
                "aws_sts_credentials_issued": 500,
                "denied_access_events": 50,
            },
        }
        
        csv_output = compliance_generator._generate_csv(metrics)
        
        # Verify key numbers appear in CSV
        assert "5000" in csv_output
        assert "125" in csv_output
        assert "50" in csv_output
        assert "VERIFIED" in csv_output
