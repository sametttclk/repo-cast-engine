"""Unit tests for HybridVisualProvider and Pillow architectural card generation."""

import os
from PIL import Image
import pytest

from app.services.providers.visual_provider import HybridVisualProvider


@pytest.mark.asyncio
async def test_hybrid_visual_provider_fallback_card(tmp_path):
    """Verify fallback renderer outputs valid 1920x1080 PNG image with correct dimensions."""
    output_path = str(tmp_path / "test_scene_1.png")
    provider = HybridVisualProvider(gemini_api_key=None)

    rendered_path = await provider.generate_scene_asset(
        prompt="Cinematic 3D isometric architecture nodes glowing in cyan and purple",
        duration_sec=10.0,
        output_path=output_path,
        options={
            "overlay_text": "FAST DISPERSION PIPELINE",
            "scene_id": 1,
            "tech_stack": ["FastAPI", "Python", "Docker"],
            "repo_name": "repo-cast-engine",
        },
    )

    assert os.path.isfile(rendered_path)
    assert rendered_path == output_path

    # Verify image dimensions
    with Image.open(rendered_path) as img:
        assert img.size == (1920, 1080)
        assert img.format == "PNG"
