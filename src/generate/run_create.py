"""CLI entry point for content creation — called by Hermes post-generator skill.

Usage:
    # Generate a single post
    python -m src.generate.run_create

    # Generate 3 posts for a specific pillar
    python -m src.generate.run_create --count 3 --pillar "Behind-the-scenes engineering"

    # Generate with a topic hint
    python -m src.generate.run_create --topic "our new multimodal AI features"

Output: JSON array of post drafts (caption, image_brief, suggested_time, reasoning).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.generate.creator import ContentCreator


def main():
    parser = argparse.ArgumentParser(description="Generate new Instagram post content")
    parser.add_argument("--count", type=int, default=1, help="Number of posts to generate")
    parser.add_argument("--pillar", help="Content pillar to focus on")
    parser.add_argument("--topic", help="Specific topic hint")
    args = parser.parse_args()

    creator = ContentCreator()

    if args.count == 1:
        result = creator.create(content_pillar=args.pillar, topic_hint=args.topic)
        results = [result]
    else:
        results = [
            creator.create(content_pillar=args.pillar, topic_hint=args.topic)
            for _ in range(args.count)
        ]

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
