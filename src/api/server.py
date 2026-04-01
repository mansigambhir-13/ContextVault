"""FastAPI backend for the Context Vault dashboard.

Run: uvicorn src.api.server:app --reload --port 8000
Then open: http://localhost:8000
"""

import json
import os
import sys
import traceback
from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "config", ".env"))

from config.collections import get_client, init_collections
from src.ingest.embedder import VaultEmbedder
from src.analyse.sentiment import SentimentAnalyser
from src.analyse.themes import ThemeExtractor

app = FastAPI(title="Context Vault", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend static files
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

# Lazy-loaded singletons
_analyser = None
_theme_extractor = None


def get_analyser():
    global _analyser
    if _analyser is None:
        _analyser = SentimentAnalyser()
    return _analyser


def get_theme_extractor():
    global _theme_extractor
    if _theme_extractor is None:
        _theme_extractor = ThemeExtractor()
    return _theme_extractor


# ─── Frontend ───────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def serve_dashboard():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    with open(index_path) as f:
        return f.read()


# ─── Stats ──────────────────────────────────────────────────────

@app.get("/api/stats")
async def get_stats():
    """Collection document counts + overall sentiment breakdown."""
    embedder = VaultEmbedder()
    stats = embedder.get_collection_stats()

    # Sentiment breakdown from comment_feedback
    client = get_client()
    cf = client.get_collection("comment_feedback")
    sentiment = {"positive": 0, "negative": 0, "neutral": 0, "total": 0}

    if cf.count() > 0:
        all_comments = cf.get(include=["metadatas"])
        for meta in all_comments["metadatas"]:
            label = meta.get("sentiment_label", "neutral")
            sentiment[label] = sentiment.get(label, 0) + 1
            sentiment["total"] += 1

    return {"collections": stats, "sentiment": sentiment}


# ─── Posts ──────────────────────────────────────────────────────

@app.get("/api/posts")
async def list_posts():
    """List all posts in the vault with metadata."""
    client = get_client()
    ph = client.get_collection("post_history")
    if ph.count() == 0:
        return {"posts": []}

    results = ph.get(include=["documents", "metadatas"])
    posts = []
    for doc_id, doc, meta in zip(results["ids"], results["documents"], results["metadatas"]):
        posts.append({
            "id": doc_id,
            "caption": doc,
            **meta,
        })

    posts.sort(key=lambda p: p.get("engagement_rate", 0), reverse=True)
    return {"posts": posts}


@app.get("/api/posts/{post_id}")
async def get_post(post_id: str):
    """Get a single post with its comments and sentiment breakdown."""
    client = get_client()
    ph = client.get_collection("post_history")
    cf = client.get_collection("comment_feedback")

    # Get post
    post_data = ph.get(ids=[post_id], include=["documents", "metadatas"])
    if not post_data["documents"]:
        raise HTTPException(404, f"Post {post_id} not found")

    post = {
        "id": post_id,
        "caption": post_data["documents"][0],
        **post_data["metadatas"][0],
    }

    # Get comments for this post
    comments = []
    comment_sentiment = {"positive": 0, "negative": 0, "neutral": 0}

    if cf.count() > 0:
        all_comments = cf.get(include=["documents", "metadatas"])
        for cid, doc, meta in zip(all_comments["ids"], all_comments["documents"], all_comments["metadatas"]):
            if meta.get("post_id") == post_id:
                label = meta.get("sentiment_label", "neutral")
                comment_sentiment[label] += 1
                comments.append({
                    "id": cid,
                    "text": doc,
                    **meta,
                })

    # Get performance signals
    ps = client.get_collection("performance_signals")
    performance = {}
    if ps.count() > 0:
        perf_data = ps.get(ids=[post_id], include=["metadatas"])
        if perf_data["metadatas"]:
            performance = perf_data["metadatas"][0]

    return {
        "post": post,
        "comments": comments,
        "comment_sentiment": comment_sentiment,
        "performance": performance,
    }


# ─── Ingest ─────────────────────────────────────────────────────

@app.post("/api/ingest/sample")
async def ingest_sample():
    """Run the full ingest pipeline on sample data."""
    from src.ingest.pipeline import load_sample_data, run_ingest

    posts = load_sample_data()
    stats = run_ingest(posts, verbose=False)

    # Also seed brand voice
    embedder = VaultEmbedder()
    embedder.store_brand_voice(
        "bv_tone",
        "NeuralEDGE brand voice: professional, innovative, approachable. "
        "Avoid jargon-heavy, salesy, or clickbait content.",
        category="tone",
    )
    embedder.store_brand_voice(
        "bv_pillars",
        "Content pillars: AI product updates, behind-the-scenes engineering, "
        "industry insights, community engagement.",
        category="pillars",
    )
    embedder.store_learning({
        "learning_id": "learn_001",
        "insight": "Behind-the-scenes engineering content gets 2x more engagement than product announcements. "
                   "Carousel format outperforms single images.",
        "cycle_id": "2026-W13",
        "type": "content_pattern",
        "confidence": 0.85,
        "created_at": datetime.utcnow().isoformat(),
    })

    return {"status": "ok", "stats": stats}


# ─── Analyse ────────────────────────────────────────────────────

@app.get("/api/analyse/{post_id}")
async def analyse_post(post_id: str):
    """Run sentiment + theme analysis on a post's comments."""
    client = get_client()
    cf = client.get_collection("comment_feedback")

    if cf.count() == 0:
        raise HTTPException(400, "No comments in vault. Run ingest first.")

    all_comments = cf.get(include=["documents", "metadatas"])
    post_comments = []
    sentiments = []

    for doc, meta in zip(all_comments["documents"], all_comments["metadatas"]):
        if meta.get("post_id") == post_id:
            post_comments.append(doc)
            sentiments.append({
                "text": doc[:100],
                "score": meta.get("sentiment_score", 0),
                "label": meta.get("sentiment_label", "neutral"),
                "confidence": meta.get("confidence", 0),
                "commenter": meta.get("commenter", ""),
            })

    if not post_comments:
        raise HTTPException(404, f"No comments found for post {post_id}")

    # Extract themes
    extractor = get_theme_extractor()
    themes = extractor.extract(post_comments)

    # Sentiment summary
    pos = sum(1 for s in sentiments if s["label"] == "positive")
    neg = sum(1 for s in sentiments if s["label"] == "negative")
    neu = sum(1 for s in sentiments if s["label"] == "neutral")
    avg_score = sum(s["score"] for s in sentiments) / len(sentiments) if sentiments else 0

    return {
        "post_id": post_id,
        "total_comments": len(sentiments),
        "sentiment_summary": {
            "positive": pos,
            "negative": neg,
            "neutral": neu,
            "avg_score": round(avg_score, 3),
        },
        "comments": sorted(sentiments, key=lambda s: s["score"]),
        "themes": themes,
    }


# ─── Generate ───────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    content_pillar: str | None = None
    topic: str | None = None
    count: int = 1


@app.post("/api/generate/create")
async def generate_post(req: GenerateRequest):
    """Generate net-new post content with image prompts."""
    try:
        from src.generate.creator import ContentCreator
        creator = ContentCreator()
        if req.count == 1:
            result = creator.create(content_pillar=req.content_pillar, topic_hint=req.topic)
            results = [result]
        else:
            results = [creator.create(content_pillar=req.content_pillar, topic_hint=req.topic) for _ in range(req.count)]

        _store_generated(results, gen_type="new_post")
        return {"posts": results}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Generation failed: {traceback.format_exc()}")


@app.post("/api/generate/improve/{post_id}")
async def improve_post(post_id: str):
    """Generate an improved version of a post with matching image prompt."""
    try:
        from src.generate.improver import ContentImprover
        improver = ContentImprover()
        result = improver.improve(post_id)
        _store_generated([result], gen_type="improvement")
        return result
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Improvement failed: {traceback.format_exc()}")


def _store_generated(results: list[dict], gen_type: str):
    """Store generated content (caption + image prompt) in ChromaDB."""
    client = get_client()
    col = client.get_or_create_collection("generated_content", metadata={"hnsw:space": "cosine"})
    for i, r in enumerate(results):
        doc_id = f"gen_{gen_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{i}"
        caption = r.get("improved_caption") or r.get("caption") or ""
        col.upsert(
            ids=[doc_id],
            documents=[caption],
            metadatas=[{
                "type": gen_type,
                "image_prompt": (r.get("image_prompt") or "")[:500],
                "image_style": r.get("image_style_notes") or r.get("image_style", ""),
                "created_at": datetime.utcnow().isoformat(),
                "original_post_id": r.get("original_post_id", ""),
            }],
        )


@app.get("/api/generated")
async def list_generated():
    """List all generated content (captions + image prompts)."""
    client = get_client()
    col = client.get_or_create_collection("generated_content")
    if col.count() == 0:
        return {"items": []}

    results = col.get(include=["documents", "metadatas"])
    items = []
    for doc_id, doc, meta in zip(results["ids"], results["documents"], results["metadatas"]):
        items.append({"id": doc_id, "caption": doc, **meta})

    items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return {"items": items}


# ─── Learnings ──────────────────────────────────────────────────

@app.get("/api/learnings")
async def list_learnings():
    """List all strategy learnings in the vault."""
    client = get_client()
    sl = client.get_collection("strategy_learnings")
    if sl.count() == 0:
        return {"learnings": []}

    results = sl.get(include=["documents", "metadatas"])
    learnings = []
    for doc_id, doc, meta in zip(results["ids"], results["documents"], results["metadatas"]):
        learnings.append({"id": doc_id, "insight": doc, **meta})

    return {"learnings": learnings}


# ─── Brand Voice ────────────────────────────────────────────────

@app.get("/api/brand-voice")
async def get_brand_voice():
    """Return brand voice config."""
    config_path = os.path.join(os.path.dirname(__file__), "..", "..", "config", "brand_voice.json")
    with open(config_path) as f:
        return json.load(f)
