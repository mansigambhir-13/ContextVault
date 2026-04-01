"""LLM caller utility — routes requests through Groq API."""

import httpx
import json
import os
import re

from dotenv import load_dotenv

# Load .env from config/
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "config", ".env"))

GROQ_API_BASE = "https://api.groq.com/openai/v1/chat/completions"


def call_llm(
    system: str,
    user: str,
    model: str = "llama-3.3-70b-versatile",
    json_response: bool = True,
) -> dict | str:
    """Call an LLM via Groq API.

    Args:
        system: System prompt.
        user: User message.
        model: Groq model ID.
        json_response: If True, parse response as JSON.

    Returns:
        Parsed JSON dict if json_response=True, else raw string.
    """
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is required in config/.env")

    if json_response:
        system += "\n\nIMPORTANT: Respond ONLY with valid JSON. No markdown, no code fences, no extra text."

    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if json_response:
        body["response_format"] = {"type": "json_object"}

    response = httpx.post(
        GROQ_API_BASE,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=body,
        timeout=90,
    )
    response.raise_for_status()

    content = response.json()["choices"][0]["message"]["content"]

    if json_response:
        # Strip markdown code fences if present
        cleaned = re.sub(r"^```(?:json)?\s*\n?", "", content.strip())
        cleaned = re.sub(r"\n?```\s*$", "", cleaned)
        return json.loads(cleaned)
    return content
