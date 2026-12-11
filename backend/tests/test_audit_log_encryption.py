"""
Tests for audit log encryption service.
"""

import pytest
import base64
from app.services.audit_log_encryption import (
    AuditLogEncryption,
    AuditLogPayloadEncryption,
)


@pytest.fixture
def encryption_key():
    """Generate a test encryption key."""
    return AuditLogEncryption.generate_master_key()


@pytest.fixture
def encryption_service(encryption_key):
    """Create an encryption service instance."""
    return AuditLogEncryption(encryption_key)


@pytest.fixture
def payload_encryption(encryption_service):
    """Create a payload encryption instance."""
    return AuditLogPayloadEncryption(encryption_service)


class TestAuditLogEncryption:
    """Tests for basic encryption/decryption."""

    def test_generate_master_key(self):
        """Test generating a valid master key."""
        key = AuditLogEncryption.generate_master_key()
        
        assert key is not None
        assert len(key) > 0
        # Should be base64-encoded
        try:
            base64.urlsafe_b64decode(key + "==")
            assert True
        except Exception:
            assert False, "Generated key is not valid base64"

    def test_derive_key_from_password(self):
        """Test deriving key from password."""
        password = "my-secure-password"
        key, salt = AuditLogEncryption.derive_key_from_password(password)
        
        assert key is not None
        assert salt is not None
        assert len(key) > 0
        assert len(salt) > 0

    def test_derive_key_from_password_deterministic(self):
        """Test that same password with same salt produces same key."""
        password = "test-password"
        
        key1, salt1 = AuditLogEncryption.derive_key_from_password(password)
        salt1_bytes = base64.urlsafe_b64decode(salt1 + "==")
        key2, salt2 = AuditLogEncryption.derive_key_from_password(password, salt1_bytes)
        
        assert key1 == key2

    def test_encrypt_field(self, encryption_service):
        """Test encrypting a field."""
        plaintext = "sensitive-data-123"
        ciphertext = encryption_service.encrypt_field(plaintext)
        
        assert ciphertext is not None
        assert ciphertext != plaintext
        # Should be base64-encoded
        try:
            base64.b64decode(ciphertext)
            assert True
        except Exception:
            assert False, "Ciphertext is not valid base64"

    def test_decrypt_field(self, encryption_service):
        """Test decrypting a field."""
        plaintext = "sensitive-data-456"
        ciphertext = encryption_service.encrypt_field(plaintext)
        decrypted = encryption_service.decrypt_field(ciphertext)
        
        assert decrypted == plaintext

    def test_encrypt_decrypt_roundtrip(self, encryption_service):
        """Test encrypt-decrypt roundtrip with various data."""
        test_values = [
            "simple text",
            "text with special chars: !@#$%^&*()",
            "unicode: 你好世界 🔐",
            "very long text " * 100,
            "",  # Empty string
        ]
        
        for value in test_values:
            ciphertext = encryption_service.encrypt_field(value)
            decrypted = encryption_service.decrypt_field(ciphertext)
            assert decrypted == value

    def test_decrypt_invalid_ciphertext(self, encryption_service):
        """Test that invalid ciphertext raises error."""
        invalid_ciphertext = base64.b64encode(b"invalid_cipher_data").decode()
        
        with pytest.raises(ValueError):
            encryption_service.decrypt_field(invalid_ciphertext)

    def test_encrypt_dict(self, encryption_service):
        """Test encrypting specific fields in dictionary."""
        data = {
            "username": "alice",
            "password": "super-secret",
            "email": "alice@example.com",
            "api_key": "sk_test123",
        }
        
        sensitive_fields = ["password", "api_key"]
        encrypted = encryption_service.encrypt_dict(data, sensitive_fields)
        
        assert encrypted["username"] == "alice"  # Not encrypted
        assert encrypted["email"] == "alice@example.com"  # Not encrypted
        assert encrypted["password"] != "super-secret"  # Encrypted
        assert encrypted["api_key"] != "sk_test123"  # Encrypted

    def test_decrypt_dict(self, encryption_service):
        """Test decrypting specific fields in dictionary."""
        original_data = {
            "username": "alice",
            "password": "super-secret",
            "email": "alice@example.com",
            "api_key": "sk_test123",
        }
        
        sensitive_fields = ["password", "api_key"]
        encrypted = encryption_service.encrypt_dict(original_data, sensitive_fields)
        decrypted = encryption_service.decrypt_dict(encrypted, sensitive_fields)
        
        assert decrypted == original_data

    def test_encrypt_dict_with_none_values(self, encryption_service):
        """Test encrypting dict with None/empty values."""
        data = {
            "field1": "value1",
            "field2": None,
            "field3": "",
        }
        
        encrypted = encryption_service.encrypt_dict(data, ["field2", "field3"])
        
        # None and empty should be passed through
        assert encrypted["field2"] is None
        assert encrypted["field3"] == ""


