"""Colab T4 GPU TTS Provider with automated local Edge-TTS fallback.

Communicates with the Google Colab T4 GPU worker over HTTPS (Cloudflare Tunnel)
for Coqui XTTS v2 voice cloning, with transparent fallback to local Edge-TTS.
"""

import logging
import os
from typing import Any, Dict, Optional
import httpx

from app.core.config import get_settings
from app.services.interfaces import BaseTTSProvider

logger = logging.getLogger("repocast.colab_tts")


class ColabTTSProvider(BaseTTSProvider):
    """Speech synthesis provider supporting Colab XTTS v2 with local Edge-TTS fallback."""

    def __init__(
        self,
        colab_worker_url: Optional[str] = None,
        worker_secret: Optional[str] = None,
    ):
        settings = get_settings()
        self.colab_worker_url = colab_worker_url or settings.COLAB_WORKER_URL
        self.worker_secret = worker_secret or settings.WORKER_SECRET

    async def synthesize_speech(
        self,
        text: str,
        output_path: str,
        voice: Optional[str] = None,
        language: str = "en",
        options: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Synthesize text into speech audio file (.wav or .mp3)."""
        options = options or {}
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        # 1. Try remote Colab T4 GPU Worker (Coqui XTTS v2)
        if self.colab_worker_url and self.worker_secret:
            try:
                colab_result = await self._synthesize_via_colab(
                    text=text,
                    output_path=output_path,
                    language=language,
                    speaker_wav_path=options.get("speaker_wav"),
                )
                if colab_result:
                    return colab_result
            except Exception as exc:
                logger.warning(
                    "Colab TTS failed (%s). Falling back to local Edge-TTS.",
                    str(exc),
                )

        # 2. Local Fallback: Edge-TTS
        return await self._synthesize_via_edge_tts(
            text=text,
            output_path=output_path,
            voice=voice,
            language=language,
        )

    async def _synthesize_via_colab(
        self,
        text: str,
        output_path: str,
        language: str,
        speaker_wav_path: Optional[str] = None,
    ) -> Optional[str]:
        """Dispatch speech synthesis request to Colab FastAPI worker."""
        worker_url = self.colab_worker_url.rstrip("/") + "/worker/tts"
        headers = {"X-Worker-Secret": self.worker_secret.strip()}
        data = {"text": text, "language": language}
        files = {}

        if speaker_wav_path and os.path.isfile(speaker_wav_path):
            files["speaker_wav"] = (
                os.path.basename(speaker_wav_path),
                open(speaker_wav_path, "rb"),
                "audio/wav",
            )

        try:
            logger.info("Dispatching TTS to Colab worker: %s...", worker_url)
            async with httpx.AsyncClient(timeout=45.0) as client:
                response = await client.post(worker_url, headers=headers, data=data, files=files)
                response.raise_for_status()

                with open(output_path, "wb") as f:
                    f.write(response.content)

                logger.info("Colab XTTS synthesized audio saved to: %s", output_path)
                return output_path
        finally:
            if "speaker_wav" in files:
                files["speaker_wav"][1].close()

    async def _synthesize_via_edge_tts(
        self,
        text: str,
        output_path: str,
        voice: Optional[str],
        language: str,
    ) -> str:
        """Synthesize speech using high-fidelity local Edge-TTS."""
        import edge_tts

        selected_voice = voice
        if not selected_voice:
            selected_voice = "tr-TR-AhmetNeural" if language == "tr" else "en-US-ChristopherNeural"

        logger.info("Synthesizing speech via Edge-TTS (Voice: %s): '%s'...", selected_voice, text[:50])
        communicate = edge_tts.Communicate(text, selected_voice)
        await communicate.save(output_path)
        logger.info("Edge-TTS audio saved to: %s", output_path)
        return output_path
