"""
Audit log encryption service for field-level encryption of sensitive audit log data.
Uses Fernet symmetric encryption with master key rotation support.
"""

import os
import base64
from typing import Any, Optional, Dict
from datetime import datetime, timedelta
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend

from app.core.logging import get_logger

logger = get_logger(__name__)


class AuditLogEncryption:
    """
    Encrypts and decrypts sensitive fields in audit logs.
    Uses Fernet (AES-128) for symmetric encryption with authentication.
    """

    def __init__(self, master_key: Optional[str] = None):
        """
        Initialize encryption service.
        
        Args:
            master_key: Base64-encoded master key (if None, reads from GUARDRAIL_AUDIT_ENCRYPTION_KEY env var)
        """
        if master_key is None:
            master_key = os.environ.get("GUARDRAIL_AUDIT_ENCRYPTION_KEY")
        
        if not master_key:
            raise ValueError(
                "No encryption key provided. Set GUARDRAIL_AUDIT_ENCRYPTION_KEY "
                "environment variable or pass master_key parameter."
            )
        
        try:
            self.cipher = Fernet(master_key.encode() if isinstance(master_key, str) else master_key)
            logger.info("Audit log encryption initialized")
        except Exception as e:
            logger.error("Failed to initialize encryption", extra={"error": str(e)})
            raise

    @staticmethod
    def generate_master_key() -> str:
        """
        Generate a new master encryption key.
        
        Returns:
            Base64-encoded Fernet key suitable for GUARDRAIL_AUDIT_ENCRYPTION_KEY
        """
        key = Fernet.generate_key()
        return key.decode("utf-8")

    @staticmethod
    def derive_key_from_password(password: str, salt: Optional[bytes] = None) -> tuple[str, str]:
        """
        Derive an encryption key from a password using PBKDF2.
        Useful for key rotation and password-based key derivation.
        
        Args:
            password: Password to derive key from
            salt: Optional salt (generated if not provided)
            
        Returns:
            (master_key, salt) both base64-encoded
        """
        if salt is None:
            salt = os.urandom(16)
        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
            backend=default_backend(),
        )
        
        key_bytes = kdf.derive(password.encode())
        key_b64 = base64.urlsafe_b64encode(key_bytes)
        
        # Pad to 32 bytes if needed for Fernet
        if len(key_b64) < 44:
            key_b64 = key_b64 + b"=" * (44 - len(key_b64))
        
        salt_b64 = base64.urlsafe_b64encode(salt).decode()
        return key_b64.decode(), salt_b64

    def encrypt_field(self, plaintext: str) -> str:
        """
        Encrypt a sensitive field value.
        
        Args:
            plaintext: Value to encrypt
            
        Returns:
            Base64-encoded encrypted value
        """
        if not plaintext:
            return plaintext
        
        try:
            ciphertext = self.cipher.encrypt(plaintext.encode())
            return base64.b64encode(ciphertext).decode()
        except Exception as e:
            logger.error("Encryption failed", extra={"error": str(e)})
            raise

    def decrypt_field(self, ciphertext_b64: str) -> str:
        """
        Decrypt a sensitive field value.
        
        Args:
            ciphertext_b64: Base64-encoded encrypted value
            
        Returns:
            Decrypted plaintext value
        """
        if not ciphertext_b64:
            return ciphertext_b64
        
        try:
            ciphertext = base64.b64decode(ciphertext_b64)
            plaintext = self.cipher.decrypt(ciphertext)
            return plaintext.decode()
        except (InvalidToken, ValueError) as e:
            logger.error("Decryption failed", extra={"error": str(e)})
            raise ValueError(f"Failed to decrypt field: {str(e)}")

    def encrypt_dict(self, data: Dict[str, Any], sensitive_fields: list[str]) -> Dict[str, Any]:
        """
        Encrypt specific fields in a dictionary.
        
        Args:
            data: Dictionary with data to encrypt
            sensitive_fields: List of field names to encrypt
            
        Returns:
            Dictionary with encrypted sensitive fields
        """
        encrypted_data = data.copy()
        
        for field in sensitive_fields:
            if field in encrypted_data and encrypted_data[field]:
                try:
                    encrypted_data[field] = self.encrypt_field(str(encrypted_data[field]))
                except Exception as e:
                    logger.error(
                        "Failed to encrypt field",
                        extra={"field": field, "error": str(e)}
                    )
                    raise
        
        return encrypted_data

    def decrypt_dict(self, data: Dict[str, Any], sensitive_fields: list[str]) -> Dict[str, Any]:
        """
        Decrypt specific fields in a dictionary.
        
        Args:
            data: Dictionary with encrypted data
            sensitive_fields: List of field names to decrypt
            
        Returns:
            Dictionary with decrypted sensitive fields
        """
        decrypted_data = data.copy()
        
        for field in sensitive_fields:
            if field in decrypted_data and decrypted_data[field]:
                try:
                    decrypted_data[field] = self.decrypt_field(str(decrypted_data[field]))
                except Exception as e:
                    logger.error(
                        "Failed to decrypt field",
                        extra={"field": field, "error": str(e)}
                    )
                    raise
        
        return decrypted_data


