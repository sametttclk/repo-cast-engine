"""Unit tests for storyboard models and AI scriptwriter."""

import pytest
from app.models.storyboard import SceneAvatar, SceneVisual, VideoStoryboard
from app.services.github_parser import RepoAnalysisResult
from app.services.scriptwriter import ScriptwriterService


def test_storyboard_pydantic_schema_and_duration_balance():
    """Verify VideoStoryboard schema validation and duration calculations."""
    storyboard = VideoStoryboard(
        repo_name="sametttclk/repo-cast-engine",
        title="RepoCast Engine: Automated Video Pipeline",
        hook="Turn any GitHub repository into a promo video in seconds.",
        target_duration_sec=60.0,
        language="en",
        part1_visual_showcase=[
            SceneVisual(
                scene_id=1,
                visual_prompt="Futuristic 3D architecture isometric view with glowing nodes.",
                overlay_text="INGEST REPOSITORY ARCHITECTURE",
                narration_text="RepoCast analyzes your repository structure in real time.",
                duration_sec=10.0,
            ),
            SceneVisual(
                scene_id=2,
                visual_prompt="Kinetic text typography animating into video timeline.",
                overlay_text="STRUCTURED AI STORYBOARD",
                narration_text="Gemini generates structured scenes ready for rendering.",
                duration_sec=10.0,
            ),
            SceneVisual(
                scene_id=3,
                visual_prompt="Split screen comparing text to video generation.",
                overlay_text="AUTOMATED MEDIA SYNTHESIS",
                narration_text="Combine visuals, text overlays, and voice seamlessly.",
                duration_sec=10.0,
            ),
        ],
        part2_avatar_presentation=[
            SceneAvatar(
                scene_id=1,
                avatar_script="Hey devs! RepoCast Engine turns code into captivating short-form videos automatically.",
                subtitle_text="RepoCast Engine turns code into captivating videos automatically.",
                camera_framing="medium_close_up",
                duration_sec=15.0,
            ),
            SceneAvatar(
                scene_id=2,
                avatar_script="Get started with our API or docker container today. Star the repository on GitHub!",
                subtitle_text="Get started today. Star the repository on GitHub!",
                camera_framing="close_up",
                duration_sec=15.0,
            ),
        ],
    )

    assert storyboard.part1_total_duration == 30.0
    assert storyboard.part2_total_duration == 30.0
    assert storyboard.total_calculated_duration == 60.0
    assert len(storyboard.part1_visual_showcase) == 3
    assert len(storyboard.part2_avatar_presentation) == 2


def test_scriptwriter_fallback_generation():
    """Verify deterministic fallback storyboard produces valid 50/50 split."""
    analysis = RepoAnalysisResult(
        owner="sametttclk",
        repo="repo-cast-engine",
        full_name="sametttclk/repo-cast-engine",
        description="Automated video pipeline engine",
        primary_language="Python",
        topics=["ai", "video", "fastapi"],
        stars_count=100,
        forks_count=20,
        default_branch="main",
        readme_raw="# RepoCast\nAutomated promo video generator.",
        architectural_highlights="Automated promo video generator using FastAPI and Gemini.",
        tech_stack_detected=["Python", "FastAPI"],
    )

    service = ScriptwriterService(api_key=None)
    storyboard = service._generate_fallback_storyboard(analysis, target_duration_sec=60, language="en")

    assert storyboard.repo_name == "sametttclk/repo-cast-engine"
    assert len(storyboard.part1_visual_showcase) >= 3
    assert len(storyboard.part2_avatar_presentation) >= 2
    assert abs(storyboard.part1_total_duration - storyboard.part2_total_duration) <= 2.0
