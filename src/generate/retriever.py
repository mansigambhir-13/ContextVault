"""Multi-hop context retrieval from the ChromaDB Context Vault."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from config.collections import get_client

# All collection names including generated_content
_ALL_COLLECTIONS = [
    "brand_voice", "post_history", "comment_feedback",
    "performance_signals", "strategy_learnings", "generated_content",
]


class ContextRetriever:
    """Retrieves and ranks relevant context from multiple ChromaDB collections.

    Designed as a drop-in replaceable layer — when Context-1's agent harness
    ships, swap this class for Context1Retriever with the same interface.
    """

    def __init__(self):
        self.client = get_client()
        self.collections = {}
        for name in _ALL_COLLECTIONS:
            try:
                self.collections[name] = self.client.get_collection(name)
            except Exception:
                pass  # Collection may not exist yet

    def get_content_context(self, query: str, post_id: str = None) -> str:
        """Retrieve relevant context for content generation.

        Args:
            query: The content generation query/intent.
            post_id: Optional — focus context on a specific post.

        Returns:
            A prompt-ready string with ranked context sections.
        """
        context = {}

        # Brand voice (always included)
        if self.collections["brand_voice"].count() > 0:
            context["brand_voice"] = self.collections["brand_voice"].query(
                query_texts=[query], n_results=3,
            )

        # Similar high-performing posts
        if self.collections["post_history"].count() > 0:
            try:
                context["top_posts"] = self.collections["post_history"].query(
                    query_texts=[query],
                    n_results=5,
                    where={"engagement_rate": {"$gt": 0.04}},
                )
            except Exception:
                # Fallback without engagement filter
                context["top_posts"] = self.collections["post_history"].query(
                    query_texts=[query], n_results=5,
                )

        # Recent learnings
        if self.collections["strategy_learnings"].count() > 0:
            context["learnings"] = self.collections["strategy_learnings"].query(
                query_texts=[query], n_results=5,
            )

        # Post-specific feedback
        if post_id and self.collections["comment_feedback"].count() > 0:
            try:
                context["post_feedback"] = self.collections["comment_feedback"].query(
                    query_texts=[query],
                    where={"post_id": str(post_id)},
                    n_results=20,
                )
            except Exception:
                pass

        return self._format_context(context)

    def get_post_with_feedback(self, post_id: str) -> str:
        """Retrieve a specific post and all its comment feedback."""
        context = {}

        # The post itself
        try:
            post = self.collections["post_history"].get(
                ids=[str(post_id)], include=["documents", "metadatas"],
            )
            if post["documents"]:
                context["original_post"] = {
                    "documents": [post["documents"]],
                    "metadatas": [post["metadatas"]],
                }
        except Exception:
            pass

        # All comments for this post
        if self.collections["comment_feedback"].count() > 0:
            try:
                context["comments"] = self.collections["comment_feedback"].query(
                    query_texts=["feedback and comments"],
                    where={"post_id": str(post_id)},
                    n_results=50,
                )
            except Exception:
                pass

        # Performance data
        try:
            perf = self.collections["performance_signals"].get(
                ids=[str(post_id)], include=["metadatas"],
            )
            if perf["metadatas"]:
                context["performance"] = {
                    "documents": [["Performance metrics"]],
                    "metadatas": [perf["metadatas"]],
                }
        except Exception:
            pass

        return self._format_context(context)

    def get_improvement_context(self, post_id: str) -> dict:
        """Full multi-hop context package for improving a specific post.

        5-hop retrieval chain:
          Hop 1: Target post + its comments + performance metrics
          Hop 2: Semantically similar posts (all 5, with engagement annotations)
          Hop 3: Top 3 performers overall (deduplicated against Hop 2)
          Hop 3b: Comments from top performers (shows WHAT audience responds to)
          Hop 4: Learnings filtered by content_type, sorted by recency
          Hop 5: Brand voice — NOT here, loaded by context_builder from JSON
          Hop 6: Previous generations for deduplication

        Returns:
            Structured dict with typed keys. The context_builder formats
            this into a prompt.
        """
        context = {}

        # ── Hop 1: Target post + feedback + performance ──────────
        posts_col = self.collections.get("post_history")
        if not posts_col:
            return context

        post = posts_col.get(ids=[str(post_id)], include=["documents", "metadatas"])
        if not post["documents"]:
            return context

        context["target_post"] = {
            "caption": post["documents"][0],
            "metadata": post["metadatas"][0],
        }

        # Target post's comments
        comments_col = self.collections.get("comment_feedback")
        if comments_col and comments_col.count() > 0:
            try:
                comments = comments_col.get(
                    where={"post_id": str(post_id)},
                    include=["documents", "metadatas"],
                )
                context["target_comments"] = [
                    {
                        "text": d,
                        "sentiment": m.get("sentiment_label", "unknown"),
                        "comment_type": m.get("comment_type", "other"),
                    }
                    for d, m in zip(comments["documents"], comments["metadatas"])
                ]
            except Exception:
                context["target_comments"] = []
        else:
            context["target_comments"] = []

        # Target post's performance metrics
        perf_col = self.collections.get("performance_signals")
        if perf_col:
            try:
                perf = perf_col.get(ids=[str(post_id)], include=["metadatas"])
                if perf["metadatas"]:
                    context["target_performance"] = perf["metadatas"][0]
            except Exception:
                pass

        # ── Hop 2: Semantically similar posts ────────────────────
        # Return ALL top 5 similar (not just higher-engagement).
        # The LLM benefits from seeing same-topic posts at different
        # performance levels — the contrast teaches approach differences.
        target_caption = context["target_post"]["caption"]
        similar = posts_col.query(
            query_texts=[target_caption],
            n_results=6,  # 6 because result includes the target itself
            include=["documents", "metadatas"],
        )

        seen_ids = {str(post_id)}
        context["similar_posts"] = []
        for doc, meta in zip(similar["documents"][0], similar["metadatas"][0]):
            sim_id = meta.get("post_id", "")
            if sim_id in seen_ids:
                continue
            seen_ids.add(sim_id)
            context["similar_posts"].append({
                "post_id": sim_id,
                "caption": doc,
                "engagement_rate": meta.get("engagement_rate", 0),
                "content_type": meta.get("content_type", "unknown"),
            })

        # ── Hop 3: Top 3 overall (deduplicated against Hop 2) ───
        all_posts = posts_col.get(include=["documents", "metadatas"])
        sorted_posts = sorted(
            zip(all_posts["ids"], all_posts["documents"], all_posts["metadatas"]),
            key=lambda x: x[2].get("engagement_rate", 0),
            reverse=True,
        )

        context["top_performers"] = []
        for pid, doc, meta in sorted_posts:
            if pid in seen_ids:
                continue
            if len(context["top_performers"]) >= 3:
                break
            seen_ids.add(pid)
            context["top_performers"].append({
                "post_id": pid,
                "caption": doc,
                "engagement_rate": meta.get("engagement_rate", 0),
                "content_type": meta.get("content_type", "unknown"),
            })

        # If Hop 2 already included some top performers, we may have
        # fewer than 3 in top_performers. That's OK — they're in similar_posts.
        # But ensure we always surface at least the top 3 posts SOMEWHERE.
        all_surfaced = {p["post_id"] for p in context["similar_posts"]} | \
                       {p["post_id"] for p in context["top_performers"]}
        top3_ids = [pid for pid, _, _ in sorted_posts[:3]]
        for pid, doc, meta in sorted_posts[:3]:
            if pid not in all_surfaced:
                context["top_performers"].append({
                    "post_id": pid,
                    "caption": doc,
                    "engagement_rate": meta.get("engagement_rate", 0),
                    "content_type": meta.get("content_type", "unknown"),
                })

        # ── Hop 3b: Comments from top 3 posts ───────────────────
        # Shows WHAT the audience responds to in the best content.
        context["top_performer_comments"] = {}
        if comments_col and comments_col.count() > 0:
            for pid in top3_ids:
                try:
                    top_comments = comments_col.get(
                        where={"post_id": str(pid)},
                        include=["documents", "metadatas"],
                    )
                    if top_comments["documents"]:
                        context["top_performer_comments"][pid] = [
                            {
                                "text": d,
                                "sentiment": m.get("sentiment_label", "unknown"),
                                "comment_type": m.get("comment_type", "other"),
                            }
                            for d, m in zip(
                                top_comments["documents"][:5],
                                top_comments["metadatas"][:5],
                            )
                        ]
                except Exception:
                    pass

        # ── Hop 4: Strategy learnings ────────────────────────────
        # Filtered by applies_to, sorted by recency, superseded removed.
        learnings_col = self.collections.get("strategy_learnings")
        if learnings_col and learnings_col.count() > 0:
            target_type = context["target_post"]["metadata"].get("content_type", "all")
            all_learnings = learnings_col.get(include=["documents", "metadatas"])

            relevant = []
            for doc, meta in zip(all_learnings["documents"], all_learnings["metadatas"]):
                applies = meta.get("applies_to", "all")
                if applies in [target_type, "all", ""]:
                    relevant.append({
                        "insight": doc,
                        "cycle": meta.get("cycle_id", ""),
                        "confidence": meta.get("confidence", 0),
                        "created_at": meta.get("created_at", ""),
                        "supersedes": meta.get("supersedes", ""),
                        "learning_type": meta.get("learning_type", ""),
                    })

            # Remove superseded learnings
            superseded_ids = {
                l["supersedes"] for l in relevant if l.get("supersedes")
            }
            relevant = [
                l for l in relevant if l.get("cycle") not in superseded_ids
            ]

            # Sort by recency (newest first)
            relevant.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            context["learnings"] = relevant

        # ── Hop 6: Previous generations (deduplication) ──────────
        gen_col = self.collections.get("generated_content")
        if gen_col and gen_col.count() > 0:
            try:
                prev = gen_col.get(
                    where={"post_id": str(post_id)},
                    include=["documents", "metadatas"],
                )
                if prev["documents"]:
                    context["previous_generations"] = [
                        {
                            "caption": d,
                            "cycle": m.get("cycle", 0),
                            "condition": m.get("condition", ""),
                            "score": m.get("score", 0),
                        }
                        for d, m in zip(prev["documents"], prev["metadatas"])
                    ]
            except Exception:
                pass

        return context

    def _format_context(self, context: dict) -> str:
        """Combine all context into a ranked, prompt-ready string."""
        sections = []
        for key, results in context.items():
            if not results:
                continue
            docs = results.get("documents", [[]])[0]
            metas = results.get("metadatas", [[]])[0]
            if not docs:
                continue

            title = key.replace("_", " ").title()
            lines = [f"### {title}"]
            for doc, meta in zip(docs, metas or [{}] * len(docs)):
                preview = (doc or "")[:300]
                meta_str = ", ".join(f"{k}={v}" for k, v in (meta or {}).items())
                lines.append(f"- {preview}")
                if meta_str:
                    lines.append(f"  ({meta_str})")
            sections.append("\n".join(lines))

        return "\n\n".join(sections) if sections else "(No context available)"
