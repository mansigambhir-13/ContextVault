"""Yoga caption improver — generates improved captions under multiple conditions.

Supports 5 benchmark conditions:
  A: zero_shot      — LLM + generic prompt only
  B: single_hop     — LLM + original post + metrics
  C: exemplars_only — LLM + top 3 post captions (no retrieval)
  D: human_curated  — LLM + hand-picked comparison + comments + brand voice
  E: context_1b     — LLM + full 5-hop retrieval + brand voice + learnings

Run: python3 -m src.generate.yoga_improver
"""

import json
import os
import sys
import time

_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.join(_DIR, "..", "..")
sys.path.insert(0, _PROJECT_ROOT)

from src.generate.llm import call_llm
from src.generate.retriever import ContextRetriever
from src.generate.context_builder import build_improvement_prompt, load_brand_voice

# ─── System prompts ─────────────────────────────────────────

SIMPLE_SYSTEM_PROMPT = """You are a social media writer for a yoga studio.

Rewrite the given Instagram caption to be more engaging.

Respond in JSON:
{
  "improved_caption": "The full improved caption text",
  "confidence_score": 7
}"""

YOGA_SYSTEM_PROMPT = """You are a social media strategist for Breakfree, an independent yoga studio in Delhi.

You are given context about an underperforming Instagram post: its caption,
metrics, audience comments, similar posts that performed better, the studio's
top-performing posts, brand voice guidelines, and any learnings from previous
improvement cycles.

## Your Tasks

1. ANALYSE: Why did this post underperform compared to the top performers? Give exactly 3
   specific, actionable bullet points. Reference specific elements of the best posts that
   this post is missing.

2. REWRITE: Create an improved caption. Rules:
   - Match the Breakfree voice (see BRAND VOICE section)
   - Lead with an emotional hook, story, or surprising reframe — NEVER with a CTA
   - Weave any CTA naturally into the last 1-2 lines
   - 0-2 hashtags maximum
   - Reference a specific pose, student detail, body part, or analogy
   - The caption must be STRUCTURALLY DIFFERENT from any listed under PREVIOUS REWRITES
   - Do NOT mention teachers, classes, offers, or schedules that aren't in the original post
   - Do NOT fabricate student testimonials or specific claims not supported by the data

3. NEW IDEA: Generate 1 completely new post idea that would resonate with this audience,
   inspired by patterns in the top performers but not copying them.

## Response Format (strict JSON)

{
  "analysis": ["specific point 1", "specific point 2", "specific point 3"],
  "improved_caption": "The full improved caption text",
  "changes_made": ["what changed and why, referencing specific best-post patterns"],
  "new_post_idea": {
    "caption": "Full new post caption",
    "content_type": "storytelling|transformation_story|engagement_hook|humor_motivation|etc",
    "suggested_time": "Day HH:MM"
  },
  "confidence_score": 7
}

Do NOT include a "predicted_engagement_rate" — you cannot calibrate this."""

# ─── Condition D: Human-curated comparisons ─────────────────

HUMAN_CURATED = {
    "020": {
        "comparison_id": "013",
        "reason": "Both try to drive engagement — 013 uses humor, 020 uses begging",
    },
    "010": {
        "comparison_id": "011",
        "reason": "Both reference physical objects (mat vs spine) — 011 wraps product in education",
    },
    "003": {
        "comparison_id": "019",
        "reason": "Both announce classes — 019 tells a story first",
    },
    # Cycle 2 targets
    "001": {
        "comparison_id": "013",
        "reason": "Both promote morning classes — 013 makes you laugh and tag friends",
    },
    "005": {
        "comparison_id": "004",
        "reason": "Both promote workshops — 004 tells a transformation story instead of listing features",
    },
    "012": {
        "comparison_id": "009",
        "reason": "Both try to drive signups — 009 reframes flexibility as ego work",
    },
    "016": {
        "comparison_id": "015",
        "reason": "Both promote programs — 015 centers a real person's story",
    },
}

# ─── Cycle 1 defaults ───────────────────────────────────────

CYCLE_1_POSTS = ["020", "010", "003"]
ALL_CONDITIONS = ["zero_shot", "single_hop", "exemplars_only", "human_curated", "context_1b"]


