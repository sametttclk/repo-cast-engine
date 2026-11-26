"""Health and system readiness endpoint."""

import os
from fastapi import APIRouter
from app.core.config import get_settings
from app.core.security import KeyManager

router = APIRouter(prefix="/health", tags=["Health & Readiness"])


@router.get("", summary="System Health & Provider Readiness Check")
async def get_health_status():
    """Returns comprehensive readiness status of the engine:
    - Service status
    - Symmetric encryption master key status
    - AI Provider readiness (Gemini, GitHub, TTS, LipSync)
    - Colab T4 GPU Worker tunnel configuration
    - FFmpeg binary availability
    - Output storage directory readiness
    """
    settings = get_settings()

    # Check encryption readiness
    encryption_ready = False
    try:
        KeyManager.get_cipher()
        encryption_ready = True
    except Exception:
        encryption_ready = False

    # Check output directory
    os.makedirs(settings.STORAGE_DIR, exist_ok=True)
    storage_ready = os.path.isdir(settings.STORAGE_DIR) and os.access(settings.STORAGE_DIR, os.W_OK)

    # Resolve ffmpeg binary
    ffmpeg_binary = settings.get_ffmpeg_binary()

    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "environment": settings.ENVIRONMENT,
        "security": {
            "master_encryption_key_configured": bool(settings.MASTER_ENCRYPTION_KEY),
            "encryption_cipher_ready": encryption_ready,
            "byok_support": "active",
        },
        "providers": {
            "llm": {
                "provider": "google-gemini",
                "model": settings.GEMINI_MODEL,
                "server_key_configured": bool(settings.GEMINI_API_KEY),
                "fallback_mode": not bool(settings.GEMINI_API_KEY),
            },
            "visual": {
                "provider": "hybrid_imagen_pillow",
                "default_resolution": "1920x1080",
            },
            "github": {
                "token_configured": bool(settings.GITHUB_TOKEN),
            },
            "tts": {
                "provider": settings.TTS_PROVIDER,
                "colab_worker_configured": bool(settings.COLAB_WORKER_URL),
                "local_fallback": "edge-tts",
            },
            "lipsync": {
                "provider": settings.LIPSYNC_PROVIDER,
                "colab_worker_configured": bool(settings.COLAB_WORKER_URL),
                "local_fallback": "ffmpeg-animated-avatar",
            },
        },
        "engine": {
            "ffmpeg_binary": ffmpeg_binary,
            "default_avatar_present": os.path.isfile(settings.DEFAULT_AVATAR_PATH),
        },
        "storage": {
            "directory": settings.STORAGE_DIR,
            "writable": storage_ready,
        },
    }
