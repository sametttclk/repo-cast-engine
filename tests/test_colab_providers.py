"""Unit tests for Colab TTS & LipSync providers (with mocked HTTP and local fallbacks)."""

import os
from unittest.mock import AsyncMock, patch
import httpx
import pytest

from app.services.providers.colab_lipsync_provider import ColabLipSyncProvider
from app.services.providers.colab_tts_provider import ColabTTSProvider


@pytest.mark.asyncio
async def test_colab_tts_provider_mocked_success(tmp_path):
    """Test ColabTTSProvider successfully saves audio from Colab worker response."""
    output_path = str(tmp_path / "speech.wav")
    provider = ColabTTSProvider(
        colab_worker_url="https://test-worker.trycloudflare.com",
        worker_secret="test_secret_123",
    )

    dummy_audio = b"RIFF....WAVEfmt ...."
    mock_response = httpx.Response(
        status_code=200,
        content=dummy_audio,
        request=httpx.Request("POST", "https://test-worker.trycloudflare.com/worker/tts"),
    )

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await provider.synthesize_speech(
            text="Hello developer world",
            output_path=output_path,
            language="en",
        )

        assert os.path.isfile(result)
        with open(result, "rb") as f:
            assert f.read() == dummy_audio


@pytest.mark.asyncio
async def test_colab_tts_fallback_to_edge_tts_on_error(tmp_path):
    """Test ColabTTSProvider gracefully falls back to local Edge-TTS when Colab worker fails."""
    output_path = str(tmp_path / "fallback_speech.wav")
    provider = ColabTTSProvider(
        colab_worker_url="https://unreachable-worker.trycloudflare.com",
        worker_secret="test_secret_123",
    )

    with patch.object(provider, "_synthesize_via_colab", side_effect=Exception("Connection refused")):
        with patch.object(provider, "_synthesize_via_edge_tts", new_callable=AsyncMock) as mock_edge:
            mock_edge.return_value = output_path
            result = await provider.synthesize_speech(
                text="Testing fallback",
                output_path=output_path,
                language="en",
            )
            assert result == output_path
            mock_edge.assert_called_once()


@pytest.mark.asyncio
async def test_colab_lipsync_provider_mocked_success(tmp_path):
    """Test ColabLipSyncProvider saves video bytes returned by Colab Wav2Lip worker."""
    face_path = str(tmp_path / "face.png")
    audio_path = str(tmp_path / "audio.wav")
    output_path = str(tmp_path / "lipsync.mp4")

    # Create dummy source files
    with open(face_path, "wb") as f:
        f.write(b"dummy_face_bytes")
    with open(audio_path, "wb") as f:
        f.write(b"dummy_audio_bytes")

    dummy_video = b"\x00\x00\x00\x18ftypmp42...."
    mock_response = httpx.Response(
        status_code=200,
        content=dummy_video,
        request=httpx.Request("POST", "https://test-worker.trycloudflare.com/worker/lipsync"),
    )

    provider = ColabLipSyncProvider(
        colab_worker_url="https://test-worker.trycloudflare.com",
        worker_secret="test_secret_123",
    )

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await provider.generate_lipsync(
            face_source_path=face_path,
            audio_path=audio_path,
            output_path=output_path,
        )

        assert os.path.isfile(result)
        with open(result, "rb") as f:
            assert f.read() == dummy_video
