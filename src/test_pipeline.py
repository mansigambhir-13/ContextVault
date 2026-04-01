"""End-to-end test: ingest sample data -> query context -> verify retrieval.

Run: python -m src.test_pipeline
No API keys or IG credentials needed — uses sample data and ChromaDB only.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from config.collections import init_collections, get_client
from src.ingest.embedder import VaultEmbedder
from src.analyse.sentiment import SentimentAnalyser
from src.analyse.themes import ThemeExtractor
from src.generate.retriever import ContextRetriever


def test_full_pipeline():
    print("=" * 60)
    print("Context Vault — End-to-End Pipeline Test")
    print("=" * 60)

    # --- Step 1: Load sample data ---
    print("\n[1/6] Loading sample data...")
    sample_path = os.path.join(os.path.dirname(__file__), "..", "data", "sample_posts.json")
    with open(sample_path) as f:
        posts = json.load(f)
    print(f"  Loaded {len(posts)} sample posts with {sum(len(p['comments']) for p in posts)} total comments")

    # --- Step 2: Sentiment analysis ---
    print("\n[2/6] Running sentiment analysis...")
    analyser = SentimentAnalyser()
    all_sentiments = []
    for post in posts:
        for comment in post["comments"]:
            s = analyser.analyse(comment["text"])
            all_sentiments.append(s)
            print(f"  [{s['label']:>8}] ({s['score']:+.2f}) {comment['text'][:60]}...")

    pos = sum(1 for s in all_sentiments if s["label"] == "positive")
    neg = sum(1 for s in all_sentiments if s["label"] == "negative")
    neu = sum(1 for s in all_sentiments if s["label"] == "neutral")
    print(f"\n  Summary: {pos} positive, {neg} negative, {neu} neutral")

    # --- Step 3: Theme extraction ---
    print("\n[3/6] Extracting themes...")
    extractor = ThemeExtractor(n_topics=3)
    all_comments = [c["text"] for p in posts for c in p["comments"]]
    themes = extractor.extract(all_comments)
    if themes:
        for t in themes:
            print(f"  Theme {t['theme_id']}: {', '.join(t['keywords'][:4])}")
    else:
        print("  (Not enough comments for theme extraction)")

    # --- Step 4: Embed into ChromaDB ---
    print("\n[4/6] Embedding into ChromaDB...")
    embedder = VaultEmbedder()

    # Store brand voice
    embedder.store_brand_voice(
        "bv_tone",
        "NeuralEDGE brand voice: professional, innovative, approachable. "
        "Avoid jargon-heavy, salesy, or clickbait content. "
        "Focus on technical depth with human warmth.",
        category="tone",
    )
    embedder.store_brand_voice(
        "bv_pillars",
        "Content pillars: AI product updates, behind-the-scenes engineering, "
        "industry insights, community engagement.",
        category="pillars",
    )

    for post in posts:
        embedder.store_post(post)
        for comment in post["comments"]:
            sentiment = analyser.analyse(comment["text"])
            embedder.store_comment(comment, sentiment, post["post_id"])
        if post.get("insights"):
            embedder.store_performance(post["post_id"], post["insights"])

    # Store a sample learning
    embedder.store_learning({
        "learning_id": "learn_001",
        "insight": "Behind-the-scenes engineering content gets 2x more engagement than product announcements. "
                   "Carousel format outperforms single images. Audience values transparency.",
        "cycle_id": "2026-W13",
        "type": "content_pattern",
        "confidence": 0.85,
        "created_at": "2026-03-28T10:00:00Z",
    })

    stats = embedder.get_collection_stats()
    for name, count in stats.items():
        print(f"  {name}: {count} docs")

    # --- Step 5: Test retrieval ---
    print("\n[5/6] Testing context retrieval...")
    retriever = ContextRetriever()

    # Query 1: General content context
    ctx1 = retriever.get_content_context("What content resonates with our AI audience?")
    print(f"\n  Query: 'What content resonates with our AI audience?'")
    print(f"  Context length: {len(ctx1)} chars")
    print(f"  Preview: {ctx1[:200]}...")

    # Query 2: Post-specific feedback
    ctx2 = retriever.get_post_with_feedback("sample_003")
    print(f"\n  Query: feedback for sample_003 (the low-performer)")
    print(f"  Context length: {len(ctx2)} chars")
    print(f"  Preview: {ctx2[:200]}...")

    # Query 3: High-performer patterns
    ctx3 = retriever.get_content_context("behind the scenes engineering content")
    print(f"\n  Query: 'behind the scenes engineering content'")
    print(f"  Context length: {len(ctx3)} chars")

    # --- Step 6: Verify end-to-end ---
    print("\n[6/6] Verification...")
    checks = {
        "Posts stored": stats["post_history"] == len(posts),
        "Comments stored": stats["comment_feedback"] == sum(len(p["comments"]) for p in posts),
        "Insights stored": stats["performance_signals"] == sum(1 for p in posts if p.get("insights")),
        "Brand voice stored": stats["brand_voice"] >= 2,
        "Learnings stored": stats["strategy_learnings"] >= 1,
        "Retrieval returns context": len(ctx1) > 50,
        "Post feedback returns context": len(ctx2) > 50,
    }

    all_pass = True
    for check, passed in checks.items():
        status = "PASS" if passed else "FAIL"
        if not passed:
            all_pass = False
        print(f"  [{status}] {check}")

    print("\n" + "=" * 60)
    if all_pass:
        print("ALL CHECKS PASSED — Pipeline is working correctly.")
    else:
        print("SOME CHECKS FAILED — Review output above.")
    print("=" * 60)

    return all_pass


if __name__ == "__main__":
    success = test_full_pipeline()
    sys.exit(0 if success else 1)
