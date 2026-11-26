"""Pydantic schemas representing the structured video storyboard.

Divides promo video into two distinct sections:
Part 1 (0% - 50%): Dynamic Visuals & Kinetic Typography Showcase
Part 2 (50% - 100%): Talking Avatar Presenter with Lip-Sync
"""

from typing import List, Literal
from pydantic import BaseModel, Field, model_validator


class SceneVisual(BaseModel):
    """Part 1 Scene: Generative visual background with kinetic typography overlay."""

    scene_id: int = Field(..., description="Sequential index of the visual scene (1-based)")
    visual_prompt: str = Field(
        ...,
        description="High-detail prompt optimized for video generation (Imagen 3 / Veo 2 / Runway / Flux)",
    )
    overlay_text: str = Field(
        ...,
        description="Punchy, high-impact kinetic typography text overlay (3-6 words)",
    )
    narration_text: str = Field(
        ...,
        description="Voice narration script spoken during this scene",
    )
    duration_sec: float = Field(
        ...,
        ge=2.0,
        le=20.0,
        description="Duration of the visual scene in seconds",
    )


class SceneAvatar(BaseModel):
    """Part 2 Scene: Talking Avatar presenter delivering deep dive pitch with lip-sync."""

    scene_id: int = Field(..., description="Sequential index of the avatar scene (1-based)")
    avatar_script: str = Field(
        ...,
        description="Conversational, engaging presenter script optimized for natural speech and lip-sync",
    )
    subtitle_text: str = Field(
        ...,
        description="Accompanying clean subtitle/caption text",
    )
    camera_framing: Literal["close_up", "medium_close_up", "medium_shot", "wide_angle"] = Field(
        default="medium_close_up",
        description="Camera shot framing for avatar composition",
    )
    duration_sec: float = Field(
        ...,
        ge=3.0,
        le=30.0,
        description="Duration of the avatar speech segment in seconds",
    )


class VideoStoryboard(BaseModel):
    """Complete 2-part video storyboard structured for automated rendering."""

    repo_name: str = Field(..., description="Full repository identifier, e.g. 'owner/repo'")
    title: str = Field(..., description="Catchy, high-converting video title")
    hook: str = Field(..., description="First 3-second hook statement to capture developer attention")
    target_duration_sec: float = Field(default=60.0, description="Total target duration in seconds")
    language: str = Field(default="en", description="Target language code (e.g. 'en', 'es', 'de')")

    # Part 1: 0% - 50%
    part1_visual_showcase: List[SceneVisual] = Field(
        ...,
        min_length=2,
        max_length=6,
        description="Part 1 scenes showcasing repo architecture, features, and kinetic text overlays",
    )

    # Part 2: 50% - 100%
    part2_avatar_presentation: List[SceneAvatar] = Field(
        ...,
        min_length=1,
        max_length=5,
        description="Part 2 scenes featuring the talking avatar presenter delivering the developer pitch",
    )

    @property
    def part1_total_duration(self) -> float:
        """Calculate total duration of Part 1 visual showcase scenes."""
        return sum(scene.duration_sec for scene in self.part1_visual_showcase)

    @property
    def part2_total_duration(self) -> float:
        """Calculate total duration of Part 2 avatar scenes."""
        return sum(scene.duration_sec for scene in self.part2_avatar_presentation)

    @property
    def total_calculated_duration(self) -> float:
        """Calculate sum of all scene durations across both parts."""
        return round(self.part1_total_duration + self.part2_total_duration, 2)
