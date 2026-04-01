"""End-to-end ingest pipeline: fetch via Graph API -> analyse -> embed -> store.

Usage:
    # With live Instagram Graph API:
    python -m src.ingest.pipeline --account-id <id> --token <token> --limit 10

    # With sample data (no credentials needed):
    python -m src.ingest.pipeline --sample
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.ingest.instagram_api import InstagramGraphAPI
from src.ingest.embedder import VaultEmbedder
from src.analyse.sentiment import SentimentAnalyser
from src.analyse.themes import ThemeExtractor


def load_sample_data() -> list[dict]:
    """Load sample data for testing without live IG credentials."""
    sample_path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "sample_posts.json")
    with open(sample_path) as f:
        return json.load(f)


def run_ingest(posts: list[dict], verbose: bool = True) -> dict:
    """Run the full ingest pipeline on a list of post dicts.

    Each post should have: post_id, caption, like_count, comments_count,
    posted_at, media_type, engagement_rate, comments (list), insights (dict).
    """
    analyser = SentimentAnalyser()
    theme_extractor = ThemeExtractor()
    embedder = VaultEmbedder()

    stats = {
        "posts_ingested": 0,
        "comments_processed": 0,
        "themes_extracted": 0,
        "insights_stored": 0,
    }

    for post in posts:
        if verbose:
            print(f"\n--- Post {post['post_id']} ---")
            caption_preview = (post.get("caption") or "")[:60]
            print(f"  Caption: {caption_preview}...")

        # Store post
        embedder.store_post(post)
        stats["posts_ingested"] += 1

        # Analyse and store comments
        comments = post.get("comments", [])
        comment_texts = []
        for comment in comments:
            sentiment = analyser.analyse(comment.get("text", ""))
            embedder.store_comment(comment, sentiment, post["post_id"])
            comment_texts.append(comment.get("text", ""))
            stats["comments_processed"] += 1

            if verbose:
                print(f"  Comment [{sentiment['label']}]: {comment['text'][:50]}...")

        # Extract themes
        themes = theme_extractor.extract(comment_texts)
        stats["themes_extracted"] += len(themes)
        if verbose and themes:
            for t in themes:
                print(f"  Theme: {', '.join(t['keywords'][:3])}")

        # Store insights
        insights = post.get("insights", {})
        if insights:
            embedder.store_performance(post["post_id"], insights)
            stats["insights_stored"] += 1

    if verbose:
        print(f"\n=== Ingest Complete ===")
        print(f"  Posts:    {stats['posts_ingested']}")
        print(f"  Comments: {stats['comments_processed']}")
        print(f"  Themes:   {stats['themes_extracted']}")
        print(f"  Insights: {stats['insights_stored']}")
        print(f"\nCollection stats:")
        for name, count in embedder.get_collection_stats().items():
            print(f"  {name}: {count} docs")

    return stats


def run_live(account_id: str, token: str, limit: int = 10):
    """Fetch from live Instagram Graph API and run ingest."""
    api = InstagramGraphAPI(access_token=token, account_id=account_id)
    print(f"Fetching {limit} posts from Instagram Graph API...")
    posts = api.get_all_post_data(limit=limit)
    return run_ingest(posts)


def main():
    parser = argparse.ArgumentParser(description="Context Vault ingest pipeline")
    parser.add_argument("--sample", action="store_true", help="Use sample data instead of live API")
    parser.add_argument("--account-id", help="Instagram Business Account ID")
    parser.add_argument("--token", help="Instagram Graph API access token")
    parser.add_argument("--limit", type=int, default=10, help="Number of posts to fetch")
    args = parser.parse_args()

    if args.sample:
        print("Running ingest with sample data...")
        posts = load_sample_data()
        run_ingest(posts)
    elif args.account_id and args.token:
        run_live(args.account_id, args.token, args.limit)
    else:
        # Try env vars
        token = os.getenv("INSTAGRAM_ACCESS_TOKEN")
        account_id = os.getenv("INSTAGRAM_ACCOUNT_ID")
        if token and account_id:
            run_live(account_id, token, args.limit)
        else:
            print("No credentials found. Use --sample for test data, or provide --account-id and --token.")
            sys.exit(1)


if __name__ == "__main__":
    main()
