"""Embeds and stores Instagram data into ChromaDB collections."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from config.collections import get_client, init_collections


def _sanitize_metadata(metadata: dict) -> dict:
    """Ensure all metadata values are ChromaDB-safe types (str, int, float, bool).

    ChromaDB rejects None, lists, dicts, and other types in metadata.
    """
    clean = {}
    for key, val in metadata.items():
        if val is None:
            clean[key] = ""
        elif isinstance(val, (str, int, float, bool)):
            clean[key] = val
        elif isinstance(val, (list, dict)):
            # Flatten to JSON string — rare, but prevents crashes
            import json
            clean[key] = json.dumps(val)
        else:
            clean[key] = str(val)
    return clean


class VaultEmbedder:
    """Writes posts, comments, metrics, and learnings into the Context Vault."""

    def __init__(self):
        self.client = get_client()
        self.collections = init_collections(self.client)

    def store_post(self, post: dict):
        """Embed post caption and store with metadata."""
        caption = post.get("caption") or ""
        metadata = {
            "post_id": str(post["post_id"]),
            "engagement_rate": post.get("engagement_rate", 0.0),
            "likes": post.get("like_count", post.get("likes", 0)),
            "comments_count": post.get("comments_count", 0),
            "posted_at": post.get("posted_at", ""),
            "media_type": post.get("media_type", "IMAGE"),
        }
        # Pass through optional fields if present
        for key in ["content_type", "day_of_week", "post_time",
                     "saves", "shares", "reach", "comments_available"]:
            if key in post:
                metadata[key] = post[key]

        self.collections["post_history"].upsert(
            ids=[str(post["post_id"])],
            documents=[caption],
            metadatas=[_sanitize_metadata(metadata)],
        )

    def store_comment(self, comment: dict, sentiment: dict, post_id: str):
        """Embed comment text with sentiment metadata."""
        metadata = {
            "post_id": str(post_id),
            "sentiment_score": sentiment.get("score", 0.0),
            "sentiment_label": sentiment.get("label", "neutral"),
            "confidence": sentiment.get("confidence", 0.0),
            "commenter": comment.get("username", ""),
            "commented_at": comment.get("created_at", ""),
        }
        # Pass through comment_type if present (question, praise, objection)
        if "comment_type" in comment:
            metadata["comment_type"] = comment["comment_type"]

        self.collections["comment_feedback"].upsert(
            ids=[str(comment["comment_id"])],
            documents=[comment.get("text", "")],
            metadatas=[_sanitize_metadata(metadata)],
        )

    def store_performance(self, post_id: str, metrics: dict):
        """Store aggregated performance signals for a post."""
        if not metrics:
            return
        self.collections["performance_signals"].upsert(
            ids=[str(post_id)],
            documents=[f"Performance metrics for post {post_id}"],
            metadatas=[_sanitize_metadata({
                "post_id": str(post_id),
                "reach": metrics.get("reach", 0),
                "impressions": metrics.get("impressions", 0),
                "saved": metrics.get("saved", 0),
                "shares": metrics.get("shares", 0),
            })],
        )

    def store_brand_voice(self, doc_id: str, text: str, category: str, client_id: str = "neuraledge"):
        """Store a brand voice document (guideline, example, tone doc)."""
        self.collections["brand_voice"].upsert(
            ids=[doc_id],
            documents=[text],
            metadatas=[_sanitize_metadata({
                "client_id": client_id,
                "category": category,
            })],
        )

    def store_learning(self, learning: dict):
        """Store a strategy learning with structured metadata.

        Supports fields: learning_id, insight, cycle_id, type, confidence,
        created_at, applies_to, supersedes, evidence_n, post_id, condition,
        approved, what_worked, what_didnt.
        """
        metadata = {
            "cycle_id": learning.get("cycle_id", ""),
            "learning_type": learning.get("type", ""),
            "confidence": learning.get("confidence", 0.0),
            "created_at": learning.get("created_at", ""),
        }
        # Structured feedback fields (used by self-improvement loop)
        for key in ["applies_to", "supersedes", "evidence_n", "post_id",
                     "condition", "approved", "what_worked", "what_didnt"]:
            if key in learning:
                metadata[key] = learning[key]

        self.collections["strategy_learnings"].upsert(
            ids=[learning["learning_id"]],
            documents=[learning["insight"]],
            metadatas=[_sanitize_metadata(metadata)],
        )

    def store_generated_caption(self, post_id: str, cycle: int, condition: str,
                                 caption: str, score: int = 0):
        """Store a generated caption for deduplication in future cycles."""
        gen_id = f"gen_{post_id}_cycle{cycle}_{condition}"
        self.collections["generated_content"].upsert(
            ids=[gen_id],
            documents=[caption],
            metadatas=[_sanitize_metadata({
                "post_id": str(post_id),
                "cycle": cycle,
                "condition": condition,
                "score": score,
            })],
        )

    def get_collection_stats(self) -> dict:
        """Return document counts for all collections."""
        return {name: col.count() for name, col in self.collections.items()}
