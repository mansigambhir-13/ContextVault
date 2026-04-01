"""Instagram Graph API client for fetching posts, comments, and insights.

Requires:
  - An Instagram Business or Creator account
  - A Meta (Facebook) App with instagram_basic, instagram_manage_comments,
    instagram_manage_insights permissions
  - A valid access token in config/.env as INSTAGRAM_ACCESS_TOKEN
  - The IG Business Account ID in config/.env as INSTAGRAM_ACCOUNT_ID

Graph API docs: https://developers.facebook.com/docs/instagram-api
"""

import httpx
import os
import time
from datetime import datetime

GRAPH_API_BASE = "https://graph.facebook.com/v19.0"


class InstagramGraphAPI:
    """Wraps the Instagram Graph API for post, comment, and insight retrieval."""

    def __init__(self, access_token: str = None, account_id: str = None):
        self.access_token = access_token or os.getenv("INSTAGRAM_ACCESS_TOKEN")
        self.account_id = account_id or os.getenv("INSTAGRAM_ACCOUNT_ID")
        if not self.access_token:
            raise ValueError("INSTAGRAM_ACCESS_TOKEN is required")
        if not self.account_id:
            raise ValueError("INSTAGRAM_ACCOUNT_ID is required")
        self.client = httpx.Client(timeout=30)

    def _get(self, endpoint: str, params: dict = None) -> dict:
        """Make a GET request to the Graph API."""
        params = params or {}
        params["access_token"] = self.access_token
        url = f"{GRAPH_API_BASE}/{endpoint}"
        response = self.client.get(url, params=params)
        response.raise_for_status()
        return response.json()

    def get_account_info(self) -> dict:
        """Fetch basic account info (username, followers, media count)."""
        data = self._get(
            self.account_id,
            params={"fields": "username,name,followers_count,media_count,biography"},
        )
        return data

    def get_recent_posts(self, limit: int = 20) -> list[dict]:
        """Fetch recent media posts with metadata.

        Returns a list of post dicts with: id, caption, timestamp,
        media_type, like_count, comments_count, permalink.
        """
        fields = ",".join([
            "id", "caption", "timestamp", "media_type", "media_url",
            "like_count", "comments_count", "permalink",
        ])
        data = self._get(
            f"{self.account_id}/media",
            params={"fields": fields, "limit": min(limit, 100)},
        )
        posts = data.get("data", [])

        # Compute engagement rate for each post
        account = self.get_account_info()
        followers = account.get("followers_count", 1)

        for post in posts:
            likes = post.get("like_count", 0)
            comments = post.get("comments_count", 0)
            post["engagement_rate"] = round((likes + comments) / max(followers, 1), 5)
            post["posted_at"] = post.pop("timestamp", "")
            post["post_id"] = post.pop("id")

        return posts

    def get_post_comments(self, media_id: str, limit: int = 100) -> list[dict]:
        """Fetch comments on a specific post.

        Returns a list of comment dicts with: id, text, timestamp, username.
        """
        fields = "id,text,timestamp,username,like_count"
        data = self._get(
            f"{media_id}/comments",
            params={"fields": fields, "limit": min(limit, 100)},
        )
        comments = data.get("data", [])

        result = []
        for c in comments:
            result.append({
                "comment_id": c["id"],
                "text": c.get("text", ""),
                "username": c.get("username", ""),
                "created_at": c.get("timestamp", ""),
                "like_count": c.get("like_count", 0),
            })

        return result

    def get_post_insights(self, media_id: str) -> dict:
        """Fetch insights (reach, impressions, saves, shares) for a post.

        Only works for posts on Business/Creator accounts.
        """
        metrics = "impressions,reach,saved,shares"
        try:
            data = self._get(
                f"{media_id}/insights",
                params={"metric": metrics},
            )
        except httpx.HTTPStatusError:
            # Insights may not be available for all post types
            return {}

        insights = {}
        for item in data.get("data", []):
            insights[item["name"]] = item["values"][0]["value"]

        return insights

    def get_all_post_data(self, limit: int = 20) -> list[dict]:
        """Fetch posts with their comments and insights — full ingest.

        Rate-aware: sleeps 1s between requests to stay under limits.
        """
        posts = self.get_recent_posts(limit=limit)
        enriched = []

        for post in posts:
            time.sleep(1)  # rate limiting
            post["comments"] = self.get_post_comments(post["post_id"])

            time.sleep(1)
            post["insights"] = self.get_post_insights(post["post_id"])

            enriched.append(post)
            print(f"  [ok] {post['post_id']}: {len(post['comments'])} comments")

        return enriched