class YogaImprover:
    """Generates improved yoga captions under multiple benchmark conditions."""

    def __init__(self):
        self.retriever = ContextRetriever()
        self.brand_voice = load_brand_voice()
        self._posts_data = None

    def _load_posts(self):
        """Lazy-load all posts from JSON for conditions C/D."""
        if self._posts_data is None:
            path = os.path.join(_PROJECT_ROOT, "data", "yoga_posts.json")
            with open(path) as f:
                self._posts_data = {p["post_id"]: p for p in json.load(f)}
        return self._posts_data

    def improve(self, post_id: str, condition: str = "context_1b") -> dict:
        """Generate an improved caption under a specific condition.

        Args:
            post_id: Target post ID.
            condition: One of ALL_CONDITIONS.

        Returns:
            Dict with improved_caption + condition metadata + raw response.
        """
        posts = self._load_posts()
        target = posts.get(post_id)
        if not target:
            raise ValueError(f"Post {post_id} not found in yoga_posts.json")

        if condition == "zero_shot":
            result = self._zero_shot(target)
        elif condition == "single_hop":
            result = self._single_hop(target)
        elif condition == "exemplars_only":
            result = self._exemplars_only(target, posts)
        elif condition == "human_curated":
            result = self._human_curated(target, posts)
        elif condition == "context_1b":
            result = self._context_1b(post_id)
        else:
            raise ValueError(f"Unknown condition: {condition}")

        # Attach metadata
        result["post_id"] = post_id
        result["condition"] = condition
        result["target_caption"] = target["caption"]
        result["target_engagement"] = target["engagement_rate"]
        result["target_content_type"] = target["content_type"]

        return result

    def _call_and_parse(self, system: str, user: str) -> dict:
        """Call LLM and parse JSON response with error handling."""
        try:
            result = call_llm(system=system, user=user, json_response=True)
            if isinstance(result, dict):
                return result
            return {"improved_caption": str(result), "confidence_score": 5}
        except json.JSONDecodeError:
            # If JSON parse fails, try to get raw text
            raw = call_llm(system=system, user=user, json_response=False)
            return {"improved_caption": raw, "confidence_score": 3, "_parse_error": True}
        except Exception as e:
            return {"improved_caption": "", "confidence_score": 0, "_error": str(e)}

    def _zero_shot(self, target: dict) -> dict:
        """Condition A: Generic prompt + caption only."""
        user = f'Rewrite this yoga studio Instagram caption:\n\n"{target["caption"]}"'
        return self._call_and_parse(SIMPLE_SYSTEM_PROMPT, user)

    def _single_hop(self, target: dict) -> dict:
        """Condition B: Original post + metrics."""
        user = (
            f"This Instagram post underperformed (engagement rate: {target['engagement_rate']}).\n\n"
            f'Caption: "{target["caption"]}"\n'
            f"Likes: {target['likes']} | Comments: {target['comments_count']} | "
            f"Saves: {target['saves']} | Shares: {target['shares']} | Reach: {target['reach']}\n\n"
            f"Rewrite the caption to improve engagement."
        )
        return self._call_and_parse(SIMPLE_SYSTEM_PROMPT, user)

    def _exemplars_only(self, target: dict, posts: dict) -> dict:
        """Condition C: Top 3 post captions + target. No retrieval, no brand voice."""
        top3 = sorted(posts.values(), key=lambda p: -p["engagement_rate"])[:3]

        user = "Here are the top-performing Instagram posts from this yoga studio:\n\n"
        for p in top3:
            user += f'[engagement: {p["engagement_rate"]:.3f}]\n"{p["caption"]}"\n\n'
        user += (
            f"Now improve this underperforming post (engagement: {target['engagement_rate']}):\n"
            f'"{target["caption"]}"\n\n'
            f"Match the style and patterns of the top posts."
        )
        return self._call_and_parse(SIMPLE_SYSTEM_PROMPT, user)

    def _human_curated(self, target: dict, posts: dict) -> dict:
        """Condition D: Hand-picked comparison + its comments + brand voice."""
        curation = HUMAN_CURATED.get(target["post_id"])
        if not curation:
            # Fallback: use the overall #1 post as comparison
            comp = max(posts.values(), key=lambda p: p["engagement_rate"])
            reason = "Highest-performing post overall"
        else:
            comp = posts[curation["comparison_id"]]
            reason = curation["reason"]

        user = f"## POST TO IMPROVE\n"
        user += f'"{target["caption"]}"\n'
        user += f"Engagement: {target['engagement_rate']} | Likes: {target['likes']} | Reach: {target['reach']}\n\n"

        user += f"## BEST COMPARISON POST (engagement: {comp['engagement_rate']})\n"
        user += f"Why this comparison: {reason}\n"
        user += f'"{comp["caption"]}"\n\n'

        user += f"## COMMENTS ON THE COMPARISON POST\n"
        for c in comp["comments"][:8]:
            user += f"  [{c['sentiment']}|{c.get('comment_type', '?')}] {c['text']}\n"

        # Include brand voice for Condition D (makes it the true "best case")
        user += f"\n## BRAND VOICE\n"
        user += f"  Brand: {self.brand_voice['brand_name']}\n"
        user += f"  Tone:\n"
        for key, desc in self.brand_voice["tone"].items():
            user += f"    - {key}: {desc}\n"
        user += f"  AVOID:\n"
        for item in self.brand_voice["avoid"]:
            user += f"    - {item}\n"

        return self._call_and_parse(YOGA_SYSTEM_PROMPT, user)

    def _context_1b(self, post_id: str) -> dict:
        """Condition E: Full 5-hop retrieval + brand voice + learnings."""
        context = self.retriever.get_improvement_context(post_id)
        prompt = build_improvement_prompt(context, self.brand_voice)
        return self._call_and_parse(YOGA_SYSTEM_PROMPT, prompt)


