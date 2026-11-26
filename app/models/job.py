"""Job tracking models and lifecycle states for asynchronous video generation pipelines."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, Field

from app.models.storyboard import VideoStoryboard


class JobStatus(str, Enum):
    """Lifecycle statuses of an asynchronous video processing job."""

    PENDING = "PENDING"
    ANALYZING = "ANALYZING"
    SCRIPTED = "SCRIPTED"
    GENERATING_MEDIA = "GENERATING_MEDIA"
    LIPSYNCING = "LIPSYNCING"
    RENDERING = "RENDERING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class Job(BaseModel):
    """Represents a video generation job instance."""

    job_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    repo_url: str
    target_duration_sec: int = 60
    language: str = "en"
    status: JobStatus = JobStatus.PENDING
    progress_percent: int = Field(default=0, ge=0, le=100)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    storyboard: Optional[VideoStoryboard] = None
    output_video_path: Optional[str] = None
    download_url: Optional[str] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AnalyzeJobRequest(BaseModel):
    """Request payload for triggering repository analysis and storyboard creation."""

    repo_url: str = Field(
        ...,
        description="Public or accessible GitHub repository URL (e.g. 'https://github.com/owner/repo')",
        examples=["https://github.com/fastapi/fastapi"],
    )
    target_duration_sec: int = Field(
        default=60,
        ge=30,
        le=180,
        description="Desired target video duration in seconds (recommended: 60)",
    )
    language: str = Field(
        default="en",
        description="Target spoken and visual language (ISO code, e.g. 'en', 'tr')",
    )


class JobResponse(BaseModel):
    """API response schema for a pipeline job."""

    job_id: str
    repo_url: str
    target_duration_sec: int
    language: str
    status: JobStatus
    progress_percent: int
    created_at: datetime
    updated_at: datetime
    storyboard: Optional[VideoStoryboard] = None
    output_video_path: Optional[str] = None
    download_url: Optional[str] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