class AuditLogPayloadEncryption:
    """
    Encrypts sensitive fields within audit log payloads.
    Configured with policies about which fields to encrypt.
    """

    # Fields in audit log payload that should be encrypted
    SENSITIVE_PAYLOAD_FIELDS = [
        "api_key",
        "api_key_hash",
        "api_key_prefix",
        "aws_credentials",
        "aws_access_key_id",
        "aws_secret_access_key",
        "token",
        "session_token",
        "auth_header",
        "authorization",
        "password",
        "api_secret",
    ]

    def __init__(self, encryption: AuditLogEncryption):
        """
        Initialize payload encryption with an encryption service.
        
        Args:
            encryption: AuditLogEncryption instance
        """
        self.encryption = encryption
        logger.info(
            "Audit log payload encryption configured",
            extra={"sensitive_fields_count": len(self.SENSITIVE_PAYLOAD_FIELDS)}
        )

    def should_encrypt_field(self, field_name: str) -> bool:
        """
        Determine if a field should be encrypted.
        
        Args:
            field_name: Field name to check
            
        Returns:
            True if field is sensitive and should be encrypted
        """
        field_lower = field_name.lower()
        return any(
            sensitive in field_lower
            for sensitive in self.SENSITIVE_PAYLOAD_FIELDS
        )

    def encrypt_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Encrypt sensitive fields in an audit log payload.
        
        Args:
            payload: Audit log payload dictionary
            
        Returns:
            Payload with encrypted sensitive fields
        """
        encrypted = {}
        
        for key, value in payload.items():
            if self.should_encrypt_field(key) and value:
                try:
                    encrypted[key] = self.encryption.encrypt_field(str(value))
                    encrypted[f"{key}_encrypted"] = True
                except Exception as e:
                    logger.error(
                        "Failed to encrypt payload field",
                        extra={"field": key, "error": str(e)}
                    )
                    # Don't block on encryption failure - log it and continue
                    encrypted[key] = value
            else:
                encrypted[key] = value
        
        return encrypted

    def decrypt_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Decrypt sensitive fields in an audit log payload.
        
        Args:
            payload: Audit log payload with encrypted fields
            
        Returns:
            Payload with decrypted sensitive fields
        """
        decrypted = {}
        
        for key, value in payload.items():
            # Skip the _encrypted marker fields
            if key.endswith("_encrypted"):
                continue
            
            if key in payload and payload.get(f"{key}_encrypted"):
                try:
                    decrypted[key] = self.encryption.decrypt_field(value)
                except Exception as e:
                    logger.error(
                        "Failed to decrypt payload field",
                        extra={"field": key, "error": str(e)}
                    )
                    # Return encrypted value if decryption fails
                    decrypted[key] = value
            else:
                decrypted[key] = value
        
        return decrypted
