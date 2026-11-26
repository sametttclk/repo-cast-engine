"""Key management and BYOK request/response schemas."""

from typing import Optional
from pydantic import BaseModel, Field


class EncryptKeyRequest(BaseModel):
    """Payload to safely encrypt an API key or token using the server's Master Key."""

    raw_key: str = Field(
        ...,
        description="Raw API key to encrypt (e.g. Gemini API key, GitHub token, TTS key)",
    )
    key_name: Optional[str] = Field(
        default=None,
        description="Optional human-readable label for client reference (e.g. 'gemini_prod')",
    )


class EncryptKeyResponse(BaseModel):
    """Response containing Fernet ciphertext token and masked key preview."""

    encrypted_token: str = Field(
        ...,
        description="Fernet ciphertext string safe for external storage or passing in 'enc:<token>' headers",
    )
    masked_key: str = Field(
        ...,
        description="Partially masked representation safe for display and logging (e.g. 'AIza***1234')",
    )
    key_name: Optional[str] = None


class ValidateKeyResponse(BaseModel):
    """Status of BYOK credentials readiness and server encryption capability."""

    encryption_available: bool
    active_providers: dict[str, bool]
    message: str