def generate_cycle(
    cycle_num: int,
    post_ids: list[str] = None,
    conditions: list[str] = None,
    delay: float = 2.0,
) -> list[dict]:
    """Generate improved captions for multiple posts under multiple conditions.

    Args:
        cycle_num: Cycle number (1, 2, 3).
        post_ids: List of target post IDs. Defaults to CYCLE_1_POSTS.
        conditions: List of conditions to run. Defaults to ALL_CONDITIONS.
        delay: Seconds between API calls (rate limiting).

    Returns:
        List of generation result dicts.
    """
    if post_ids is None:
        post_ids = CYCLE_1_POSTS
    if conditions is None:
        conditions = ALL_CONDITIONS

    improver = YogaImprover()
    results = []
    total = len(post_ids) * len(conditions)

    print(f"\n{'='*60}")
    print(f"CYCLE {cycle_num} — Generating {total} captions")
    print(f"  Posts: {post_ids}")
    print(f"  Conditions: {conditions}")
    print(f"{'='*60}")

    # Import programmatic checks
    from src.benchmark.benchmark_spec import check_brand_alignment

    for i, post_id in enumerate(post_ids):
        for j, condition in enumerate(conditions):
            idx = i * len(conditions) + j + 1
            print(f"\n  [{idx}/{total}] Post {post_id} × {condition}...", end=" ", flush=True)

            result = improver.improve(post_id, condition)
            result["cycle"] = cycle_num

            # Run programmatic checks
            caption = result.get("improved_caption", "")
            if caption:
                result["brand_checks"] = check_brand_alignment(caption, improver.brand_voice)
                print(f"OK ({len(caption)} chars, "
                      f"hashtags={result['brand_checks']['hashtag_count']}, "
                      f"cta_ok={result['brand_checks']['cta_position_pass']})")
            else:
                print(f"EMPTY CAPTION — error: {result.get('_error', 'unknown')}")

            results.append(result)

            # Rate limit delay (skip after last call)
            if idx < total:
                time.sleep(delay)

    # Save results
    output_dir = os.path.join(_PROJECT_ROOT, "data", f"cycle_{cycle_num}")
    os.makedirs(output_dir, exist_ok=True)

    for r in results:
        filename = f"post_{r['post_id']}_{r['condition']}.json"
        filepath = os.path.join(output_dir, filename)
        with open(filepath, "w") as f:
            json.dump(r, f, indent=2, ensure_ascii=False)

    # Store Context-1b outputs in ChromaDB for deduplication
    from src.ingest.embedder import VaultEmbedder
    embedder = VaultEmbedder()
    for r in results:
        if r["condition"] == "context_1b" and r.get("improved_caption"):
            embedder.store_generated_caption(
                post_id=r["post_id"],
                cycle=cycle_num,
                condition=r["condition"],
                caption=r["improved_caption"],
                score=r.get("confidence_score", 0),
            )

    print(f"\n{'='*60}")
    print(f"CYCLE {cycle_num} COMPLETE")
    print(f"  Generated: {len(results)} captions")
    print(f"  Saved to: {output_dir}/")
    print(f"  Context-1b outputs stored in ChromaDB for deduplication")
    print(f"{'='*60}")

    _print_comparison(results)
    return results


def _print_comparison(results: list[dict]):
    """Print side-by-side comparison of conditions per post."""
    from itertools import groupby

    # Group by post_id
    sorted_results = sorted(results, key=lambda r: r["post_id"])
    for post_id, group in groupby(sorted_results, key=lambda r: r["post_id"]):
        group = list(group)
        target = group[0].get("target_caption", "")[:80]

        print(f"\n{'─'*60}")
        print(f"Post {post_id}: \"{target}...\"")
        print(f"Original engagement: {group[0].get('target_engagement', '?')}")
        print(f"{'─'*60}")

        for r in group:
            caption = r.get("improved_caption", "(empty)")
            preview = caption[:150].replace("\n", " ") + ("..." if len(caption) > 150 else "")
            checks = r.get("brand_checks", {})
            ht = checks.get("hashtag_count", "?")
            ln = checks.get("caption_length", "?")
            cta = "ok" if checks.get("cta_position_pass", True) else "BAD"

            print(f"\n  [{r['condition']}] (conf={r.get('confidence_score', '?')}, "
                  f"len={ln}, ht={ht}, cta={cta})")
            print(f"    {preview}")


if __name__ == "__main__":
    os.chdir(_PROJECT_ROOT)
    generate_cycle(cycle_num=1)
