"""Abstract Base Classes (ABCs) defining the Provider Pattern for media generation.

These interfaces decouple the core orchestration pipeline from concrete third-party or local providers:
- BaseVisualProvider: Text-to-Video / Generative Image synthesis (Imagen 3 / Veo 2 / Flux / Runway)
- BaseTTSProvider: Text-to-Speech synthesis (Edge-TTS, Coqui XTTS-v2, ElevenLabs)
- BaseLipSyncProvider: Audio-driven talking avatar lip-synchronization (Wav2Lip, SadTalker, LivePortrait)
- BaseVideoComposer: Video track layering, kinetic text rendering, audio mixing, and FFmpeg concatenation
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class BaseVisualProvider(ABC):
    """Abstract interface for generative visual asset production."""

    @abstractmethod
    async def generate_scene_asset(
        self,
        prompt: str,
        duration_sec: float,
        output_path: str,
        aspect_ratio: str = "16:9",
        options: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Generate a visual asset (video clip or high-res frame) from a text prompt.
        
        Args:
            prompt: Text prompt describing the cinematic visual scene.
            duration_sec: Desired clip duration in seconds.
            output_path: Destination file path for rendered asset.
            aspect_ratio: Video aspect ratio ('16:9', '9:16', '1:1').
            options: Optional provider-specific settings.

        Returns:
            Path to the generated visual file.
        """
        pass


class BaseTTSProvider(ABC):
    """Abstract interface for speech synthesis (Text-to-Speech)."""

    @abstractmethod
    async def synthesize_speech(
        self,
        text: str,
        output_path: str,
        voice: Optional[str] = None,
        language: str = "en",
        options: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Convert script text into high-fidelity speech audio.
        
        Args:
            text: Script narration or dialogue.
            output_path: Target audio file path (.wav or .mp3).
            voice: Voice identifier or preset name.
            language: Target language ISO code.
            options: Optional speech parameters (speed, pitch, emotion).

        Returns:
            Path to the synthesized audio file.
        """
        pass


class BaseLipSyncProvider(ABC):
    """Abstract interface for audio-driven talking avatar lip synchronization."""

    @abstractmethod
    async def generate_lipsync(
        self,
        face_source_path: str,
        audio_path: str,
        output_path: str,
        options: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Synchronize an avatar face or presenter video to an audio speech track.
        
        Args:
            face_source_path: Path to presenter portrait image or idle looping video.
            audio_path: Path to the synthesized speech audio file.
            output_path: Destination path for the synced talking avatar video.
            options: Model-specific arguments (e.g. bounding box padding, face enhancer).

        Returns:
            Path to the synchronized avatar video file.
        """
        pass


class BaseVideoComposer(ABC):
    """Abstract interface for multi-track video composition and final rendering (FFmpeg)."""

    @abstractmethod
    async def compose_video(
        self,
        part1_assets: List[Dict[str, Any]],
        part2_assets: List[Dict[str, Any]],
        background_music_path: Optional[str],
        output_path: str,
        resolution: str = "1920x1080",
        fps: int = 30,
    ) -> str:
        """Assemble Part 1 visual showcase and Part 2 avatar presentation into a final video.
        
        Args:
            part1_assets: List of dicts with video clips, overlay texts, and audio stems.
            part2_assets: List of dicts with lip-synced avatar clips and subtitles.
            background_music_path: Optional ambient background audio path.
            output_path: Final rendered .mp4 file destination.
            resolution: Target video resolution.
            fps: Video frames per second.

        Returns:
            Path to the finalized rendered video file.
        """
        pass
