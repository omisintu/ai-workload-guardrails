"""API endpoints for compliance reporting and audit verification."""

import hashlib
import io
import json
from datetime import datetime
from typing import Literal, Callable
from uuid import UUID

from fastapi import APIRouter, Depends, Query, HTTPException, status, Header
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db import AuditLog, ApiKey, Tenant
from app.services.compliance_report import ComplianceReportGenerator

router = APIRouter(prefix="/v1/compliance", tags=["compliance"])

# Placeholder for DI - will be populated from main.py
_get_db_func: Callable = None


def set_get_db_dependency(get_db_func: Callable):
    """Set the database dependency injection function."""
    global _get_db_func
    _get_db_func = get_db_func


async def get_db() -> AsyncSession:
    """Get database session dependency - delegates to injected function."""
    if _get_db_func is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database not initialized",
        )
    # _get_db_func is an async generator, so we need to get it
    async for session in _get_db_func():
        return session


async def require_admin_key(
    authorization: str = Header(...), db: AsyncSession = Depends(get_db)
) -> Tenant:
    """Validate admin API key and return tenant."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")

    key = authorization.replace("Bearer ", "")
    key_hash = hashlib.sha256(key.encode()).hexdigest()

    # Query API key
    result = await db.execute(
        select(ApiKey).where(ApiKey.key_hash == key_hash).limit(1)
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(status_code=401, detail="Invalid API key")

    # Load tenant
    result = await db.execute(select(Tenant).where(Tenant.id == UUID(api_key.tenant_id)))
    tenant = result.scalar_one_or_none()

    if not tenant:
        raise HTTPException(status_code=401, detail="Tenant not found")

    return tenant


@router.get("/export")
async def export_compliance_report(
    start_date: str = Query(
        ...,
        description="Start date for report (YYYY-MM-DD format)",
    ),
    end_date: str = Query(
        ...,
        description="End date for report (YYYY-MM-DD format)",
    ),
    format: Literal["json", "csv", "pdf"] = Query(
        default="json",
        description="Report format",
    ),
    tenant: Tenant = Depends(require_admin_key),
    db: AsyncSession = Depends(get_db),
):
    """
    Export compliance report (EU AI Act / SOC2 / GDPR).
    
    Returns CSV, JSON, or PDF compliance evidence package.
    
    Query Parameters:
    - start_date: YYYY-MM-DD format
    - end_date: YYYY-MM-DD format
    - format: json | csv | pdf (default: json)
    """
    try:
        # Parse dates
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        generator = ComplianceReportGenerator()
        report_data = await generator.generate_report(
            session=db,
            tenant_id=tenant.id,
            start_date=start_dt,
            end_date=end_dt,
            format=format,
        )

        # Return as streaming response with appropriate headers
        if format == "json":
            media_type = "application/json"
            filename = f"compliance-report-{start_date}-to-{end_date}.json"
        elif format == "csv":
            media_type = "text/csv"
            filename = f"compliance-report-{start_date}-to-{end_date}.csv"
        else:  # pdf
            media_type = "application/pdf"
            filename = f"compliance-report-{start_date}-to-{end_date}.pdf"

        # Convert to BytesIO for streaming
        if isinstance(report_data, (dict, list)):
            report_data = json.dumps(report_data).encode()
        elif isinstance(report_data, str):
            report_data = report_data.encode()

        return StreamingResponse(
            iter([report_data]),
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate compliance report: {str(e)}",
        )


@router.get("/verify-integrity")
async def verify_audit_integrity(
    tenant: Tenant = Depends(require_admin_key),
    db: AsyncSession = Depends(get_db),
):
    """
    Verify the integrity of audit log hash chain.
    
    Returns:
    {
        "status": "VERIFIED" | "TAMPERED",
        "records_checked": int,
        "tampered": bool
    }
    """
    try:
        generator = ComplianceReportGenerator()
        result = await generator.verify_audit_chain(db, tenant.id)

        return {
            "status": result.get("status", "UNKNOWN"),
            "records_checked": result.get("records_checked", 0),
            "tampered": result.get("tampered", False),
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to verify audit integrity: {str(e)}",
        )

