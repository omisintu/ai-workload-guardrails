"""Seed script to populate demo data into the database."""

import asyncio
import json
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path

# Add parent directory to path so imports work
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from app.models.db import Tenant, ApiKey, Policy, AuditLog, ToolApprovalRequest
from app.services.redaction import TextRedactor
from app.services.compliance_report import ComplianceReportGenerator


async def seed_demo_data(database_url: str = "postgresql+asyncpg://guardrail:guardrail@localhost:5432/guardrail"):
    """Populate demo data into the database."""
    
    engine = create_async_engine(database_url, echo=False)
    AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with AsyncSessionLocal() as session:
        try:
            # Create demo tenant
            tenant_id = uuid.uuid4()
            tenant = Tenant(id=tenant_id, name="Demo Tenant (Acme Inc.)")
            session.add(tenant)
            await session.flush()
            print(f"✓ Created tenant: {tenant.name} (ID: {tenant_id})")
            
            # Create API key
            api_key_hash = "2c26b46911185131006ba5e4b992ce33ede42e91275105440ad731922abe88c" # hash("test-key")
            api_key = ApiKey(
                tenant_id=str(tenant_id),
                name="Demo API Key",
                description="Development key for local testing",
                key_hash=api_key_hash,
                is_active=True,
            )
            session.add(api_key)
            await session.flush()
            print(f"✓ Created API key: {api_key.name}")
            
            # Create tenant-level policy
            policy_config = {
                "tenant_id": str(tenant_id),
                "enforcement_mode": "shadow",  # Start in shadow mode for demo
                "daily_budget_usd": 1000.0,
                "monthly_budget_usd": 20000.0,
                "max_session_cost_usd": 500.0,
                "max_iterations": 5,
                "allowed_models": ["gpt-4", "gpt-4-turbo", "claude-3-opus"],
                "allowed_aws_role_arns": ["arn:aws:iam::123456789012:role/AIWorkloadAgent"],
                "pii_redaction_enabled": True,
                "secret_scanning_enabled": True,
                "allowed_regions": ["us-east-1", "eu-west-1"],
                "allowed_providers": ["openai", "bedrock"],
                "blocked_tools": ["delete_database", "drop_table", "truncate_table"],
                "approval_required_rules": [
                    {
                        "tool_name": "issue_refund",
                        "argument": "amount",
                        "operator": ">",
                        "threshold": 500,
                    },
                    {
                        "tool_name": "transfer_funds",
                        "argument": "amount",
                        "operator": ">",
                        "threshold": 1000,
                    },
                ],
            }
            
            policy = Policy(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                agent_id=None,  # Tenant-wide policy
                config=policy_config,
                active=True,
            )
            session.add(policy)
            await session.flush()
            print(f"✓ Created policy with shadow mode enforcement")
            
            # Create sample audit logs with mock requests
            audit_logs = []
            base_time = datetime.utcnow()
            
            # Sample 1: Allowed request
            log1 = AuditLog(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                agent_id="agent-001",
                session_id="session-001",
                event_type="request_allowed",
                decision="ALLOW",
                payload={
                    "model": "gpt-4",
                    "prompt_tokens": 150,
                    "completion_tokens": 200,
                    "cost_usd": 0.0045,
                    "timestamp": base_time.isoformat(),
                },
                created_at=base_time,
            )
            audit_logs.append(log1)
            
            # Sample 2: Policy violation (redaction occurred)
            log2 = AuditLog(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                agent_id="agent-002",
                session_id="session-002",
                event_type="secret_redacted",
                decision="ALLOW",
                payload={
                    "original_prompt": "Use my API key AKIA1234567890ABCDEF to access S3",
                    "redacted_prompt": "Use my API key <AWS_KEY_1> to access S3",
                    "redactions": ["AWS_KEY_1"],
                    "timestamp": (base_time - timedelta(hours=2)).isoformat(),
                },
                created_at=base_time - timedelta(hours=2),
            )
            audit_logs.append(log2)
            
            # Sample 3: Denied request (tool blocked)
            log3 = AuditLog(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                agent_id="agent-003",
                session_id="session-003",
                event_type="tool_blocked",
                decision="DENY",
                payload={
                    "tool_name": "delete_database",
                    "tool_arguments": {"database": "production", "confirm": True},
                    "reason": "tool_blocked: delete_database",
                    "timestamp": (base_time - timedelta(hours=4)).isoformat(),
                },
                created_at=base_time - timedelta(hours=4),
            )
            audit_logs.append(log3)
            
            # Sample 4: PII redaction
            log4 = AuditLog(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                agent_id="agent-001",
                session_id="session-004",
                event_type="pii_redacted",
                decision="ALLOW",
                payload={
                    "original_prompt": "Contact john.doe@acme.com or call +1-555-0123 for details",
                    "redacted_prompt": "Contact <EMAIL_1> or call <PHONE_1> for details",
                    "redactions": ["EMAIL_1", "PHONE_1"],
                    "timestamp": (base_time - timedelta(days=1)).isoformat(),
                },
                created_at=base_time - timedelta(days=1),
            )
            audit_logs.append(log4)
            
            # Sample 5: Data residency violation
            log5 = AuditLog(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                agent_id="agent-004",
                session_id="session-005",
                event_type="residency_blocked",
                decision="DENY",
                payload={
                    "provider": "openai",
                    "target_region": "us-west-1",
                    "policy_allowed_regions": ["us-east-1", "eu-west-1"],
                    "reason": "DATA_RESIDENCY_VIOLATION",
                    "timestamp": (base_time - timedelta(days=1, hours=6)).isoformat(),
                },
                created_at=base_time - timedelta(days=1, hours=6),
            )
            audit_logs.append(log5)
            
            # Compute hash chain for audit logs
            generator = ComplianceReportGenerator()
            previous_hash = None
            for log in sorted(audit_logs, key=lambda x: x.created_at):
                record_hash = generator._compute_record_hash(
                    previous_hash=previous_hash,
                    tenant_id=str(log.tenant_id),
                    timestamp=log.created_at.isoformat(),
                    event_type=log.event_type,
                    payload=log.payload or {},
                )
                log.previous_hash = previous_hash
                log.record_hash = record_hash
                previous_hash = record_hash
                session.add(log)
            
            await session.flush()
            print(f"✓ Created {len(audit_logs)} sample audit logs with hash chain")
            
            # Create sample approval requests
            approval_requests = []
            
            # Sample 1: Pending approval for high-value refund
            approval1 = ToolApprovalRequest(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                agent_id="agent-005",
                request_id="req-001",
                tool_call_id="tool-001",
                tool_name="issue_refund",
                tool_arguments={"amount": 1200, "reason": "customer complaint", "customer_id": "cust-123"},
                status="PENDING",
                expires_at=datetime.utcnow() + timedelta(hours=1),
                created_at=base_time - timedelta(minutes=30),
            )
            approval_requests.append(approval1)
            
            # Sample 2: Approved approval
            approval2 = ToolApprovalRequest(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                agent_id="agent-005",
                request_id="req-002",
                tool_call_id="tool-002",
                tool_name="transfer_funds",
                tool_arguments={"amount": 2500, "recipient": "account-xyz"},
                status="APPROVED",
                reviewed_by="john.reviewer@acme.com",
                reviewed_at=base_time - timedelta(hours=2),
                expires_at=base_time + timedelta(hours=22),
                created_at=base_time - timedelta(hours=2, minutes=30),
            )
            approval_requests.append(approval2)
            
            # Sample 3: Rejected approval
            approval3 = ToolApprovalRequest(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                agent_id="agent-006",
                request_id="req-003",
                tool_call_id="tool-003",
                tool_name="issue_refund",
                tool_arguments={"amount": 850, "reason": "duplicate charge"},
                status="REJECTED",
                reviewed_by="security@acme.com",
                reviewed_at=base_time - timedelta(hours=3),
                expires_at=base_time + timedelta(hours=21),
                created_at=base_time - timedelta(hours=3, minutes=30),
            )
            approval_requests.append(approval3)
            
            # Sample 4: Expired approval
            approval4 = ToolApprovalRequest(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                agent_id="agent-005",
                request_id="req-004",
                tool_call_id="tool-004",
                tool_name="issue_refund",
                tool_arguments={"amount": 600, "reason": "service issue"},
                status="EXPIRED",
                expires_at=base_time - timedelta(hours=1),
                created_at=base_time - timedelta(hours=25),
            )
            approval_requests.append(approval4)
            
            for approval in approval_requests:
                session.add(approval)
            
            await session.flush()
            print(f"✓ Created {len(approval_requests)} sample approval requests")
            
            # Commit all changes
            await session.commit()
            print("\n✅ Demo data seeded successfully!")
            print(f"\nDemo Credentials:")
            print(f"  Tenant ID: {tenant_id}")
            print(f"  API Key: test-key")
            
        except Exception as e:
            await session.rollback()
            print(f"❌ Error seeding data: {e}")
            raise
        finally:
            await engine.dispose()


if __name__ == "__main__":
    import sys
    db_url = sys.argv[1] if len(sys.argv) > 1 else "postgresql+asyncpg://guardrail:guardrail@localhost:5432/guardrail"
    asyncio.run(seed_demo_data(db_url))
