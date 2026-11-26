"""Application configuration loaded from environment variables and .env file."""

from functools import lru_cache
from typing import List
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
    MASTER_ENCRYPTION_KEY: str | None = Field(
        default=None,
        description="Fernet 32-byte url-safe base64 key used for encrypting/decrypting BYOK credentials",
    )

    # Default LLM Provider (Google Gemini)
    GEMINI_API_KEY: str | None = Field(
        default=None,
        description="Google Gemini API Key for storyboarding and scriptwriting",
    )
    GEMINI_MODEL: str = Field(
        default="gemini-2.5-flash",
        description="Gemini model identifier",
    )

    # GitHub integration
    GITHUB_TOKEN: str | None = Field(
        default=None,
        description="Default GitHub Personal Access Token to avoid unauthenticated rate limits",
    )

    # Phase 2 Providers
    TTS_PROVIDER: str = Field(default="edge_tts", description="edge_tts, xtts_v2, elevenlabs")
    LIPSYNC_PROVIDER: str = Field(default="wav2lip", description="wav2lip, sadtalker")
    STORAGE_DIR: str = Field(default="./outputs", description="Directory to store rendered assets")


@lru_cache
def get_settings() -> Settings:
    """Return cached instance of application settings."""
    return Settings()
