"""Formats retrieval context + brand voice into an LLM prompt.

Separated from the retriever so we can A/B test prompt formats
without touching retrieval logic.
"""

import json
import os
import sys

_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.join(_DIR, "..", "..")


def load_brand_voice(path: str = None) -> dict:
    """Load brand voice from JSON. Never from ChromaDB."""
    if path is None:
        path = os.path.join(_PROJECT_ROOT, "config", "yoga_brand_voice.json")
    with open(path) as f:
        return json.load(f)


def build_improvement_prompt(context: dict, brand_voice: dict = None) -> str:
    """Build a structured LLM prompt from retrieval context + brand voice.

    Args:
        context: Dict from ContextRetriever.get_improvement_context().
        brand_voice: Dict from load_brand_voice(). Loaded here if None.

    Returns:
        Prompt-ready string with all context sections.
    """
    if brand_voice is None:
        brand_voice = load_brand_voice()

    sections = []

    # ── 1. Target post (always first) ────────────────────────
    target = context.get("target_post", {})
    meta = target.get("metadata", {})
    perf = context.get("target_performance", {})

    target_lines = [
        f"## POST TO IMPROVE",
        f'Caption: "{target.get("caption", "")}"',
        f"Content type: {meta.get('content_type', 'unknown')}",
        f"Engagement rate: {meta.get('engagement_rate', 'unknown')}",
        f"Likes: {meta.get('likes', '?')} | "
        f"Comments: {meta.get('comments_count', '?')} "
        f"(sampled: {meta.get('comments_available', '?')}) | "
        f"Saves: {meta.get('saves', perf.get('saved', '?'))} | "
        f"Shares: {meta.get('shares', perf.get('shares', '?'))} | "
        f"Reach: {meta.get('reach', perf.get('reach', '?'))}",
    ]
    sections.append("\n".join(target_lines))

    # ── 2. Target post's comments ────────────────────────────
    comments = context.get("target_comments", [])
    if comments:
        lines = ["## AUDIENCE FEEDBACK ON THIS POST"]
        for c in comments:
            lines.append(f"  [{c['sentiment']}|{c.get('comment_type', '?')}] {c['text']}")
        sections.append("\n".join(lines))
    else:
        sections.append("## AUDIENCE FEEDBACK ON THIS POST\n  (No comments on this post)")

    # ── 3. Similar posts (Hop 2) — FULL captions ─────────────
    similar = context.get("similar_posts", [])
    if similar:
        lines = ["## SIMILAR POSTS (same topic, different performance levels)"]
        for p in similar:
            eng = p.get("engagement_rate", 0)
            marker = " ★ HIGH PERFORMER" if eng > 0.08 else ""
            lines.append(
                f"\n  [{p['content_type']}, engagement: {eng:.3f}]{marker}\n"
                f'  "{p["caption"]}"'
            )
        sections.append("\n".join(lines))

    # ── 4. Top performers (Hop 3) — FULL captions ────────────
    top = context.get("top_performers", [])
    if top:
        lines = ["## TOP PERFORMING POSTS (gold standard)"]
        for p in top:
            lines.append(
                f"\n  [{p['content_type']}, engagement: {p['engagement_rate']:.3f}]\n"
                f'  "{p["caption"]}"'
            )
        sections.append("\n".join(lines))

    # ── 5. Top performers' comments (Hop 3b) ─────────────────
    top_comments = context.get("top_performer_comments", {})
    if top_comments:
        lines = ["## WHAT THE AUDIENCE RESPONDS TO (comments on top posts)"]
        for pid, coms in top_comments.items():
            lines.append(f"\n  Post {pid}:")
            for c in coms:
                lines.append(f"    [{c['sentiment']}|{c.get('comment_type', '?')}] {c['text']}")
        sections.append("\n".join(lines))

    # ── 6. Learnings (Hop 4) ─────────────────────────────────
    learnings = context.get("learnings", [])
    if learnings:
        lines = ["## LEARNINGS FROM ANALYSIS & PREVIOUS CYCLES"]
        for l in learnings:
            supersedes = f" (supersedes: {l['supersedes']})" if l.get("supersedes") else ""
            lines.append(
                f"  [{l.get('cycle', '?')}|{l.get('learning_type', '?')}] "
                f"(confidence: {l.get('confidence', '?')}){supersedes}\n"
                f"  {l['insight']}"
            )
        sections.append("\n".join(lines))

    # ── 7. Previous generations (deduplication) ──────────────
    prev = context.get("previous_generations", [])
    if prev:
        lines = [
            "## PREVIOUS REWRITES (DO NOT REPEAT — generate something structurally different)"
        ]
        for g in prev:
            lines.append(
                f'\n  Cycle {g.get("cycle", "?")}, condition {g.get("condition", "?")}, '
                f'score {g.get("score", "?")}/10:\n'
                f'  "{g["caption"][:300]}{"..." if len(g["caption"]) > 300 else ""}"'
            )
        sections.append("\n".join(lines))

    # ── 8. Brand voice (always last, always full) ────────────
    bv_lines = ["## BRAND VOICE"]
    bv_lines.append(f"  Brand: {brand_voice.get('brand_name', 'Unknown')}")

    bv_lines.append("  Tone:")
    for key, desc in brand_voice.get("tone", {}).items():
        bv_lines.append(f"    - {key}: {desc}")

    bv_lines.append("  AVOID:")
    for item in brand_voice.get("avoid", []):
        bv_lines.append(f"    - {item}")

    audience = brand_voice.get("audience", {})
    if audience.get("pain_points"):
        bv_lines.append("  Audience pain points:")
        for pp in audience["pain_points"]:
            bv_lines.append(f"    - {pp}")

    if audience.get("what_makes_them_engage"):
        bv_lines.append("  What makes them engage:")
        for wm in audience["what_makes_them_engage"]:
            bv_lines.append(f"    - {wm}")

    if brand_voice.get("hashtag_strategy"):
        hs = brand_voice["hashtag_strategy"]
        bv_lines.append(f"  Hashtags: max {hs.get('max_per_post', 2)} per post. {hs.get('note', '')}")

    sections.append("\n".join(bv_lines))

    return "\n\n".join(sections)


def get_context_stats(context: dict) -> dict:
    """Compute B-CONTEXT-1 stats for a context package."""
    prompt = build_improvement_prompt(context)
    return {
        "total_chars": len(prompt),
        "total_tokens_approx": len(prompt) // 4,
        "hop2_results": len(context.get("similar_posts", [])),
        "hop2_high_performers": sum(
            1 for p in context.get("similar_posts", [])
            if p.get("engagement_rate", 0) > 0.08
        ),
        "hop3_results": len(context.get("top_performers", [])),
        "hop3b_posts_with_comments": len(context.get("top_performer_comments", {})),
        "hop4_learnings": len(context.get("learnings", [])),
        "hop6_previous_gens": len(context.get("previous_generations", [])),
        "target_has_comments": len(context.get("target_comments", [])) > 0,
        "sections_present": [
            s.split("\n")[0].replace("## ", "")
            for s in prompt.split("\n\n")
            if s.startswith("## ")
        ],
    }
