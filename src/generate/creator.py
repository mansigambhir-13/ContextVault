"""Content creator — generates net-new posts with captions + image generation prompts."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.generate.retriever import ContextRetriever
from src.generate.llm import call_llm

SYSTEM_PROMPT = """You are a social media content creator and visual director for an AI/tech brand.

Given context about the brand voice, top-performing content patterns, recent
audience sentiment trends, and strategy learnings, generate a complete Instagram post
with both caption and a production-ready image generation prompt.

Respond in JSON with these fields:
{
  "caption": "The post caption with line breaks and hashtags",
  "image_prompt": "A detailed, specific prompt for an AI image generator (DALL-E / Stable Diffusion / Flux). Include: subject, composition, style, lighting, mood, color palette, camera angle, and any text overlays. Be very specific — this prompt will be copy-pasted directly into an image generator. 50-150 words.",
  "image_style_notes": "Brief notes: style (3D render, flat illustration, photograph, infographic, etc.), mood, what the image communicates at a glance",
  "negative_prompt": "What to avoid in the image (e.g. 'blurry, low quality, text errors, cluttered')",
  "suggested_format": "IMAGE or CAROUSEL or REEL — which format fits best and why",
  "suggested_time": "Optimal posting time (e.g. 'Tuesday 10am EST')",
  "content_pillar": "Which brand pillar this serves",
  "reasoning": "Why this caption + visual combination should perform well based on the data"
}

Rules:
- Match the brand voice exactly (professional, innovative, approachable)
- Caption and image must reinforce each other — they are one creative unit
- Leverage visual patterns from top performers (carousels, infographics, behind-the-scenes outperform stock graphics)
- Image prompt must be specific enough to generate a publish-ready visual on first try
- Include relevant hashtags in caption (max 15)
- Be original — synthesise new ideas from patterns, don't copy existing posts"""


class ContentCreator:
    """Generates net-new posts with captions + image prompts from vault-derived patterns."""

    def __init__(self):
        self.retriever = ContextRetriever()

    def create(self, content_pillar: str = None, topic_hint: str = None) -> dict:
        """Generate a new post with caption + image prompt.

        Returns:
            Dict with caption, image_prompt, image_style_notes, negative_prompt,
            suggested_format, suggested_time, content_pillar, reasoning.
        """
        query = "What content resonates best with our audience? What visual styles get the most engagement?"
        if content_pillar:
            query += f" Focus on: {content_pillar}"
        if topic_hint:
            query += f" Topic: {topic_hint}"

        context = self.retriever.get_content_context(query=query)

        user_msg = (
            f"## Context from the Vault\n{context}\n\n"
            f"Generate a new Instagram post with caption AND image generation prompt."
        )
        if content_pillar:
            user_msg += f"\nContent pillar: {content_pillar}"
        if topic_hint:
            user_msg += f"\nTopic: {topic_hint}"

        result = call_llm(system=SYSTEM_PROMPT, user=user_msg)
        return result

    def create_batch(self, count: int = 3, content_pillar: str = None) -> list[dict]:
        """Generate multiple post ideas."""
        return [self.create(content_pillar=content_pillar) for _ in range(count)]
