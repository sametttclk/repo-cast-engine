"""FFmpeg Video Composer implementing multi-track video rendering.

Assembles Part 1 (Visual showcase with kinetic text overlays) and
Part 2 (Talking Avatar presenter clips with subtitles) into a finalized 1080p MP4.
Executes purely on CPU via `libx264`, zero GPU/CUDA required.
"""

import asyncio
import logging
import os
import tempfile
from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.services.interfaces import BaseVideoComposer

logger = logging.getLogger("repocast.ffmpeg_composer")


class FFmpegVideoComposer(BaseVideoComposer):
    """Assembles final multi-track video using FFmpeg subprocess execution."""

    def __init__(self, ffmpeg_bin: Optional[str] = None):
        settings = get_settings()
        self.ffmpeg_bin = ffmpeg_bin or settings.get_ffmpeg_binary()

    async def create_scene_clip(
        self,
        image_path: str,
        audio_path: str,
        output_path: str,
        overlay_text: Optional[str] = None,
        duration_sec: Optional[float] = None,
    ) -> str:
        """Create a single video clip from an image and an audio track with optional text overlay."""
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        vf_filters = [
            "scale=1920:1080:force_original_aspect_ratio=decrease",
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x0f172a",
            "format=yuv420p",
        ]

        # Draw kinetic text overlay if provided
        if overlay_text and overlay_text.strip():
            sanitized = overlay_text.replace("'", "").replace(":", " - ").replace("\\", "/")
            # Use drawtext filter with fallback styling
            drawtext_filter = (
                f"drawtext=text='{sanitized}':"
                "x=(w-text_w)/2:y=h-160:"
                "fontsize=48:fontcolor=white:"
                "box=1:boxcolor=black@0.6:boxborderw=16"
            )
            vf_filters.append(drawtext_filter)

        vf_string = ",".join(vf_filters)

        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-loop", "1",
            "-i", image_path,
            "-i", audio_path,
            "-vf", vf_string,
            "-c:v", "libx264",
            "-c:a", "aac",
            "-b:a", "192k",
            "-pix_fmt", "yuv420p",
            "-shortest",
            output_path,
        ]

        logger.info("Rendering scene clip via FFmpeg: %s", output_path)
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            err_text = stderr.decode("utf-8", errors="replace")
            logger.error("FFmpeg scene creation failed: %s", err_text)
            raise RuntimeError(f"FFmpeg scene creation error: {err_text}")

        return output_path

    async def compose_video(
        self,
        part1_assets: List[Dict[str, Any]],
        part2_assets: List[Dict[str, Any]],
        background_music_path: Optional[str],
        output_path: str,
        resolution: str = "1920x1080",
        fps: int = 30,
    ) -> str:
        """Concatenate all scene clips from Part 1 and Part 2 into the final video."""
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        work_dir = os.path.dirname(os.path.abspath(output_path))

        all_clip_paths: List[str] = []

        # Collect Part 1 clips
        for asset in part1_assets:
            clip_path = asset.get("clip_path")
            if clip_path and os.path.isfile(clip_path):
                all_clip_paths.append(clip_path)

        # Collect Part 2 clips
        for asset in part2_assets:
            clip_path = asset.get("clip_path")
            if clip_path and os.path.isfile(clip_path):
                all_clip_paths.append(clip_path)

        if not all_clip_paths:
            raise RuntimeError("Cannot compose video: no scene clips were provided or rendered.")

        # If only one clip, copy directly to output_path
        if len(all_clip_paths) == 1:
            cmd = [
                self.ffmpeg_bin,
                "-y",
                "-i", all_clip_paths[0],
                "-c", "copy",
                output_path,
            ]
            proc = await asyncio.create_subprocess_exec(*cmd)
            await proc.communicate()
            return output_path

        # Generate concat demuxer file
        concat_file_path = os.path.join(work_dir, "concat_list.txt")
        with open(concat_file_path, "w", encoding="utf-8") as f:
            for clip in all_clip_paths:
                # Format for FFmpeg concat: file '/path/to/clip.mp4'
                safe_path = os.path.abspath(clip).replace("\\", "/")
                f.write(f"file '{safe_path}'\n")

        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_file_path,
            "-c:v", "libx264",
            "-c:a", "aac",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            output_path,
        ]

        logger.info("Concatenating %s clips into final video: %s", len(all_clip_paths), output_path)
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            err_text = stderr.decode("utf-8", errors="replace")
            logger.error("FFmpeg concat failed: %s", err_text)
            raise RuntimeError(f"FFmpeg concatenation error: {err_text}")

        # Clean up concat file
        try:
            os.remove(concat_file_path)
        except OSError:
            pass

        logger.info("Final video composed successfully: %s", output_path)
        return output_path
