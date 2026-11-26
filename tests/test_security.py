"""Unit tests for Fernet symmetric encryption and BYOK key security."""

import pytest
from cryptography.fernet import Fernet
from app.core.security import KeyManager, SecurityError


def test_fernet_encryption_decryption_roundtrip(master_key: str):
    """Verify that raw secret is securely encrypted and correctly decrypted."""
    raw_secret = "AIzaSyD-sample-gemini-api-key-9988776655"
    token = KeyManager.encrypt_secret(raw_secret, master_key=master_key)

    assert token != raw_secret
    assert token.startswith("gAAAAA")

    decrypted = KeyManager.decrypt_secret(token, master_key=master_key)
    assert decrypted == raw_secret


def test_encryption_fails_with_empty_secret():
    """Ensure attempting to encrypt empty secrets raises SecurityError."""
    with pytest.raises(SecurityError, match="Cannot encrypt empty or null secret"):
        KeyManager.encrypt_secret("")

    with pytest.raises(SecurityError, match="Cannot encrypt empty or null secret"):
        KeyManager.encrypt_secret("   ")


def test_decryption_fails_with_invalid_token(master_key: str):
    """Ensure corrupted or invalid tokens raise SecurityError without leaking details."""
    with pytest.raises(SecurityError, match="Failed to decrypt secret"):
        KeyManager.decrypt_secret("invalid-tampered-token", master_key=master_key)


def test_decryption_fails_with_mismatched_key():
    """Ensure tokens encrypted with one key cannot be decrypted by a different key."""
    key1 = Fernet.generate_key().decode()
    key2 = Fernet.generate_key().decode()

    raw = "sk-super-secret-key"
    token = KeyManager.encrypt_secret(raw, master_key=key1)

    with pytest.raises(SecurityError, match="Failed to decrypt secret"):
        KeyManager.decrypt_secret(token, master_key=key2)


def test_mask_secret():
    """Ensure raw secrets are masked correctly and never fully exposed."""
    assert KeyManager.mask_secret(None) == ""
    assert KeyManager.mask_secret("") == ""
    assert KeyManager.mask_secret("abc") == "***"
    assert KeyManager.mask_secret("12345678") == "12***78"
    assert KeyManager.mask_secret("AIzaSyD1234567890xyz") == "AIza***0xyz"


def test_resolve_credential_plain_and_encrypted(master_key: str):
    """Test resolution of credentials from headers (raw and encrypted) and fallback."""
    raw_key = "ghp_1234567890abcdef"
    token = KeyManager.encrypt_secret(raw_key, master_key=master_key)

    # 1. Plain BYOK header
    resolved_plain = KeyManager.resolve_credential("my-custom-key", env_fallback="env-default")
    assert resolved_plain == "my-custom-key"

    # 2. Encrypted BYOK header with 'enc:' prefix
    resolved_enc = KeyManager.resolve_credential(f"enc:{token}", env_fallback="env-default")
    assert resolved_enc == raw_key

    # 3. Direct Fernet token without prefix
    resolved_direct = KeyManager.resolve_credential(token, env_fallback="env-default")
    assert resolved_direct == raw_key

    # 4. Fallback to environment when header is absent
    resolved_fallback = KeyManager.resolve_credential(None, env_fallback="env-default")
    assert resolved_fallback == "env-default"
