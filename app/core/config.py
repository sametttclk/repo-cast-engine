"""Application configuration loaded from environment variables and .env file."""

from functools import lru_cache
import os
import shutil
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Global configuration settings for repo-cast-engine."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Project metadata
    PROJECT_NAME: str = "repo-cast-engine"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = Field(default="development", description="development, staging, production")

    # Server settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: List[str] = ["*"]

    # Symmetric encryption key for Bring-Your-Own-Key (BYOK)
    MASTER_ENCRYPTION_KEY: Optional[str] = Field(
        default=None,
        description="Fernet 32-byte url-safe base64 key used for encrypting/decrypting BYOK credentials",
    )

    # Default LLM Provider (Google Gemini)
    GEMINI_API_KEY: Optional[str] = Field(
        default=None,
        description="Google Gemini API Key for storyboarding and visual prompt generation",
    )
    GEMINI_MODEL: str = Field(
        default="gemini-2.5-flash",
        description="Gemini model identifier",
    )

    # GitHub integration
    GITHUB_TOKEN: Optional[str] = Field(
        default=None,
        description="Default GitHub Personal Access Token to avoid unauthenticated rate limits",
    )

    # Colab T4 GPU Worker integration (Phase 2 Zero-Cost TTS & LipSync)
    COLAB_WORKER_URL: Optional[str] = Field(
        default=None,
        description="Public tunnel URL of active Colab GPU Worker (e.g. https://xxx.trycloudflare.com)",
    )
    WORKER_SECRET: Optional[str] = Field(
        default=None,
        description="Shared authentication secret passed in X-Worker-Secret header",
    )

    # Default Avatar and Voice settings
    DEFAULT_AVATAR_PATH: str = Field(
        default="assets/default_avatar.png",
        description="Default reference avatar portrait image for talking avatar generation",
    )
    DEFAULT_VOICE_SAMPLE_PATH: Optional[str] = Field(
        default=None,
        description="Optional default 5-10s reference speaker .wav for XTTS voice cloning",
    )

    # Media generation providers
    TTS_PROVIDER: str = Field(default="edge_tts", description="edge_tts, colab_xtts, elevenlabs")
    LIPSYNC_PROVIDER: str = Field(default="wav2lip", description="wav2lip, fallback_kenburns")
    STORAGE_DIR: str = Field(default="./outputs", description="Directory to store rendered assets")
    FFMPEG_BIN: Optional[str] = Field(
        default=None,
        description="Custom path to ffmpeg binary (defaults to imageio-ffmpeg or system PATH)",
    )

    def get_ffmpeg_binary(self) -> str:
        """Resolve available ffmpeg executable path."""
        if self.FFMPEG_BIN and os.path.isfile(self.FFMPEG_BIN):
            return self.FFMPEG_BIN
        system_ffmpeg = shutil.which("ffmpeg")
        if system_ffmpeg:
            return system_ffmpeg
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return "ffmpeg"


@lru_cache
def get_settings() -> Settings:
    """Return cached instance of application settings."""
    return Settings()
