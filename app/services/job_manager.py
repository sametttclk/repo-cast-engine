"""Async job manager and end-to-end pipeline coordinator for Phase 1 & Phase 2."""

import asyncio
from datetime import datetime, timezone
import logging
import os
import shutil
from typing import Dict, Optional

from app.core.config import get_settings
from app.models.job import Job, JobStatus
from app.services.github_parser import GitHubParser
from app.services.providers.colab_lipsync_provider import ColabLipSyncProvider
from app.services.providers.colab_tts_provider import ColabTTSProvider
from app.services.providers.ffmpeg_composer import FFmpegVideoComposer
from app.services.providers.visual_provider import HybridVisualProvider
from app.services.scriptwriter import ScriptwriterService

logger = logging.getLogger("repocast.job_manager")


class JobManager:
    """Thread-safe job repository and multi-stage async video production orchestrator."""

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
        full_pipeline: bool = False,
        colab_worker_url: Optional[str] = None,
        worker_secret: Optional[str] = None,
        avatar_file_path: Optional[str] = None,
        speaker_wav_path: Optional[str] = None,
    ) -> Job:
        """Create a job instance and dispatch background execution."""
        settings = get_settings()
        job = Job(
            repo_url=repo_url,
            target_duration_sec=target_duration_sec,
            language=language,
            status=JobStatus.PENDING,
            progress_percent=0,
            metadata={
                "has_custom_gemini_key": bool(gemini_api_key),
                "has_custom_github_token": bool(github_token),
                "full_pipeline": full_pipeline,
                "colab_worker_url_configured": bool(colab_worker_url or settings.COLAB_WORKER_URL),
            },
        )

        async with self._lock:
            self._jobs[job.job_id] = job

        if full_pipeline:
            asyncio.create_task(
                self._run_full_pipeline_phase2(
                    job_id=job.job_id,
                    gemini_api_key=gemini_api_key,
                    github_token=github_token,
                    colab_worker_url=colab_worker_url,
                    worker_secret=worker_secret,
                    avatar_file_path=avatar_file_path,
                    speaker_wav_path=speaker_wav_path,
                )
            )
        else:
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
        output_video_path: Optional[str] = None,
        download_url: Optional[str] = None,
        extra_metadata: Optional[dict] = None,
    ) -> None:
        """Update job progress and lifecycle properties."""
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
            if output_video_path is not None:
                job.output_video_path = output_video_path
            if download_url is not None:
                job.download_url = download_url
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

            logger.info("Job %s: Generating storyboard with Gemini", job_id)
            await self._update_job(job_id, progress=50)

            scriptwriter = ScriptwriterService(api_key=gemini_api_key)
            storyboard = await scriptwriter.generate_storyboard(
                analysis=analysis,
                target_duration_sec=job.target_duration_sec,
                language=job.language,
            )

            await self._update_job(
                job_id,
                status=JobStatus.SCRIPTED,
                progress=100,
                storyboard=storyboard,
            )
            logger.info("Job %s: Phase 1 pipeline completed successfully (SCRIPTED)", job_id)

        except Exception as exc:
            logger.exception("Job %s failed in Phase 1: %s", job_id, str(exc))
            await self._update_job(
                job_id,
                status=JobStatus.FAILED,
                error_message=str(exc),
            )

    async def _run_full_pipeline_phase2(
        self,
        job_id: str,
        gemini_api_key: Optional[str] = None,
        github_token: Optional[str] = None,
        colab_worker_url: Optional[str] = None,
        worker_secret: Optional[str] = None,
        avatar_file_path: Optional[str] = None,
        speaker_wav_path: Optional[str] = None,
    ) -> None:
        """Execute full end-to-end video production pipeline (Phase 2)."""
        job = await self.get_job(job_id)
        if not job:
            return

        settings = get_settings()
        job_dir = os.path.abspath(os.path.join(settings.STORAGE_DIR, job_id))
        os.makedirs(job_dir, exist_ok=True)

        try:
            # 1. Stage 1: GitHub Ingestion (0 - 20%)
            logger.info("Job %s: [Stage 1/5] Ingesting repository %s", job_id, job.repo_url)
            await self._update_job(job_id, status=JobStatus.ANALYZING, progress=10)

            analysis = await self.github_parser.fetch_repository(
                repo_url=job.repo_url,
                token=github_token,
            )
            await self._update_job(
                job_id,
                progress=20,
                extra_metadata={
                    "repo_full_name": analysis.full_name,
                    "stars_count": analysis.stars_count,
                    "primary_language": analysis.primary_language,
                    "tech_stack": analysis.tech_stack_detected,
                },
            )

            # 2. Stage 2: AI Storyboarding (20 - 40%)
            logger.info("Job %s: [Stage 2/5] Creating 2-part video storyboard", job_id)
            scriptwriter = ScriptwriterService(api_key=gemini_api_key)
            storyboard = await scriptwriter.generate_storyboard(
                analysis=analysis,
                target_duration_sec=job.target_duration_sec,
                language=job.language,
            )
            await self._update_job(
                job_id,
                status=JobStatus.SCRIPTED,
                progress=35,
                storyboard=storyboard,
            )

            # 3. Stage 3: Media Generation - Part 1 Visuals & Narration (40 - 65%)
            logger.info("Job %s: [Stage 3/5] Synthesizing Part 1 visual showcase clips", job_id)
            await self._update_job(job_id, status=JobStatus.GENERATING_MEDIA, progress=40)

            visual_provider = HybridVisualProvider(gemini_api_key=gemini_api_key)
            tts_provider = ColabTTSProvider(
                colab_worker_url=colab_worker_url,
                worker_secret=worker_secret,
            )
            composer = FFmpegVideoComposer()

            part1_clips = []
            for scene in storyboard.part1_visual_showcase:
                idx = scene.scene_id
                img_path = os.path.join(job_dir, f"part1_scene_{idx}.png")
                audio_path = os.path.join(job_dir, f"part1_scene_{idx}.wav")
                clip_path = os.path.join(job_dir, f"part1_scene_{idx}.mp4")

                # Generate visual card / Imagen frame
                await visual_provider.generate_scene_asset(
                    prompt=scene.visual_prompt,
                    duration_sec=scene.duration_sec,
                    output_path=img_path,
                    options={
                        "overlay_text": scene.overlay_text,
                        "scene_id": idx,
                        "tech_stack": analysis.tech_stack_detected,
                        "repo_name": analysis.repo,
                    },
                )

                # Synthesize scene narration
                await tts_provider.synthesize_speech(
                    text=scene.narration_text,
                    output_path=audio_path,
                    language=job.language,
                    options={"speaker_wav": speaker_wav_path},
                )

                # Assemble scene clip
                await composer.create_scene_clip(
                    image_path=img_path,
                    audio_path=audio_path,
                    output_path=clip_path,
                    overlay_text=scene.overlay_text,
                    duration_sec=scene.duration_sec,
                )

                part1_clips.append({"clip_path": clip_path, "scene_id": idx})

            await self._update_job(job_id, progress=65)

            # 4. Stage 4: Talking Avatar Lip-Sync - Part 2 (65 - 85%)
            logger.info("Job %s: [Stage 4/5] Synthesizing Part 2 talking avatar lip-sync", job_id)
            await self._update_job(job_id, status=JobStatus.LIPSYNCING, progress=70)

            lipsync_provider = ColabLipSyncProvider(
                colab_worker_url=colab_worker_url,
                worker_secret=worker_secret,
            )

            # Resolve reference avatar portrait
            avatar_path = avatar_file_path or settings.DEFAULT_AVATAR_PATH
            if not os.path.isfile(avatar_path):
                # Fallback to visual card if avatar image missing
                avatar_path = os.path.join(job_dir, "part1_scene_1.png")

            part2_clips = []
            for scene in storyboard.part2_avatar_presentation:
                idx = scene.scene_id
                avatar_audio_path = os.path.join(job_dir, f"part2_scene_{idx}.wav")
                avatar_video_path = os.path.join(job_dir, f"part2_scene_{idx}_avatar.mp4")

                # Synthesize avatar speech dialogue
                await tts_provider.synthesize_speech(
                    text=scene.avatar_script,
                    output_path=avatar_audio_path,
                    language=job.language,
                    options={"speaker_wav": speaker_wav_path},
                )

                # Generate lip-synced talking avatar video
                await lipsync_provider.generate_lipsync(
                    face_source_path=avatar_path,
                    audio_path=avatar_audio_path,
                    output_path=avatar_video_path,
                    options={"subtitle_text": scene.subtitle_text},
                )

                part2_clips.append({"clip_path": avatar_video_path, "scene_id": idx})

            await self._update_job(job_id, progress=85)

            # 5. Stage 5: Final Multi-Track Assembly (85 - 100%)
            logger.info("Job %s: [Stage 5/5] Assembling final video with FFmpeg", job_id)
            await self._update_job(job_id, status=JobStatus.RENDERING, progress=90)

            final_video_path = os.path.join(job_dir, "final_promo.mp4")
            await composer.compose_video(
                part1_assets=part1_clips,
                part2_assets=part2_clips,
                background_music_path=None,
                output_path=final_video_path,
            )

            download_url = f"/api/v1/jobs/{job_id}/download"
            await self._update_job(
                job_id,
                status=JobStatus.COMPLETED,
                progress=100,
                output_video_path=final_video_path,
                download_url=download_url,
                extra_metadata={"final_video_size_bytes": os.path.getsize(final_video_path)},
            )
            logger.info("Job %s: Full video pipeline completed successfully -> %s", job_id, final_video_path)

        except Exception as exc:
            logger.exception("Job %s failed in Phase 2 pipeline: %s", job_id, str(exc))
            await self._update_job(
                job_id,
                status=JobStatus.FAILED,
                error_message=str(exc),
            )


# Global singleton instance of JobManager
job_manager = JobManager()
