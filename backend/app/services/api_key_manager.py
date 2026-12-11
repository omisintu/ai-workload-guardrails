"""
API key management and rotation service.
Handles secure generation, storage, and rotation of gateway API keys.
"""

import secrets
import hashlib
from typing import Optional, Tuple
from datetime import datetime, timedelta
from app.core.logging import get_logger

logger = get_logger(__name__)


class APIKeyManager:
    """Manages API key generation, hashing, and rotation."""

    # Hash algorithm: use SHA-256
    HASH_ALGORITHM = "sha256"
    
    # Key generation constants
    KEY_PREFIX = "sk_"
    KEY_LENGTH = 48  # 48 random bytes = 64 chars in hex after prefix
    
    # Rotation policy
    MAX_KEY_AGE_DAYS = 90
    ROTATION_WINDOW_DAYS = 30

    @staticmethod
    def generate_key() -> str:
        """
        Generate a new API key.
        
        Returns:
            Generated API key (e.g., "sk_abc123...")
        """
        random_bytes = secrets.token_bytes(APIKeyManager.KEY_LENGTH)
        hex_part = random_bytes.hex()
        key = f"{APIKeyManager.KEY_PREFIX}{hex_part}"
        
        logger.info("API key generated", extra={"key_prefix": APIKeyManager.KEY_PREFIX})
        return key

    @staticmethod
    def hash_key(key: str) -> str:
        """
        Hash an API key using SHA-256.
        
        Args:
            key: API key to hash
            
        Returns:
            Hexadecimal hash of the key
        """
        hasher = hashlib.new(APIKeyManager.HASH_ALGORITHM)
        hasher.update(key.encode("utf-8"))
        return hasher.hexdigest()

    @staticmethod
    def verify_key(key: str, stored_hash: str) -> bool:
        """
        Verify an API key against a stored hash.
        
        Args:
            key: API key to verify
            stored_hash: Stored hash to compare against
            
        Returns:
            True if key matches the hash, False otherwise
        """
        computed_hash = APIKeyManager.hash_key(key)
        # Use constant-time comparison to prevent timing attacks
        return secrets.compare_digest(computed_hash, stored_hash)

    @staticmethod
    def should_rotate_key(key_created_at: datetime) -> bool:
        """
        Determine if a key should be rotated based on age.
        
        Args:
            key_created_at: Timestamp when key was created
            
        Returns:
            True if key age > MAX_KEY_AGE_DAYS, False otherwise
        """
        age = datetime.utcnow() - key_created_at
        return age.days > APIKeyManager.MAX_KEY_AGE_DAYS

    @staticmethod
    def get_rotation_deadline(key_created_at: datetime) -> datetime:
        """
        Get the deadline when a key must be rotated.
        
        Args:
            key_created_at: Timestamp when key was created
            
        Returns:
            Deadline datetime for rotation
        """
        return key_created_at + timedelta(days=APIKeyManager.MAX_KEY_AGE_DAYS)

    @staticmethod
    def get_rotation_warning_date(key_created_at: datetime) -> datetime:
        """
        Get the date when rotation warnings should start.
        
        Args:
            key_created_at: Timestamp when key was created
            
        Returns:
            Warning date (ROTATION_WINDOW_DAYS before rotation deadline)
        """
        deadline = APIKeyManager.get_rotation_deadline(key_created_at)
        return deadline - timedelta(days=APIKeyManager.ROTATION_WINDOW_DAYS)

    @staticmethod
    def should_warn_rotation(key_created_at: datetime) -> bool:
        """
        Determine if rotation warning should be issued.
        
        Args:
            key_created_at: Timestamp when key was created
            
        Returns:
            True if key is in rotation warning window, False otherwise
        """
        now = datetime.utcnow()
        warning_date = APIKeyManager.get_rotation_warning_date(key_created_at)
        deadline = APIKeyManager.get_rotation_deadline(key_created_at)
        
        return warning_date <= now < deadline

    @staticmethod
    def rotate_key(old_key: str, tenant_id: str) -> Tuple[str, str]:
        """
        Rotate an API key: generate new, hash both old and new.
        
        Args:
            old_key: The old API key being rotated
            tenant_id: Tenant ID for logging
            
        Returns:
            Tuple of (new_key, new_key_hash)
        """
        new_key = APIKeyManager.generate_key()
        new_hash = APIKeyManager.hash_key(new_key)
        
        logger.info(
            "API key rotated",
            extra={
                "tenant_id": tenant_id,
                "old_key_prefix": old_key[:10] if old_key else "unknown",
                "new_key_prefix": new_key[:10],
            }
        )
        
        return new_key, new_hash
