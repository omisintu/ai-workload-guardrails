"""Compliance & audit reporting for EU AI Act, GDPR, and SOC2 controls."""

import json
import csv
import hashlib
from datetime import datetime
from io import StringIO, BytesIO
from typing import Literal
from uuid import UUID

from sqlalchemy import and_, select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.db import AuditLog, ToolApprovalRequest

logger = get_logger(__name__)


class ComplianceReportGenerator:
    """Generate compliance evidence exports (CSV, JSON, PDF) with audit chain verification."""
    
    async def generate_report(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        start_date: datetime,
        end_date: datetime,
        format: Literal["json", "csv", "pdf"] = "json",
    ) -> str | bytes:
        """
        Generate compliance report for the given date range.
        
        Returns CSV, JSON string, or PDF bytes depending on format.
        """
        # Fetch audit logs and metrics
        metrics = await self._compute_metrics(
            session, tenant_id, start_date, end_date
        )
        
        if format == "json":
            return json.dumps(metrics, indent=2, default=str)
        elif format == "csv":
            return self._generate_csv(metrics)
        elif format == "pdf":
            return self._generate_pdf(metrics)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    async def _compute_metrics(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        start_date: datetime,
        end_date: datetime,
    ) -> dict:
        """Compute all compliance metrics for a tenant and date range."""
        # Total requests logged
        stmt_total = select(func.count(AuditLog.id)).where(
            and_(
                AuditLog.tenant_id == tenant_id,
                AuditLog.created_at >= start_date,
                AuditLog.created_at <= end_date,
            )
        )
        total_requests = (await session.execute(stmt_total)).scalar() or 0
        
        # Count by decision (ALLOW, DENY, etc.)
        stmt_decision = select(
            AuditLog.decision, func.count(AuditLog.id)
        ).where(
            and_(
                AuditLog.tenant_id == tenant_id,
                AuditLog.created_at >= start_date,
                AuditLog.created_at <= end_date,
            )
        ).group_by(AuditLog.decision)
        
        decision_counts = {}
        for decision, count in (await session.execute(stmt_decision)).all():
            decision_counts[decision or "unknown"] = count
        
        # Count by event type
        stmt_events = select(
            AuditLog.event_type, func.count(AuditLog.id)
        ).where(
            and_(
                AuditLog.tenant_id == tenant_id,
                AuditLog.created_at >= start_date,
                AuditLog.created_at <= end_date,
            )
        ).group_by(AuditLog.event_type)
        
        event_counts = {}
        for event_type, count in (await session.execute(stmt_events)).all():
            event_counts[event_type or "unknown"] = count
        
        # Tool approval metrics
        stmt_approvals = select(
            ToolApprovalRequest.status, func.count(ToolApprovalRequest.id)
        ).where(
            and_(
                ToolApprovalRequest.tenant_id == tenant_id,
                ToolApprovalRequest.created_at >= start_date,
                ToolApprovalRequest.created_at <= end_date,
            )
        ).group_by(ToolApprovalRequest.status)
        
        approval_counts = {}
        for status, count in (await session.execute(stmt_approvals)).all():
            approval_counts[status or "unknown"] = count
        
        # Count security violations (DENY decisions related to redaction/residency)
        stmt_violations = select(func.count(AuditLog.id)).where(
            and_(
                AuditLog.tenant_id == tenant_id,
                AuditLog.decision == "DENY",
                AuditLog.created_at >= start_date,
                AuditLog.created_at <= end_date,
            )
        )
        security_violations = (await session.execute(stmt_violations)).scalar() or 0
        
        # Count redactions and other PII/secret related events
        stmt_redactions = select(func.count(AuditLog.id)).where(
            and_(
                AuditLog.tenant_id == tenant_id,
                AuditLog.event_type.in_(["pii_redacted", "secret_redacted"]),
                AuditLog.created_at >= start_date,
                AuditLog.created_at <= end_date,
            )
        )
        redactions = (await session.execute(stmt_redactions)).scalar() or 0
        
        # Audit chain integrity check
        chain_status = await self.verify_audit_chain(session, tenant_id)
        
        return {
            "report_generated_at": datetime.utcnow().isoformat(),
            "tenant_id": str(tenant_id),
            "period": {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
            },
            "eu_ai_act_article_12_record_keeping": {
                "total_requests_logged": total_requests,
                "audit_chain_integrity": chain_status["status"],
                "records_checked": chain_status["records_checked"],
                "event_type_breakdown": event_counts,
            },
            "eu_ai_act_article_14_human_oversight": {
                "approval_interventions": {
                    "pending": approval_counts.get("PENDING", 0),
                    "approved": approval_counts.get("APPROVED", 0),
                    "rejected": approval_counts.get("REJECTED", 0),
                    "expired": approval_counts.get("EXPIRED", 0),
                },
                "approval_decision_breakdown": approval_counts,
            },
            "gdpr_article_32_soc2_cc6_1_security": {
                "pii_secrets_redactions": redactions,
                "data_residency_blocks": decision_counts.get("DENY", 0),
                "aws_sts_credentials_issued": event_counts.get("sts_assumed", 0),
                "denied_access_events": security_violations,
                "decision_breakdown": decision_counts,
            },
            "compliance_controls_summary": {
                "gdpr": {
                    "article_32": "Data security & access control - tracked via redactions and blocks",
                    "records_count": redactions + security_violations,
                },
                "soc2": {
                    "cc6_1": "Logical access controls - tracked via policy enforcement",
                    "records_count": security_violations,
                },
                "eu_ai_act": {
                    "article_12": "Record-keeping - all requests logged with hash chain",
                    "article_14": "Human oversight - tool approvals tracked",
                    "records_count": total_requests,
                },
            },
        }
    
    async def verify_audit_chain(
        self,
        session: AsyncSession,
        tenant_id: UUID,
    ) -> dict[str, str | int | bool]:
        """Verify the integrity of the audit log hash chain.
        
        Returns: {
            "status": "VERIFIED" | "TAMPERED",
            "records_checked": int,
            "first_broken_record_id": str (if tampered),
            "details": str
        }
        """
        # Fetch all audit logs for tenant in chronological order
        stmt = select(
            AuditLog.id,
            AuditLog.created_at,
            AuditLog.tenant_id,
            AuditLog.event_type,
            AuditLog.payload,
            AuditLog.previous_hash,
            AuditLog.record_hash,
        ).where(AuditLog.tenant_id == tenant_id).order_by(AuditLog.created_at)
        
        logs = (await session.execute(stmt)).all()
        
        if not logs:
            return {
                "status": "VERIFIED",
                "records_checked": 0,
                "details": "No audit logs found",
            }
        
        previous_hash = None
        for i, log in enumerate(logs):
            record_id, created_at, tenant, event_type, payload, prev_hash, record_hash = log
            
            # Compute expected hash
            expected_hash = self._compute_record_hash(
                previous_hash=previous_hash,
                tenant_id=str(tenant),
                timestamp=created_at.isoformat(),
                event_type=event_type,
                payload=payload or {},
            )
            
            # Verify previous_hash field
            if previous_hash and prev_hash != previous_hash:
                return {
                    "status": "TAMPERED",
                    "records_checked": i + 1,
                    "first_broken_record_id": str(record_id),
                    "details": f"Broken chain at record {i}: previous_hash mismatch",
                }
            
            # Verify record_hash field
            if record_hash and record_hash != expected_hash:
                return {
                    "status": "TAMPERED",
                    "records_checked": i + 1,
                    "first_broken_record_id": str(record_id),
                    "details": f"Broken hash at record {i}: record_hash mismatch",
                }
            
            previous_hash = record_hash or expected_hash
        
        return {
            "status": "VERIFIED",
            "records_checked": len(logs),
            "details": f"All {len(logs)} records verified",
        }
    
    @staticmethod
    def _compute_record_hash(
        previous_hash: str | None,
        tenant_id: str,
        timestamp: str,
        event_type: str,
        payload: dict,
    ) -> str:
        """Compute SHA256 hash for an audit record."""
        # Canonical JSON representation
        payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        
        # Build input: previous_hash || tenant_id || timestamp || event_type || payload_json
        input_data = f"{previous_hash or '0'}{tenant_id}{timestamp}{event_type}{payload_json}"
        
        return hashlib.sha256(input_data.encode()).hexdigest()
    
    @staticmethod
    def _generate_csv(metrics: dict) -> str:
        """Generate CSV format compliance report."""
        output = StringIO()
        writer = csv.writer(output)
        
        # Header
        writer.writerow(["Compliance Report", metrics.get("report_generated_at", "")])
        writer.writerow(["Tenant ID", metrics.get("tenant_id", "")])
        writer.writerow([])
        
        # Period
        period = metrics.get("period", {})
        writer.writerow(["Period"])
        writer.writerow(["Start Date", period.get("start_date", "")])
        writer.writerow(["End Date", period.get("end_date", "")])
        writer.writerow([])
        
        # EU AI Act Article 12
        ai_act_12 = metrics.get("eu_ai_act_article_12_record_keeping", {})
        writer.writerow(["EU AI Act - Article 12 (Record-Keeping)"])
        writer.writerow(["Total Requests Logged", ai_act_12.get("total_requests_logged", "")])
        writer.writerow(["Audit Chain Integrity", ai_act_12.get("audit_chain_integrity", "")])
        writer.writerow([])
        
        # EU AI Act Article 14
        ai_act_14 = metrics.get("eu_ai_act_article_14_human_oversight", {})
        writer.writerow(["EU AI Act - Article 14 (Human Oversight)"])
        approvals = ai_act_14.get("approval_interventions", {})
        writer.writerow(["Approvals Pending", approvals.get("pending", "")])
        writer.writerow(["Approvals Approved", approvals.get("approved", "")])
        writer.writerow(["Approvals Rejected", approvals.get("rejected", "")])
        writer.writerow([])
        
        # GDPR & SOC2
        security = metrics.get("gdpr_article_32_soc2_cc6_1_security", {})
        writer.writerow(["GDPR Article 32 / SOC2 CC6.1 (Security)"])
        writer.writerow(["PII/Secrets Redactions", security.get("pii_secrets_redactions", "")])
        writer.writerow(["Data Residency Blocks", security.get("data_residency_blocks", "")])
        writer.writerow(["AWS STS Credentials Issued", security.get("aws_sts_credentials_issued", "")])
        writer.writerow(["Denied Access Events", security.get("denied_access_events", "")])
        
        return output.getvalue()
    
    @staticmethod
    def _generate_pdf(metrics: dict) -> bytes:
        """Generate PDF format compliance report using reportlab."""
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib import colors
        except ImportError:
            raise ImportError(
                "reportlab is required for PDF export. "
                "Install it with: pip install reportlab"
            )
        
        pdf_buffer = BytesIO()
        doc = SimpleDocTemplate(pdf_buffer, pagesize=letter)
        elements = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#000080"),
            spaceAfter=12,
        )
        elements.append(
            Paragraph("Compliance & Audit Report", title_style)
        )
        elements.append(Spacer(1, 0.3 * inch))
        
        # Metadata
        metadata = [
            ["Report Generated", metrics.get("report_generated_at", "")],
            ["Tenant ID", metrics.get("tenant_id", "")],
            ["Period", f"{metrics.get('period', {}).get('start_date', '')} to {metrics.get('period', {}).get('end_date', '')}"],
        ]
        elements.append(Table(metadata, colWidths=[2 * inch, 4 * inch]))
        elements.append(Spacer(1, 0.3 * inch))
        
        # Key metrics
        ai_act = metrics.get("eu_ai_act_article_12_record_keeping", {})
        security = metrics.get("gdpr_article_32_soc2_cc6_1_security", {})
        
        key_metrics = [
            ["Metric", "Value"],
            ["Total Requests", str(ai_act.get("total_requests_logged", 0))],
            ["Audit Chain Status", str(ai_act.get("audit_chain_integrity", "UNKNOWN"))],
            ["PII Redactions", str(security.get("pii_secrets_redactions", 0))],
            ["Access Denials", str(security.get("denied_access_events", 0))],
        ]
        
        table_style = TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 11),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
            ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ])
        
        metrics_table = Table(key_metrics, colWidths=[3 * inch, 3 * inch])
        metrics_table.setStyle(table_style)
        elements.append(metrics_table)
        elements.append(Spacer(1, 0.3 * inch))
        
        # Build PDF
        doc.build(elements)
        return pdf_buffer.getvalue()
