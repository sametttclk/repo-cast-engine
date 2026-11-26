"""Pipeline execution and job status endpoints.

Handles repository ingestion, storyboard generation, and status tracking with BYOK support.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Header, HTTPException, status
from app.core.config import get_settings
from app.core.security import KeyManager, SecurityError
from app.models.job import AnalyzeJobRequest, JobResponse
from app.services.job_manager import job_manager

logger = logging.getLogger("repocast.pipeline_endpoint")
router = APIRouter(prefix="/jobs", tags=["Pipeline & Jobs"])


@router.post(
    "/analyze",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger GitHub repository analysis and storyboard generation",
)
async def analyze_repository(
    request: AnalyzeJobRequest,
    x_gemini_api_key: Optional[str] = Header(
        None,
        alias="X-Gemini-Api-Key",
        description="Optional BYOK Gemini API key (raw string or 'enc:<FernetToken>')",
    ),
    x_github_token: Optional[str] = Header(
        None,
        alias="X-GitHub-Token",
        description="Optional BYOK GitHub Personal Access Token (raw string or 'enc:<FernetToken>')",
    ),
    x_tts_api_key: Optional[str] = Header(
        None,
        alias="X-TTS-Api-Key",
        description="Optional BYOK TTS API key for external voice providers",
    ),
):
    """Initiates Phase 1 analysis and video storyboarding for a GitHub repository.

    **Stateless BYOK Support:**
    - If `X-Gemini-Api-Key` is passed, it takes precedence over server defaults.
    - If `X-GitHub-Token` is passed, it allows querying private repos or bypassing GitHub rate limits.
    - Headers may contain raw keys or Fernet encrypted tokens (`enc:<token>`).
    """
    settings = get_settings()

    # Safely resolve BYOK credentials
    try:
        resolved_gemini_key = KeyManager.resolve_credential(
            header_value=x_gemini_api_key,
            env_fallback=settings.GEMINI_API_KEY,
            credential_name="Gemini API Key",
        )
    except SecurityError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid X-Gemini-Api-Key credential: {str(err)}",
        )

    try:
        resolved_github_token = KeyManager.resolve_credential(
            header_value=x_github_token,
            env_fallback=settings.GITHUB_TOKEN,
            credential_name="GitHub Token",
        )
    except SecurityError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid X-GitHub-Token credential: {str(err)}",
        )

    job = await job_manager.create_job(
        repo_url=request.repo_url,
        target_duration_sec=request.target_duration_sec,
        language=request.language,
        gemini_api_key=resolved_gemini_key,
        github_token=resolved_github_token,
    )

    return JobResponse(
        job_id=job.job_id,
        repo_url=job.repo_url,
        target_duration_sec=job.target_duration_sec,
        language=job.language,
        status=job.status,
        progress_percent=job.progress_percent,
        created_at=job.created_at,
        updated_at=job.updated_at,
        storyboard=job.storyboard,
        error_message=job.error_message,
        metadata=job.metadata,
    )


@router.get(
    "/{job_id}",
    response_model=JobResponse,
    status_code=status.HTTP_200_OK,
    summary="Get job state and generated storyboard",
)
async def get_job_status(job_id: str):
    """Retrieve current state and output of an asynchronous pipeline job."""
    job = await job_manager.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' not found.",
        )

    return JobResponse(
        job_id=job.job_id,
        repo_url=job.repo_url,
        target_duration_sec=job.target_duration_sec,
        language=job.language,
        status=job.status,
        progress_percent=job.progress_percent,
        created_at=job.created_at,
        updated_at=job.updated_at,
        storyboard=job.storyboard,
        error_message=job.error_message,
        metadata=job.metadata,
    )
