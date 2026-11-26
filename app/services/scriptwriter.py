"""AI Scriptwriting and Storyboarding service using Google Gemini API (`google-genai` SDK).

Generates a structured, production-ready 2-part video storyboard adhering to:
- Part 1 (0% - 50% Duration): Visual & Kinetic Text Showcase (3-4 scenes)
- Part 2 (50% - 100% Duration): Talking Avatar Presenter Pitch (2-3 scenes)
"""

import json
import logging
from typing import Optional
from google import genai
from google.genai import types

from app.core.config import get_settings
from app.core.security import KeyManager
from app.models.storyboard import SceneAvatar, SceneVisual, VideoStoryboard
from app.services.github_parser import RepoAnalysisResult

logger = logging.getLogger("repocast.scriptwriter")


class ScriptwriterError(Exception):
    """Exception raised during storyboard generation."""
    pass


STORYBOARD_SYSTEM_PROMPT = """You are an elite developer evangelist and AI video director.
Your objective is to convert a GitHub repository's architecture and features into a high-impact, virally engaging promo video storyboard.

The video is strictly partitioned into TWO equal halves (50% duration each):

PART 1: VISUAL & KINETIC TEXT SHOWCASE (0% to 50% of total duration)
- Contains 3 to 4 scenes.
- Each scene has:
  * `visual_prompt`: Detailed cinematic visual prompt suitable for generative video models (Imagen 3 / Veo 2 / Runway / Flux). Describe 3D isometric pipelines, glowing nodes, high-tech server racks, terminal code streams, and futuristic abstract computing concepts. Avoid human faces in Part 1.
  * `overlay_text`: Punchy, high-impact kinetic typography text overlay (3-6 words, uppercase style).
  * `narration_text`: Exciting voiceover narration introducing the problem, the tech, and the solution.
  * `duration_sec`: Scene duration in seconds.

PART 2: TALKING AVATAR PRESENTER (50% to 100% of total duration)
- Contains 2 to 3 scenes.
- Each scene has:
  * `avatar_script`: Conversational, developer-to-developer pitch spoken by an on-screen AI presenter. Written specifically for natural cadence and expressive lip-sync. Highlight real-world use cases, ease of adoption, and call to action to star the repo.
  * `subtitle_text`: Crisp, synchronized subtitles for the avatar speech.
  * `camera_framing`: One of: "close_up", "medium_close_up", "medium_shot", "wide_angle".
  * `duration_sec`: Scene duration in seconds.

The total sum of durations of all scenes must closely match the requested `target_duration_sec`.
"""


class ScriptwriterService:
    """Service to create structured video storyboards via Google Gemini API."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        settings = get_settings()
        self.api_key = api_key or settings.GEMINI_API_KEY
        self.model = model or settings.GEMINI_MODEL

    async def generate_storyboard(
        self,
        analysis: RepoAnalysisResult,
        target_duration_sec: int = 60,
        language: str = "en",
    ) -> VideoStoryboard:
        """Generate a complete 2-part video storyboard from repository analysis."""
        if not self.api_key:
            logger.warning("No Gemini API Key provided. Returning deterministic mock storyboard.")
            return self._generate_fallback_storyboard(analysis, target_duration_sec, language)

        masked_key = KeyManager.mask_secret(self.api_key)
        logger.info("Generating storyboard using Gemini model '%s' (Key: %s)", self.model, masked_key)

        prompt = f"""Generate a structured video storyboard for the following repository:
Repository: {analysis.full_name}
Description: {analysis.description or 'No description'}
Primary Language: {analysis.primary_language or 'Not specified'}
Tech Stack: {', '.join(analysis.tech_stack_detected) if analysis.tech_stack_detected else 'General Software'}
Target Total Duration: {target_duration_sec} seconds (Part 1: ~{target_duration_sec / 2}s, Part 2: ~{target_duration_sec / 2}s)
Language: {language}

