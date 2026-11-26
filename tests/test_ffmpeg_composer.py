"""Unit tests for FFmpegVideoComposer."""

import os
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from app.services.providers.ffmpeg_composer import FFmpegVideoComposer


def test_ffmpeg_composer_binary_resolution():
    """Verify composer resolves a valid ffmpeg binary path."""
    composer = FFmpegVideoComposer()
    assert composer.ffmpeg_bin is not None
    assert len(composer.ffmpeg_bin) > 0


@pytest.mark.asyncio
async def test_ffmpeg_create_scene_clip_mocked(tmp_path):
    """Verify create_scene_clip invokes FFmpeg with correct arguments."""
    composer = FFmpegVideoComposer(ffmpeg_bin="ffmpeg")
    img_path = str(tmp_path / "scene.png")
    audio_path = str(tmp_path / "audio.wav")
    out_path = str(tmp_path / "clip.mp4")

    # Create dummy files
    open(img_path, "w").close()
    open(audio_path, "w").close()

    mock_proc = MagicMock()
    mock_proc.returncode = 0
    mock_proc.communicate = AsyncMock(return_value=(b"", b""))

    with patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec:
        result = await composer.create_scene_clip(
            image_path=img_path,
            audio_path=audio_path,
            output_path=out_path,
            overlay_text="REVOLUTIONARY ARCHITECTURE",
        )
        assert result == out_path
        mock_exec.assert_called_once()
        args = mock_exec.call_args[0]
        assert "ffmpeg" in args
        assert "-loop" in args
        assert "-shortest" in args


@pytest.mark.asyncio
async def test_ffmpeg_compose_video_mocked(tmp_path):
    """Verify compose_video concatenates scene clips into final MP4."""
    composer = FFmpegVideoComposer(ffmpeg_bin="ffmpeg")
    clip1 = str(tmp_path / "clip1.mp4")
    clip2 = str(tmp_path / "clip2.mp4")
    final_out = str(tmp_path / "final.mp4")

    open(clip1, "w").close()
    open(clip2, "w").close()

    mock_proc = MagicMock()
    mock_proc.returncode = 0
    mock_proc.communicate = AsyncMock(return_value=(b"", b""))

    with patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec:
        result = await composer.compose_video(
            part1_assets=[{"clip_path": clip1}],
            part2_assets=[{"clip_path": clip2}],
            background_music_path=None,
            output_path=final_out,
        )
        assert result == final_out
        mock_exec.assert_called_once()
        args = mock_exec.call_args[0]
        assert "concat" in args