class TestAuditLogPayloadEncryption:
    """Tests for audit log payload encryption with field detection."""

    def test_should_encrypt_field_sensitive(self, payload_encryption):
        """Test that sensitive field names are detected."""
        sensitive_names = [
            "api_key",
            "api_key_hash",
            "aws_access_key_id",
            "password",
            "token",
            "authorization",
        ]
        
        for name in sensitive_names:
            assert payload_encryption.should_encrypt_field(name) is True

    def test_should_encrypt_field_not_sensitive(self, payload_encryption):
        """Test that non-sensitive field names are not flagged."""
        non_sensitive = [
            "username",
            "email",
            "request_id",
            "tenant_id",
        ]
        
        for name in non_sensitive:
            assert payload_encryption.should_encrypt_field(name) is False

    def test_encrypt_payload_typical_audit_log(self, payload_encryption):
        """Test encrypting a typical audit log payload."""
        payload = {
            "tenant_id": "tenant-123",
            "agent_id": "agent-456",
            "event_type": "chat_completion",
            "api_key": "sk_live_123abc",
            "aws_credentials": "ASIXXXXXXXXX",
            "request_id": "req_123",
            "status": "allowed",
        }
        
        encrypted = payload_encryption.encrypt_payload(payload)
        
        # Check non-sensitive fields are unchanged
        assert encrypted["tenant_id"] == "tenant-123"
        assert encrypted["request_id"] == "req_123"
        
        # Check sensitive fields are encrypted
        assert encrypted["api_key"] != "sk_live_123abc"
        assert encrypted["aws_credentials"] != "ASIXXXXXXXXX"
        
        # Check encryption markers
        assert encrypted.get("api_key_encrypted") is True
        assert encrypted.get("aws_credentials_encrypted") is True

    def test_decrypt_payload(self, payload_encryption):
        """Test decrypting an audit log payload."""
        original = {
            "tenant_id": "tenant-123",
            "api_key": "sk_test_xyz",
            "request_id": "req_123",
            "password": "secret123",
        }
        
        encrypted = payload_encryption.encrypt_payload(original)
        decrypted = payload_encryption.decrypt_payload(encrypted)
        
        # Remove encryption markers for comparison
        decrypted_clean = {k: v for k, v in decrypted.items() if not k.endswith("_encrypted")}
        
        assert decrypted_clean == original

    def test_encrypt_payload_case_insensitive(self, payload_encryption):
        """Test that field name matching is case-insensitive."""
        payload = {
            "API_KEY": "secret_key",
            "Password": "secret_pass",
            "Authorization": "Bearer token",
        }
        
        encrypted = payload_encryption.encrypt_payload(payload)
        
        assert encrypted["API_KEY"] != "secret_key"
        assert encrypted["Password"] != "secret_pass"
        assert encrypted["Authorization"] != "Bearer token"

    def test_encrypt_payload_with_null_values(self, payload_encryption):
        """Test encrypting payload with null/empty sensitive values."""
        payload = {
            "api_key": None,
            "password": "",
            "username": "user1",
        }
        
        encrypted = payload_encryption.encrypt_payload(payload)
        
        # Null and empty should be passed through
        assert encrypted["api_key"] is None
        assert encrypted["password"] == ""
        assert encrypted["username"] == "user1"

    def test_decrypt_handles_missing_encryption_marker(self, payload_encryption):
        """Test that decrypt handles payloads without encryption markers."""
        payload = {
            "field1": "value1",
            "field2": "value2",
        }
        
        decrypted = payload_encryption.decrypt_payload(payload)
        
        # Should pass through unchanged
        assert decrypted["field1"] == "value1"
        assert decrypted["field2"] == "value2"


class TestEncryptionKeyRotation:
    """Tests for key rotation scenarios."""

    def test_different_keys_produce_different_ciphertexts(self):
        """Test that different keys encrypt to different values."""
        plaintext = "same message"
        
        enc1 = AuditLogEncryption(AuditLogEncryption.generate_master_key())
        enc2 = AuditLogEncryption(AuditLogEncryption.generate_master_key())
        
        cipher1 = enc1.encrypt_field(plaintext)
        cipher2 = enc2.encrypt_field(plaintext)
        
        assert cipher1 != cipher2

    def test_same_key_different_encryptions_different_ciphertexts(self, encryption_service):
        """Test that same plaintext with same key produces different ciphertexts."""
        plaintext = "repeated message"
        
        cipher1 = encryption_service.encrypt_field(plaintext)
        cipher2 = encryption_service.encrypt_field(plaintext)
        
        # Fernet includes timestamp and nonce, so ciphertexts should differ
        assert cipher1 != cipher2
        
        # But both should decrypt to same value
        assert encryption_service.decrypt_field(cipher1) == plaintext
        assert encryption_service.decrypt_field(cipher2) == plaintext
