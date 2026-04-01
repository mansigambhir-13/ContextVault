"""CLI entry point for comment analysis — called by Hermes comment-analyser skill.

Usage:
    # Analyse comments for a specific post (live Graph API)
    python -m src.analyse.run_comments --post-id 12345678

    # Analyse comments for all recent posts
    python -m src.analyse.run_comments --recent --limit 10

    # Analyse from sample data
    python -m src.analyse.run_comments --sample

Output: JSON report to stdout with sentiment breakdown + themes.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.ingest.instagram_api import InstagramGraphAPI
from src.ingest.embedder import VaultEmbedder
from src.analyse.sentiment import SentimentAnalyser
from src.analyse.themes import ThemeExtractor


def analyse_comments(comments: list[dict], post_id: str) -> dict:
    """Run sentiment + themes on a list of comments, store in ChromaDB."""
    analyser = SentimentAnalyser()
    theme_extractor = ThemeExtractor()
    embedder = VaultEmbedder()

    sentiments = {"positive": [], "negative": [], "neutral": []}
    for comment in comments:
        s = analyser.analyse(comment.get("text", ""))
        embedder.store_comment(comment, s, post_id)
        sentiments[s["label"]].append({
            "text": comment["text"][:100],
            "score": s["score"],
            "username": comment.get("username", ""),
        })

    # Extract themes
    texts = [c.get("text", "") for c in comments]
    themes = theme_extractor.extract(texts)

    report = {
        "post_id": post_id,
        "total_comments": len(comments),
        "sentiment_breakdown": {
            "positive": len(sentiments["positive"]),
            "negative": len(sentiments["negative"]),
            "neutral": len(sentiments["neutral"]),
        },
        "top_positive": sentiments["positive"][:3],
        "top_negative": sentiments["negative"][:3],
        "themes": themes,
        "questions": [
            c for c in comments
            if "?" in c.get("text", "")
        ],
    }
    return report


def run_sample():
    """Run analysis on sample data."""
    sample_path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "sample_posts.json")
    with open(sample_path) as f:
        posts = json.load(f)

    reports = []
    for post in posts:
        report = analyse_comments(post["comments"], post["post_id"])
        reports.append(report)

    return reports


def run_live(post_id: str = None, limit: int = 10):
    """Run analysis on live Instagram data."""
    api = InstagramGraphAPI()

    if post_id:
        comments = api.get_post_comments(post_id)
        return [analyse_comments(comments, post_id)]

    posts = api.get_recent_posts(limit=limit)
    reports = []
    for post in posts:
        comments = api.get_post_comments(post["post_id"])
        report = analyse_comments(comments, post["post_id"])
        reports.append(report)
    return reports


def main():
    parser = argparse.ArgumentParser(description="Analyse Instagram comments")
    parser.add_argument("--post-id", help="Specific post ID to analyse")
    parser.add_argument("--recent", action="store_true", help="Analyse all recent posts")
    parser.add_argument("--limit", type=int, default=10, help="Number of recent posts")
    parser.add_argument("--sample", action="store_true", help="Use sample data")
    args = parser.parse_args()

    if args.sample:
        reports = run_sample()
    elif args.post_id:
        reports = run_live(post_id=args.post_id)
    elif args.recent:
        reports = run_live(limit=args.limit)
    else:
        print("Specify --sample, --post-id <id>, or --recent")
        sys.exit(1)

    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
