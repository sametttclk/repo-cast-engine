"""BYOK (Bring Your Own Key) credential encryption and validation endpoints.

Enables clients to safely encrypt API credentials (e.g. Gemini, GitHub) into Fernet tokens
before persisting in external databases or transmitting in stateless request headers.
Guarantees raw secret keys are NEVER logged or leaked.
"""

import logging
from fastapi import APIRouter, HTTPException, status
from app.core.config import get_settings
from app.core.security import KeyManager, SecurityError
from app.models.keys import EncryptKeyRequest, EncryptKeyResponse, ValidateKeyResponse

logger = logging.getLogger("repocast.keys_endpoint")
router = APIRouter(prefix="/keys", tags=["BYOK Key Management"])


@router.post(
    "/encrypt",
    response_model=EncryptKeyResponse,
    status_code=status.HTTP_200_OK,
    summary="Encrypt an API key into a secure Fernet token",
)
async def encrypt_api_key(request: EncryptKeyRequest):
    """Encrypt a client-provided raw API key using the engine's MASTER_ENCRYPTION_KEY.
    
    The resulting token can be passed in HTTP headers such as:
    `X-Gemini-Api-Key: enc:<token>`
    
    Raw keys are never logged.
    """
    try:
        masked = KeyManager.mask_secret(request.raw_key)
        encrypted_token = KeyManager.encrypt_secret(request.raw_key)
        logger.info("Successfully encrypted key (name: %s, preview: %s)", request.key_name, masked)
        return EncryptKeyResponse(
            encrypted_token=encrypted_token,
            masked_key=masked,
            key_name=request.key_name,
        )
    except SecurityError as err:
        logger.error("Security error during key encryption: %s", str(err))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        )
    except Exception as exc:
        logger.error("Unexpected error during key encryption: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to encrypt key.",
        )


@router.get(
    "/validate",
    response_model=ValidateKeyResponse,
    status_code=status.HTTP_200_OK,
    summary="Validate BYOK subsystem and server default keys status",
)
async def validate_keys_subsystem():
    """Verify that symmetric encryption is active and audit which default provider keys are set."""
    settings = get_settings()
    try:
        KeyManager.get_cipher()
        encryption_available = True
        msg = "Encryption subsystem is fully operational."
    except SecurityError:
        encryption_available = False
        msg = "MASTER_ENCRYPTION_KEY is not set or invalid. BYOK token encryption/decryption is inactive."

    return ValidateKeyResponse(
        encryption_available=encryption_available,
        active_providers={
            "gemini": bool(settings.GEMINI_API_KEY),
            "github": bool(settings.GITHUB_TOKEN),
        },
        message=msg,
    )
