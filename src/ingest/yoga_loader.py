"""Load Breakfree yoga posts into ChromaDB.

Adapts yoga post format to VaultEmbedder's expected schema.
Does NOT store brand voice in ChromaDB — brand voice is loaded
directly from JSON at prompt time (v2 plan decision).

Run: python3 -m src.ingest.yoga_loader
  or: cd context-vault && python3 src/ingest/yoga_loader.py
"""

import json
import os
import sys

# Resolve paths relative to this file, not CWD
_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.join(_DIR, "..", "..")
sys.path.insert(0, _PROJECT_ROOT)

from src.ingest.embedder import VaultEmbedder

# Pre-labeled sentiment → analyser output format
_SENTIMENT_MAP = {
    "positive": {"label": "positive", "score": 0.8, "confidence": 0.9},
    "neutral":  {"label": "neutral",  "score": 0.0, "confidence": 0.9},
    "negative": {"label": "negative", "score": -0.8, "confidence": 0.9},
}


def load_yoga_posts(data_path: str = None) -> dict:
    """Ingest yoga posts into all ChromaDB collections.

    Args:
        data_path: Path to yoga_posts.json. Defaults to data/yoga_posts.json
                   relative to project root.

    Returns:
        Dict of collection name → document count.
    """
    if data_path is None:
        data_path = os.path.join(_PROJECT_ROOT, "data", "yoga_posts.json")

    with open(data_path) as f:
        posts = json.load(f)

    embedder = VaultEmbedder()
    comment_count = 0
    skipped_comments = 0

    for post in posts:
        # --- Store post ---
        # Embedder's store_post handles both 'likes' and 'like_count'
        # via: post.get("like_count", post.get("likes", 0))
        # Pass through yoga-specific fields (content_type, day_of_week,
        # post_time, saves, shares, reach, comments_available)
        embedder.store_post(post)

        # --- Store comments ---
        for i, comment in enumerate(post["comments"]):
            adapted_comment = {
                "comment_id": f"{post['post_id']}_c{i}",
                "text": comment["text"],
                "username": "anonymous",
                "created_at": post["posted_at"],
                "comment_type": comment.get("comment_type", "other"),
            }
            sentiment = _SENTIMENT_MAP.get(
                comment.get("sentiment", "neutral"),
                _SENTIMENT_MAP["neutral"],
            )
            embedder.store_comment(adapted_comment, sentiment, post["post_id"])
            comment_count += 1

        if not post["comments"]:
            skipped_comments += 1

        # --- Store performance metrics ---
        # KEY: yoga data has 'saves', embedder expects 'saved'
        embedder.store_performance(post["post_id"], {
            "reach": post["reach"],
            "impressions": post["reach"],  # not available separately, approximate
            "saved": post["saves"],        # saves → saved
            "shares": post["shares"],
        })

    stats = embedder.get_collection_stats()

    # --- Report ---
    print(f"\n{'='*60}")
    print(f"YOGA LOADER — Ingestion Complete")
    print(f"{'='*60}")
    print(f"  Posts loaded:       {len(posts)}")
    print(f"  Comments stored:    {comment_count}")
    print(f"  Posts with 0 comments: {skipped_comments}")
    print(f"  Performance records: {len(posts)}")
    print(f"  Brand voice stored: 0 (loaded directly from JSON, not embedded)")
    print(f"\n  Collection stats:")
    for name, count in stats.items():
        print(f"    {name}: {count} docs")

    return stats


