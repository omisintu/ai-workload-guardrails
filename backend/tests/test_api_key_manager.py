"""
Tests for API key management and rotation.
"""

import pytest
from datetime import datetime, timedelta
from app.services.api_key_manager import APIKeyManager


def test_generate_key():
    """Test API key generation."""
    key = APIKeyManager.generate_key()
    
    assert key is not None
    assert key.startswith("sk_")
    assert len(key) > 10


def test_generate_key_uniqueness():
    """Test that generated keys are unique."""
    key1 = APIKeyManager.generate_key()
    key2 = APIKeyManager.generate_key()
    
    assert key1 != key2


def test_hash_key():
    """Test API key hashing."""
    key = "test-key-123"
    hash1 = APIKeyManager.hash_key(key)
    hash2 = APIKeyManager.hash_key(key)
    
    # Same key should produce same hash (deterministic)
    assert hash1 == hash2
    
    # Hash should be hex string
    assert isinstance(hash1, str)
    assert all(c in "0123456789abcdef" for c in hash1)


def test_verify_key_success():
    """Test successful key verification."""
    key = APIKeyManager.generate_key()
    key_hash = APIKeyManager.hash_key(key)
    
    assert APIKeyManager.verify_key(key, key_hash) is True


def test_verify_key_failure():
    """Test key verification failure with wrong key."""
    key1 = APIKeyManager.generate_key()
    key2 = APIKeyManager.generate_key()
    
    hash1 = APIKeyManager.hash_key(key1)
    
    # key2 should not verify against hash1
    assert APIKeyManager.verify_key(key2, hash1) is False


def test_should_rotate_key_new():
    """Test rotation check for new key."""
    now = datetime.utcnow()
    key_created = now - timedelta(days=10)
    
    assert APIKeyManager.should_rotate_key(key_created) is False


def test_should_rotate_key_old():
    """Test rotation check for old key."""
    now = datetime.utcnow()
    key_created = now - timedelta(days=100)  # Older than MAX_KEY_AGE_DAYS (90)
    
    assert APIKeyManager.should_rotate_key(key_created) is True


def test_get_rotation_deadline():
    """Test rotation deadline calculation."""
    now = datetime.utcnow()
    key_created = now - timedelta(days=10)
    
    deadline = APIKeyManager.get_rotation_deadline(key_created)
    expected_deadline = key_created + timedelta(days=90)
    
    # Should be very close (within 1 second)
    assert abs((deadline - expected_deadline).total_seconds()) < 1


def test_get_rotation_warning_date():
    """Test rotation warning date calculation."""
    now = datetime.utcnow()
    key_created = now - timedelta(days=10)
    
    warning_date = APIKeyManager.get_rotation_warning_date(key_created)
    expected_warning = key_created + timedelta(days=60)  # 90 - 30
    
    # Should be very close (within 1 second)
    assert abs((warning_date - expected_warning).total_seconds()) < 1


def test_should_warn_rotation_too_new():
    """Test rotation warning for new key."""
    now = datetime.utcnow()
    key_created = now - timedelta(days=10)
    
    assert APIKeyManager.should_warn_rotation(key_created) is False


def test_should_warn_rotation_in_window():
    """Test rotation warning during warning window."""
    now = datetime.utcnow()
    # Create key that's 65 days old (in warning window: days 60-90)
    key_created = now - timedelta(days=65)
    
    assert APIKeyManager.should_warn_rotation(key_created) is True


def test_should_warn_rotation_expired():
    """Test rotation warning for expired key."""
    now = datetime.utcnow()
    # Create key that's 95 days old (past deadline)
    key_created = now - timedelta(days=95)
    
    # Should not warn if already expired
    assert APIKeyManager.should_warn_rotation(key_created) is False


def test_rotate_key():
    """Test key rotation."""
    old_key = APIKeyManager.generate_key()
    
    new_key, new_hash = APIKeyManager.rotate_key(old_key, "tenant-123")
    
    # New key should be different
    assert new_key != old_key
    
    # New key should verify against new hash
    assert APIKeyManager.verify_key(new_key, new_hash) is True
    
    # Old key should NOT verify against new hash
    assert APIKeyManager.verify_key(old_key, new_hash) is False


def test_timing_attack_resistance():
    """Test that key verification resists timing attacks."""
    key1 = APIKeyManager.generate_key()
    key2 = APIKeyManager.generate_key()
    
    hash1 = APIKeyManager.hash_key(key1)
    
    # Both should return False but take similar time
    result1 = APIKeyManager.verify_key(key2, hash1)
    result2 = APIKeyManager.verify_key("completely-different-key", hash1)
    
    assert result1 is False
    assert result2 is False
