"""In-memory async job manager and pipeline coordinator for Phase 1."""

import asyncio
from datetime import datetime, timezone
import logging
from typing import Dict, Optional
from app.core.security import KeyManager
from app.models.job import Job, JobStatus
from app.services.github_parser import GitHubParser
from app.services.scriptwriter import ScriptwriterService

logger = logging.getLogger("repocast.job_manager")


class JobManager:
    """Thread-safe in-memory job repository and asynchronous pipeline runner."""

    def __init__(self):
        self._jobs: Dict[str, Job] = {}
        self._lock = asyncio.Lock()
        self.github_parser = GitHubParser()

    async def create_job(
        self,
        repo_url: str,
        target_duration_sec: int = 60,
        language: str = "en",
        gemini_api_key: Optional[str] = None,
        github_token: Optional[str] = None,
    ) -> Job:
        """Create and register a new pipeline job, then dispatch async execution."""
        job = Job(
            repo_url=repo_url,
            target_duration_sec=target_duration_sec,
            language=language,
            status=JobStatus.PENDING,
            progress_percent=0,
            metadata={
                "has_custom_gemini_key": bool(gemini_api_key),
                "has_custom_github_token": bool(github_token),
            },
        )
        async with self._lock:
            self._jobs[job.job_id] = job

        # Launch async task in background
        asyncio.create_task(
            self._run_pipeline_phase1(
                job_id=job.job_id,
                gemini_api_key=gemini_api_key,
                github_token=github_token,
            )
        )
        return job

    async def get_job(self, job_id: str) -> Optional[Job]:
        """Retrieve a job by its unique identifier."""
        async with self._lock:
            return self._jobs.get(job_id)

    async def _update_job(
        self,
        job_id: str,
        status: Optional[JobStatus] = None,
        progress: Optional[int] = None,
        error_message: Optional[str] = None,
        storyboard=None,
        extra_metadata: Optional[dict] = None,
    ) -> None:
        """Update job progress and state."""
        async with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            if status is not None:
                job.status = status
            if progress is not None:
                job.progress_percent = progress
            if error_message is not None:
                job.error_message = error_message
            if storyboard is not None:
                job.storyboard = storyboard
            if extra_metadata:
                job.metadata.update(extra_metadata)
            job.updated_at = datetime.now(timezone.utc)

    async def _run_pipeline_phase1(
        self,
        job_id: str,
        gemini_api_key: Optional[str] = None,
        github_token: Optional[str] = None,
    ) -> None:
        """Execute Phase 1 pipeline: GitHub Ingestion -> AI Storyboarding."""
        job = await self.get_job(job_id)
        if not job:
            return

        try:
            # Stage 1: GitHub Ingestion
            logger.info("Job %s: Starting GitHub parsing for %s", job_id, job.repo_url)
            await self._update_job(job_id, status=JobStatus.ANALYZING, progress=15)

            analysis = await self.github_parser.fetch_repository(
                repo_url=job.repo_url,
                token=github_token,
            )

            await self._update_job(
                job_id,
                progress=40,
                extra_metadata={
                    "repo_full_name": analysis.full_name,
                    "stars_count": analysis.stars_count,
                    "primary_language": analysis.primary_language,
                    "tech_stack": analysis.tech_stack_detected,
                },
            )

            # Stage 2: AI Scriptwriting & Storyboarding
            logger.info("Job %s: Generating storyboard with Gemini", job_id)
            await self._update_job(job_id, progress=50)

            scriptwriter = ScriptwriterService(api_key=gemini_api_key)
            storyboard = await scriptwriter.generate_storyboard(
                analysis=analysis,
                target_duration_sec=job.target_duration_sec,
                language=job.language,
            )

            # In Phase 1, SCRIPTED concludes the text/storyboard generation stage
            await self._update_job(
                job_id,
                status=JobStatus.SCRIPTED,
                progress=100,
                storyboard=storyboard,
            )
            logger.info("Job %s: Phase 1 pipeline completed successfully (SCRIPTED)", job_id)

        except Exception as exc:
            logger.exception("Job %s failed: %s", job_id, str(exc))
            await self._update_job(
                job_id,
                status=JobStatus.FAILED,
                error_message=str(exc),
            )


# Global singleton instance of JobManager
job_manager = JobManager()