def verify_ingest(stats: dict, data_path: str = None) -> bool:
    """Run B-INGEST-1 benchmark: verify data integrity after loading.

    Returns True if all checks pass.
    """
    if data_path is None:
        data_path = os.path.join(_PROJECT_ROOT, "data", "yoga_posts.json")

    with open(data_path) as f:
        posts = json.load(f)

    expected_comments = sum(len(p["comments"]) for p in posts)

    print(f"\n{'='*60}")
    print(f"B-INGEST-1 — Data Integrity Verification")
    print(f"{'='*60}")

    checks = {
        "post_history == 20": stats.get("post_history", 0) == len(posts),
        f"comment_feedback == {expected_comments}": stats.get("comment_feedback", 0) == expected_comments,
        "performance_signals == 20": stats.get("performance_signals", 0) == len(posts),
        "brand_voice == 0 (not embedded)": stats.get("brand_voice", 0) == 0,
        "generated_content == 0 (empty)": stats.get("generated_content", 0) == 0,
        "strategy_learnings == 0 (pre-analysis)": stats.get("strategy_learnings", 0) == 0,
    }

    all_pass = True
    for check, passed in checks.items():
        status = "PASS" if passed else "FAIL"
        if not passed:
            all_pass = False
        print(f"  [{status}] {check}")

    # Spot-check: verify engagement rates match source data
    from config.collections import get_client
    client = get_client()
    posts_col = client.get_collection("post_history")

    spot_checks_pass = True
    for post in posts[:5]:  # check first 5
        stored = posts_col.get(ids=[post["post_id"]], include=["metadatas"])
        if stored["metadatas"]:
            stored_rate = stored["metadatas"][0].get("engagement_rate", -1)
            if abs(stored_rate - post["engagement_rate"]) > 0.0001:
                print(f"  [FAIL] Post {post['post_id']}: stored rate {stored_rate} != source {post['engagement_rate']}")
                spot_checks_pass = False
    if spot_checks_pass:
        print(f"  [PASS] Engagement rates match source (5 spot-checked)")

    # Spot-check: verify comment sentiment labels
    comments_col = client.get_collection("comment_feedback")
    comment_checks_pass = True
    for post in posts[:3]:
        for i, comment in enumerate(post["comments"][:2]):
            cid = f"{post['post_id']}_c{i}"
            stored = comments_col.get(ids=[cid], include=["metadatas"])
            if stored["metadatas"]:
                stored_label = stored["metadatas"][0].get("sentiment_label", "")
                if stored_label != comment["sentiment"]:
                    print(f"  [FAIL] Comment {cid}: stored sentiment '{stored_label}' != source '{comment['sentiment']}'")
                    comment_checks_pass = False
    if comment_checks_pass:
        print(f"  [PASS] Sentiment labels match source (6 spot-checked)")

    # Spot-check: verify saves mapped correctly
    perf_col = client.get_collection("performance_signals")
    perf_check = True
    stored_perf = perf_col.get(ids=["001"], include=["metadatas"])
    if stored_perf["metadatas"]:
        stored_saved = stored_perf["metadatas"][0].get("saved", -1)
        if stored_saved != posts[0]["saves"]:
            print(f"  [FAIL] Post 001: stored saved={stored_saved} != source saves={posts[0]['saves']}")
            perf_check = False
    if perf_check:
        print(f"  [PASS] saves→saved mapping correct (spot-checked)")

    # Spot-check: verify comment_type stored
    ct_check = True
    stored_c = comments_col.get(ids=["001_c0"], include=["metadatas"])
    if stored_c["metadatas"]:
        stored_type = stored_c["metadatas"][0].get("comment_type", "")
        if not stored_type:
            print(f"  [FAIL] Comment 001_c0: comment_type not stored")
            ct_check = False
    if ct_check:
        print(f"  [PASS] comment_type stored correctly (spot-checked)")

    all_pass = all_pass and spot_checks_pass and comment_checks_pass and perf_check and ct_check

    print(f"\n  {'ALL CHECKS PASSED' if all_pass else 'SOME CHECKS FAILED'}")
    return all_pass


def clean_chromadb():
    """Delete ChromaDB data directory and reinitialize empty collections.

    Uses the same path resolution as get_client() to ensure we're
    deleting the right directory — avoids CWD-dependent rm -rf bugs.
    """
    import shutil
    from config.collections import CHROMA_DIR

    # Resolve to absolute path from project root
    abs_chroma = os.path.abspath(os.path.join(_PROJECT_ROOT, CHROMA_DIR))
    if os.path.exists(abs_chroma):
        shutil.rmtree(abs_chroma)
        print(f"  Deleted {abs_chroma}")
    else:
        print(f"  {abs_chroma} does not exist (clean)")


if __name__ == "__main__":
    # Change to project root so ChromaDB resolves correctly
    os.chdir(_PROJECT_ROOT)

    # Always clean before loading to prevent contamination
    print("Cleaning ChromaDB...")
    clean_chromadb()

    stats = load_yoga_posts()
    verify_ingest(stats)
