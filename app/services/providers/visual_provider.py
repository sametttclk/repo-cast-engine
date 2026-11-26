"""Hybrid Visual Provider generating 1080p scene visual assets.

Supports:
1. Google Gemini Imagen API (via `google-genai` SDK) when API key and quota allow.
2. Deterministic 1920x1080 architectural card renderer using Pillow (PIL) as high-reliability fallback.
"""

import logging
import os
from typing import Any, Dict, List, Optional
from PIL import Image, ImageDraw, ImageFont

from app.core.config import get_settings
from app.services.interfaces import BaseVisualProvider

logger = logging.getLogger("repocast.visual_provider")


class HybridVisualProvider(BaseVisualProvider):
    """Generates high-definition visual frames for Part 1 video scenes."""

    def __init__(self, gemini_api_key: Optional[str] = None):
        self.settings = get_settings()
        self.api_key = gemini_api_key or self.settings.GEMINI_API_KEY

    async def generate_scene_asset(
        self,
        prompt: str,
        duration_sec: float,
        output_path: str,
        aspect_ratio: str = "16:9",
        options: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Generate a 1920x1080 visual asset file for a video scene."""
        options = options or {}
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        # Attempt Imagen API if available
        if self.api_key:
            try:
                from google import genai
                client = genai.Client(api_key=self.api_key)
                logger.info("Attempting Imagen visual generation for prompt: %s...", prompt[:60])
                result = client.models.generate_images(
                    model="imagen-3.0-generate-002",
                    prompt=prompt,
                    config=dict(
                        number_of_images=1,
                        output_mime_type="image/png",
                        aspect_ratio="16:9",
                    ),
                )
                if result.generated_images and result.generated_images[0].image:
                    image_bytes = result.generated_images[0].image.image_bytes
                    with open(output_path, "wb") as f:
                        f.write(image_bytes)
                    logger.info("Generated Imagen visual asset saved to: %s", output_path)
                    return output_path
            except Exception as exc:
                logger.warning("Imagen generation unavailable or quota exceeded: %s. Using Pillow fallback.", str(exc))

        # Fallback: High-resolution dark-slate architectural card
        return self.render_fallback_card(
            prompt=prompt,
            overlay_text=options.get("overlay_text", "REPO ARCHITECTURE"),
            scene_id=options.get("scene_id", 1),
            tech_stack=options.get("tech_stack", []),
            repo_name=options.get("repo_name", "Open Source Architecture"),
            output_path=output_path,
        )

    @classmethod
    def render_fallback_card(
        cls,
        prompt: str,
        overlay_text: str,
        scene_id: int,
        tech_stack: List[str],
        repo_name: str,
        output_path: str,
        width: int = 1920,
        height: int = 1080,
    ) -> str:
        """Render a sleek, cinematic 1920x1080 technical card with cybernetic accents."""
        # Create base canvas with deep slate gradient
        image = Image.new("RGB", (width, height), (15, 23, 42))  # #0f172a
        draw = ImageDraw.Draw(image)

        # Gradient glow circles in corners and center
        for r in range(450, 0, -5):
            alpha_ratio = (1 - r / 450)
            # Center subtle cyan radial glow
            c_cyan = (
                15 + int(20 * alpha_ratio),
                23 + int(50 * alpha_ratio),
                42 + int(90 * alpha_ratio),
            )
            draw.ellipse([width // 2 - r, height // 2 - r, width // 2 + r, height // 2 + r], fill=c_cyan)

        # Top-right purple accent glow
        for r in range(300, 0, -6):
            alpha_ratio = (1 - r / 300)
            c_purple = (
                15 + int(50 * alpha_ratio),
                23 + int(20 * alpha_ratio),
                42 + int(70 * alpha_ratio),
            )
            draw.ellipse([width - 200 - r, 200 - r, width - 200 + r, 200 + r], fill=c_purple)

        # Draw tech grid lines in background
        grid_color = (30, 41, 59)
        for x in range(0, width, 80):
            draw.line([(x, 0), (x, height)], fill=grid_color, width=1)
        for y in range(0, height, 80):
            draw.line([(0, y), (width, y)], fill=grid_color, width=1)

        # Draw high-tech glass card panel in center
        card_margin_x = 180
        card_margin_y = 140
        card_rect = [card_margin_x, card_margin_y, width - card_margin_x, height - card_margin_y]

        # Inner dark panel with neon border
        draw.rectangle(card_rect, fill=(24, 33, 56), outline=(56, 189, 248), width=3)

        # Top header banner
        draw.rectangle([card_margin_x, card_margin_y, width - card_margin_x, card_margin_y + 80], fill=(30, 41, 69))
        
        # Pill status indicator
        draw.ellipse([card_margin_x + 35, card_margin_y + 32, card_margin_x + 55, card_margin_y + 52], fill=(52, 211, 153))
        
        # Top title text
        header_text = f"REPO-CAST ARCHITECTURE ENGINE // SCENE 0{scene_id} // {repo_name.upper()}"
        draw.text((card_margin_x + 70, card_margin_y + 28), header_text, fill=(203, 213, 225))

        # Main Kinetic Typography Overlay (Big & Bold)
        big_text = overlay_text.upper()
        # Draw shadow
        draw.text((width // 2 - 350 + 4, height // 2 - 100 + 4), big_text[:32], fill=(10, 15, 30))
        # Draw text
        draw.text((width // 2 - 350, height // 2 - 100), big_text[:32], fill=(248, 250, 252))

        # Sub-prompt excerpt / Architecture description
        prompt_snippet = (prompt[:140] + "...") if len(prompt) > 140 else prompt
        draw.text((card_margin_x + 80, height // 2 + 60), f"SPEC: {prompt_snippet}", fill=(148, 163, 184))

        # Tech stack badges on bottom of card
        if tech_stack:
            badge_x = card_margin_x + 80
            badge_y = height - card_margin_y - 90
            draw.text((badge_x, badge_y - 30), "DETECTED ARCHITECTURE STACK:", fill=(100, 116, 139))
            for tech in tech_stack[:5]:
                tech_label = f"[{tech}]"
                draw.text((badge_x, badge_y), tech_label, fill=(56, 189, 248))
                badge_x += len(tech_label) * 16 + 25

        # Decorative bottom status bar
        draw.line(
            [(card_margin_x + 40, height - card_margin_y - 20), (width - card_margin_x - 40, height - card_margin_y - 20)],
            fill=(56, 189, 248),
            width=2,
        )

        image.save(output_path, "PNG")
        logger.info("Rendered high-res fallback architectural card to: %s", output_path)
        return output_path
