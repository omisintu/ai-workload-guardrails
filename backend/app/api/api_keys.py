"""
API key management endpoints for admin control plane.
"""

from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from pydantic import BaseModel, Field, ConfigDict

from app.models.db import ApiKey
from app.services.api_key_manager import APIKeyManager
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/v1/api-keys", tags=["api-keys"])


async def get_async_session() -> AsyncSession:
    """Dependency for getting async session - overridden in app startup."""
    raise RuntimeError("get_async_session not configured")


# ==================== Pydantic Models ====================


class APIKeyCreateRequest(BaseModel):
    """Request to create a new API key."""
    tenant_id: str = Field(..., min_length=1, max_length=255)
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)


class APIKeyResponse(BaseModel):
    """Response with API key details (key shown only on creation)."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    tenant_id: str
    name: str
    description: Optional[str]
    key_hash: str  # Never expose raw key
    created_at: datetime
    last_rotated_at: Optional[datetime]
    expires_at: Optional[datetime]
    is_active: bool


class APIKeyCreateResponse(APIKeyResponse):
    """Response on key creation (includes plaintext key, shown only once)."""
    plaintext_key: str = Field(..., description="Plaintext API key - shown only once!")


class APIKeyRotateRequest(BaseModel):
    """Request to rotate an API key."""
    key_id: int


class APIKeyRotateResponse(BaseModel):
    """Response on key rotation."""
    new_key: str = Field(..., description="New plaintext key - shown only once!")
    rotated_at: datetime


# ==================== Endpoints ====================


@router.post("", response_model=APIKeyCreateResponse, status_code=201)
async def create_api_key(
    req: APIKeyCreateRequest,
    session: AsyncSession = Depends(get_async_session),
):
    """
    Create a new API key for a tenant.
    
    Returns the plaintext key **only once** - store it securely on client side.
    """
    # Generate key and hash
    plaintext_key = APIKeyManager.generate_key()
    key_hash = APIKeyManager.hash_key(plaintext_key)
    
    # Create DB record
    new_key = ApiKey(
        tenant_id=req.tenant_id,
        name=req.name,
        description=req.description,
        key_hash=key_hash,
        is_active=True,
    )
    
    session.add(new_key)
    await session.flush()  # Get ID without committing
    
    logger.info(
        "API key created",
        extra={
            "tenant_id": req.tenant_id,
            "key_id": new_key.id,
            "key_name": req.name,
        }
    )
    
    # Note: Session auto-commits at response
    return APIKeyCreateResponse(
        id=new_key.id,
        tenant_id=new_key.tenant_id,
        name=new_key.name,
        description=new_key.description,
        key_hash=new_key.key_hash,
        created_at=new_key.created_at,
        last_rotated_at=new_key.last_rotated_at,
        expires_at=new_key.expires_at,
        is_active=new_key.is_active,
        plaintext_key=plaintext_key,  # Only in create response!
    )


@router.get("", response_model=List[APIKeyResponse])
async def list_api_keys(
    tenant_id: str,
    session: AsyncSession = Depends(get_async_session),
):
    """
    List all API keys for a tenant.
    
    Query params:
        tenant_id: Tenant ID to filter by
    """
    result = await session.execute(
        select(ApiKey)
        .where(ApiKey.tenant_id == tenant_id)
        .order_by(ApiKey.created_at.desc())
    )
    keys = result.scalars().all()
    
    return [
        APIKeyResponse(
            id=k.id,
            tenant_id=k.tenant_id,
            name=k.name,
            description=k.description,
            key_hash=k.key_hash,
            created_at=k.created_at,
            last_rotated_at=k.last_rotated_at,
            expires_at=k.expires_at,
            is_active=k.is_active,
        )
        for k in keys
    ]


@router.get("/{key_id}", response_model=APIKeyResponse)
async def get_api_key(
    key_id: int,
    session: AsyncSession = Depends(get_async_session),
):
    """Get a specific API key by ID."""
    result = await session.execute(select(ApiKey).where(ApiKey.id == key_id))
    key = result.scalar_one_or_none()
    
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")
    
    return APIKeyResponse(
        id=key.id,
        tenant_id=key.tenant_id,
        name=key.name,
        description=key.description,
        key_hash=key.key_hash,
        created_at=key.created_at,
        last_rotated_at=key.last_rotated_at,
        expires_at=key.expires_at,
        is_active=key.is_active,
    )


@router.post("/{key_id}/rotate", response_model=APIKeyRotateResponse)
async def rotate_api_key(
    key_id: int,
    session: AsyncSession = Depends(get_async_session),
):
    """
    Rotate an API key (generate new, invalidate old).
    
    Returns the new plaintext key **only once**.
    """
    result = await session.execute(select(ApiKey).where(ApiKey.id == key_id))
    key = result.scalar_one_or_none()
    
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")
    
    if not key.is_active:
        raise HTTPException(status_code=400, detail="Cannot rotate an inactive key")
    
    # Generate new key
    new_plaintext, new_hash = APIKeyManager.rotate_key(
        f"sk_***{key.key_hash[-8:]}",  # Obfuscated old key reference
        key.tenant_id
    )
    
    # Update in DB
    await session.execute(
        update(APIKey)
        .where(ApiKey.id == key_id)
        .values(key_hash=new_hash, last_rotated_at=datetime.utcnow())
    )
    
    logger.info(
        "API key rotated",
        extra={
            "tenant_id": key.tenant_id,
            "key_id": key_id,
        }
    )
    
    return APIKeyRotateResponse(
        new_key=new_plaintext,
        rotated_at=datetime.utcnow(),
    )


@router.patch("/{key_id}", response_model=APIKeyResponse)
async def update_api_key(
    key_id: int,
    name: Optional[str] = None,
    description: Optional[str] = None,
    is_active: Optional[bool] = None,
    session: AsyncSession = Depends(get_async_session),
):
    """
    Update API key metadata (name, description, active status).
    """
    result = await session.execute(select(ApiKey).where(ApiKey.id == key_id))
    key = result.scalar_one_or_none()
    
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")
    
    updates = {}
    if name is not None:
        updates["name"] = name
    if description is not None:
        updates["description"] = description
    if is_active is not None:
        updates["is_active"] = is_active
    
    if updates:
        await session.execute(
            update(APIKey).where(ApiKey.id == key_id).values(**updates)
        )
        logger.info(
            "API key updated",
            extra={
                "tenant_id": key.tenant_id,
                "key_id": key_id,
                "updates": list(updates.keys()),
            }
        )
    
    # Refresh key
    result = await session.execute(select(ApiKey).where(ApiKey.id == key_id))
    key = result.scalar_one_or_none()
    
    return APIKeyResponse(
        id=key.id,
        tenant_id=key.tenant_id,
        name=key.name,
        description=key.description,
        key_hash=key.key_hash,
        created_at=key.created_at,
        last_rotated_at=key.last_rotated_at,
        expires_at=key.expires_at,
        is_active=key.is_active,
    )


@router.delete("/{key_id}", status_code=204)
async def delete_api_key(
    key_id: int,
    session: AsyncSession = Depends(get_async_session),
):
    """
    Delete an API key (hard delete).
    """
    result = await session.execute(select(ApiKey).where(ApiKey.id == key_id))
    key = result.scalar_one_or_none()
    
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")
    
    await session.execute(delete(APIKey).where(ApiKey.id == key_id))
    
    logger.info(
        "API key deleted",
        extra={
            "tenant_id": key.tenant_id,
            "key_id": key_id,
        }
    )
