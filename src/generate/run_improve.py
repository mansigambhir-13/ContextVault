"""CLI entry point for content improvement — called by Hermes content-improver skill.

Usage:
    # Improve a specific post
    python -m src.generate.run_improve --post-id sample_003

    # Auto-pick the lowest performer from last N posts
    python -m src.generate.run_improve --auto-pick --limit 10

Output: JSON with improved_caption, changes_made, predicted_impact, hashtags.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from config.collections import get_client
from src.generate.improver import ContentImprover


def find_lowest_performer(limit: int = 10) -> str:
    """Find the post with lowest engagement rate in ChromaDB."""
    client = get_client()
    collection = client.get_collection("post_history")
    results = collection.get(include=["metadatas"], limit=limit)

    if not results["metadatas"]:
        print("No posts in ChromaDB. Run the ingest pipeline first.")
        sys.exit(1)

    lowest = min(
        zip(results["ids"], results["metadatas"]),
        key=lambda x: x[1].get("engagement_rate", 1.0),
    )
    return lowest[0]


def main():
    parser = argparse.ArgumentParser(description="Generate improved post content")
    parser.add_argument("--post-id", help="Specific post ID to improve")
    parser.add_argument("--auto-pick", action="store_true", help="Auto-pick lowest performer")
    parser.add_argument("--limit", type=int, default=10, help="Posts to consider for auto-pick")
    args = parser.parse_args()

    if args.post_id:
        post_id = args.post_id
    elif args.auto_pick:
        post_id = find_lowest_performer(args.limit)
        print(f"Auto-picked lowest performer: {post_id}", file=sys.stderr)
    else:
        print("Specify --post-id <id> or --auto-pick")
        sys.exit(1)

    improver = ContentImprover()
    result = improver.improve(post_id)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