README & Architectural Highlights:
{analysis.architectural_highlights}
"""

        try:
            client = genai.Client(api_key=self.api_key)
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=STORYBOARD_SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=VideoStoryboard,
                    temperature=0.7,
                ),
            )

            if not response.text:
                raise ScriptwriterError("Gemini returned empty response text.")

            data = json.loads(response.text)
            storyboard = VideoStoryboard(**data)
            logger.info(
                "Storyboard generated successfully: '%s' (%s scenes total, duration: %s s)",
                storyboard.title,
                len(storyboard.part1_visual_showcase) + len(storyboard.part2_avatar_presentation),
                storyboard.total_calculated_duration,
            )
            return storyboard

        except Exception as exc:
            logger.error("Failed to generate storyboard via Gemini API: %s", str(exc))
            raise ScriptwriterError(f"Gemini API storyboarding failed: {str(exc)}") from exc

    def _generate_fallback_storyboard(
        self,
        analysis: RepoAnalysisResult,
        target_duration_sec: int = 60,
        language: str = "en",
    ) -> VideoStoryboard:
        """Deterministic fallback storyboard for testing and offline environments."""
        half_dur = target_duration_sec / 2.0
        part1_scene_dur = round(half_dur / 3.0, 1)
        part2_scene_dur = round(half_dur / 2.0, 1)

        repo_name = analysis.full_name
        clean_name = analysis.repo.replace("-", " ").title()
        tech = analysis.primary_language or "Modern Code"

        part1_scenes = [
            SceneVisual(
                scene_id=1,
                visual_prompt="Cinematic dark-mode 3D visualization of distributed network nodes glowing in neon cyan and purple, rapid code stream particles.",
                overlay_text=f"INTRODUCING {clean_name.upper()}",
                narration_text=f"Say goodbye to complex workflows. Meet {clean_name}, the ultimate open-source solution.",
                duration_sec=part1_scene_dur,
            ),
            SceneVisual(
                scene_id=2,
                visual_prompt="Close up 3D render of an ultra-fast modular pipeline with data packets flowing synchronously through glowing glass microchips.",
                overlay_text=f"POWERED BY {tech.upper()}",
                narration_text=f"Built with {tech} and engineered for blazing performance, modularity, and rock-solid scalability.",
                duration_sec=part1_scene_dur,
            ),
            SceneVisual(
                scene_id=3,
                visual_prompt="Dynamic isometric perspective of an automated CI/CD engine deploying microservices into a futuristic cloud galaxy.",
                overlay_text="INSTANT DEVELOPER AGILITY",
                narration_text="Deploy in seconds with a lightweight architecture that respects your workflow.",
                duration_sec=round(half_dur - (part1_scene_dur * 2), 1),
            ),
        ]

        part2_scenes = [
            SceneAvatar(
                scene_id=1,
                avatar_script=f"Hey developers! If you have been looking for an automated way to master your pipeline, {clean_name} is built exactly for you. Its clean architecture gives you complete control.",
                subtitle_text=f"Hey developers! If you need an automated pipeline, {clean_name} is built for you.",
                camera_framing="medium_close_up",
                duration_sec=part2_scene_dur,
            ),
            SceneAvatar(
                scene_id=2,
                avatar_script=f"Everything is 100% open-source on GitHub. Check out the repository, run the quickstart in two minutes, and drop a star if you love clean code!",
                subtitle_text="100% open-source on GitHub. Try the quickstart and star the repository!",
                camera_framing="close_up",
                duration_sec=round(half_dur - part2_scene_dur, 1),
            ),
        ]

        return VideoStoryboard(
            repo_name=repo_name,
            title=f"Discover {clean_name}: Next-Gen Architecture",
            hook=f"Tired of outdated tooling? Here is {clean_name} in 60 seconds.",
            target_duration_sec=float(target_duration_sec),
            language=language,
            part1_visual_showcase=part1_scenes,
            part2_avatar_presentation=part2_scenes,
        )
