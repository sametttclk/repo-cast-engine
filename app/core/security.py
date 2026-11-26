"""Symmetric encryption and BYOK (Bring Your Own Key) security utilities.

Provides safe handling of API credentials using Fernet symmetric encryption.
Ensures raw API keys are never exposed in log outputs, audit trails, or exceptions.
"""

import logging
from typing import Optional
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

logger = logging.getLogger("repocast.security")


class SecurityError(Exception):
    """Base exception for security and encryption operations."""
    pass


class KeyManager:
    """Manages encryption, decryption, and masking of user/client credentials."""

    @staticmethod
    def generate_key() -> str:
        """Generate a fresh 32-byte url-safe base64 Fernet key."""
        return Fernet.generate_key().decode("utf-8")

    @classmethod
    def get_cipher(cls, master_key: Optional[str] = None) -> Fernet:
        """Obtain a Fernet cipher instance using provided key or settings."""
        resolved_key = master_key or get_settings().MASTER_ENCRYPTION_KEY
        if not resolved_key:
            raise SecurityError(
                "MASTER_ENCRYPTION_KEY is not configured. Encryption/decryption operations are unavailable."
            )
        try:
            return Fernet(resolved_key.encode("utf-8"))
        except Exception as exc:
            raise SecurityError(f"Invalid MASTER_ENCRYPTION_KEY format: {str(exc)}") from exc

    @classmethod
    def encrypt_secret(cls, secret_value: str, master_key: Optional[str] = None) -> str:
        """Encrypt a raw string secret into a Fernet base64 ciphertext token."""
        if not secret_value or not secret_value.strip():
            raise SecurityError("Cannot encrypt empty or null secret.")
        cipher = cls.get_cipher(master_key)
        return cipher.encrypt(secret_value.strip().encode("utf-8")).decode("utf-8")

    @classmethod
    def decrypt_secret(cls, token: str, master_key: Optional[str] = None) -> str:
        """Decrypt a Fernet base64 ciphertext token back into the raw secret."""
        if not token or not token.strip():
            raise SecurityError("Cannot decrypt empty or null token.")
        cipher = cls.get_cipher(master_key)
        try:
            decrypted = cipher.decrypt(token.strip().encode("utf-8"))
            return decrypted.decode("utf-8")
        except InvalidToken as exc:
            raise SecurityError("Failed to decrypt secret: invalid token or mismatched encryption key.") from exc
        except Exception as exc:
            raise SecurityError(f"Decryption failed: {str(exc)}") from exc

    @staticmethod
    def mask_secret(secret: Optional[str]) -> str:
        """Mask a sensitive key or token to prevent exposure in logs or API responses.
        
        Example:
            'sk-1234567890abcdef' -> 'sk-***cdef'
            'short' -> '***'
        """
        if not secret:
            return ""
        stripped = secret.strip()
        length = len(stripped)
        if length <= 6:
            return "***"
        if length <= 12:
            return f"{stripped[:2]}***{stripped[-2:]}"
        return f"{stripped[:4]}***{stripped[-4:]}"

    @classmethod
    def resolve_credential(
        cls,
        header_value: Optional[str],
        env_fallback: Optional[str],
        credential_name: str = "credential",
    ) -> Optional[str]:
        """Resolve a credential from BYOK header or fallback environment variable.
        
        If header_value is provided:
        - If it starts with 'enc:' or matches Fernet token format, it is decrypted.
        - Otherwise, it is treated as a plaintext BYOK header (trimmed).
        If header_value is absent, falls back to env_fallback.
        """
        if header_value and header_value.strip():
            candidate = header_value.strip()
            # If explicitly tagged as encrypted
            if candidate.startswith("enc:"):
                raw_token = candidate[4:]
                try:
                    resolved = cls.decrypt_secret(raw_token)
                    logger.debug("Successfully decrypted BYOK %s from header", credential_name)
                    return resolved
                except SecurityError as err:
                    logger.error("Failed to decrypt BYOK %s header: %s", credential_name, str(err))
                    raise
            # Try decrypting in case client passed Fernet token directly
            try:
                # Fernet tokens are 100+ chars, start with gAAAAA
                if candidate.startswith("gAAAAA") and len(candidate) > 60:
                    return cls.decrypt_secret(candidate)
            except Exception:
                pass
            # Treat as plain BYOK key
            return candidate

        return env_fallback
