"""Pipeline execution and job status endpoints.

Handles repository ingestion, storyboard generation, full video rendering, and downloads with BYOK support.
"""

import logging
import os
import shutil
import tempfile
from typing import Optional
from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.core.security import KeyManager, SecurityError
from app.models.job import AnalyzeJobRequest, JobResponse, JobStatus
from app.services.job_manager import job_manager

logger = logging.getLogger("repocast.pipeline_endpoint")
router = APIRouter(prefix="/jobs", tags=["Pipeline & Jobs"])


@router.post(
    "/analyze",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger GitHub repository analysis and storyboard creation (Phase 1)",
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
    """Initiates Phase 1 analysis and video storyboarding for a GitHub repository."""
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
        full_pipeline=False,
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
        output_video_path=job.output_video_path,
        download_url=job.download_url,
        error_message=job.error_message,
        metadata=job.metadata,
    )


@router.post(
    "/generate",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger full end-to-end video generation pipeline (Phase 2)",
)
async def generate_video(
    repo_url: str = Form(..., description="GitHub repository URL"),
    target_duration_sec: int = Form(60, ge=30, le=180, description="Target duration in seconds"),
    language: str = Form("en", description="Target language (e.g. 'en', 'tr')"),
    avatar_file: Optional[UploadFile] = File(
        None,
        description="Optional custom presenter portrait image or video file",
    ),
    voice_sample_file: Optional[UploadFile] = File(
        None,
        description="Optional 5-10s speaker voice .wav sample for voice cloning",
    ),
    x_gemini_api_key: Optional[str] = Header(None, alias="X-Gemini-Api-Key"),
    x_github_token: Optional[str] = Header(None, alias="X-GitHub-Token"),
    x_colab_worker_url: Optional[str] = Header(
        None,
        alias="X-Colab-Worker-Url",
        description="BYOK public Cloudflare URL of active Colab GPU worker",
    ),
    x_worker_secret: Optional[str] = Header(
        None,
        alias="X-Worker-Secret",
        description="BYOK secret authentication key for Colab GPU worker",
    ),
):
    """Triggers the full 5-stage automated video generation pipeline:
    1. Ingestion & Architecture Extraction
    2. AI Storyboarding (Gemini / Fallback)
    3. Part 1 Visual & Narration Synthesis (Imagen / Pillow cards + Edge-TTS/XTTS)
    4. Part 2 Talking Avatar Lip-Sync (Wav2Lip / Animated Zoom)
    5. Final 1080p Video Composition via FFmpeg
    """
    settings = get_settings()

    # Resolve credentials
    resolved_gemini_key = KeyManager.resolve_credential(
        header_value=x_gemini_api_key,
        env_fallback=settings.GEMINI_API_KEY,
        credential_name="Gemini API Key",
    )
    resolved_github_token = KeyManager.resolve_credential(
        header_value=x_github_token,
        env_fallback=settings.GITHUB_TOKEN,
        credential_name="GitHub Token",
    )
    resolved_colab_url = KeyManager.resolve_credential(
        header_value=x_colab_worker_url,
        env_fallback=settings.COLAB_WORKER_URL,
        credential_name="Colab Worker URL",
    )
    resolved_worker_secret = KeyManager.resolve_credential(
        header_value=x_worker_secret,
        env_fallback=settings.WORKER_SECRET,
        credential_name="Colab Worker Secret",
    )

    # Save uploaded files to staging if provided
    staging_dir = os.path.join(settings.STORAGE_DIR, "staging")
    os.makedirs(staging_dir, exist_ok=True)

    avatar_saved_path = None
    if avatar_file and avatar_file.filename:
        avatar_saved_path = os.path.join(staging_dir, f"avatar_{avatar_file.filename}")
        with open(avatar_saved_path, "wb") as f:
            f.write(await avatar_file.read())

    voice_saved_path = None
    if voice_sample_file and voice_sample_file.filename:
        voice_saved_path = os.path.join(staging_dir, f"voice_{voice_sample_file.filename}")
        with open(voice_saved_path, "wb") as f:
            f.write(await voice_sample_file.read())

    job = await job_manager.create_job(
        repo_url=repo_url,
        target_duration_sec=target_duration_sec,
        language=language,
        gemini_api_key=resolved_gemini_key,
        github_token=resolved_github_token,
        full_pipeline=True,
        colab_worker_url=resolved_colab_url,
        worker_secret=resolved_worker_secret,
        avatar_file_path=avatar_saved_path,
        speaker_wav_path=voice_saved_path,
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
        output_video_path=job.output_video_path,
        download_url=job.download_url,
        error_message=job.error_message,
        metadata=job.metadata,
    )


@router.get(
    "/{job_id}",
    response_model=JobResponse,
    status_code=status.HTTP_200_OK,
    summary="Get job state and generated assets",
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
        output_video_path=job.output_video_path,
        download_url=job.download_url,
        error_message=job.error_message,
        metadata=job.metadata,
    )


@router.get(
    "/{job_id}/download",
    summary="Download finalized rendered video MP4",
)
async def download_job_video(job_id: str):
    """Stream or download the completed 1080p promotional video for a completed job."""
    job = await job_manager.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' not found.",
        )

    if job.status != JobStatus.COMPLETED or not job.output_video_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Video is not ready for download. Current status: {job.status}",
        )

    if not os.path.isfile(job.output_video_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rendered video file not found on server disk.",
        )

    return FileResponse(
        path=job.output_video_path,
        media_type="video/mp4",
        filename=f"repocast_{job.job_id[:8]}.mp4",
    )
