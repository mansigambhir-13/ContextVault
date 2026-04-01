"""Content improver — generates improved captions + image prompts for underperforming posts."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.generate.retriever import ContextRetriever
from src.generate.llm import call_llm

SYSTEM_PROMPT = """You are a social media strategist and visual director for an AI/tech brand.

Given context about an original post (its caption, performance metrics, comment
feedback with sentiment, and similar high-performing posts), generate:
1. An improved caption
2. A detailed image generation prompt to create a visual that perfectly matches the new caption

Respond in JSON with these fields:
{
  "improved_caption": "The improved post caption with line breaks",
  "image_prompt": "A detailed, specific prompt for an AI image generator (DALL-E / Stable Diffusion / Flux). Include: subject, composition, style, lighting, mood, color palette, camera angle, and any text overlays. Be very specific — this prompt will be copy-pasted directly into an image generator.",
  "image_style_notes": "Brief notes on the visual direction: what style (3D render, flat illustration, photograph, infographic, etc.), what mood, what the image should communicate at a glance",
  "changes_made": ["List of specific changes and why — for both caption AND visual"],
  "predicted_impact": "Brief prediction of how caption + new visual will perform better together",
  "hashtags": ["relevant", "hashtags"]
}

Rules:
- Maintain the brand voice (professional, innovative, approachable)
- Address specific negative feedback themes in BOTH caption and visual
- The image prompt must reinforce the caption's message — they should feel like one unit
- Borrow visual patterns from top-performing similar posts (carousels, infographics, behind-the-scenes photos tend to outperform)
- Image prompt should be 50-150 words, highly specific, ready to paste into Midjourney/DALL-E/Flux
- Keep hashtags under 15
- Don't be clickbaity or salesy"""


class ContentImprover:
    """Generates improved captions + matching image prompts for underperforming posts."""

    def __init__(self):
        self.retriever = ContextRetriever()

    def improve(self, post_id: str) -> dict:
        """Generate an improved version of a specific post with matching image prompt.

        Returns:
            Dict with improved_caption, image_prompt, image_style_notes,
            changes_made, predicted_impact, hashtags.
        """
        post_context = self.retriever.get_post_with_feedback(post_id)
        strategy_context = self.retriever.get_content_context(
            query="What makes our best-performing content successful? What visual styles get the most engagement?"
        )

        user_msg = (
            f"## Post to Improve\n{post_context}\n\n"
            f"## Strategy Context\n{strategy_context}\n\n"
            f"Generate an improved caption AND a matching image generation prompt."
        )

        result = call_llm(system=SYSTEM_PROMPT, user=user_msg)
        result["original_post_id"] = post_id
        return result
