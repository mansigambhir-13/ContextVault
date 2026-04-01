# Context Vault — Technical Plan

**Status:** Implemented (core pipeline)
**Updated:** 2026-03-31

---

## Project Structure

```
context-vault/
├── config/
│   ├── .env                    # API keys (git-ignored)
│   ├── brand_voice.json        # Brand guidelines
│   └── collections.py          # ChromaDB collection init
├── src/
│   ├── ingest/
│   │   ├── instagram_api.py    # Instagram Graph API client
│   │   ├── embedder.py         # ChromaDB writer
│   │   └── pipeline.py         # Orchestrates ingest flow
│   ├── analyse/
│   │   ├── sentiment.py        # BERT sentiment analysis
│   │   └── themes.py           # LDA topic modeling
│   ├── generate/
│   │   ├── retriever.py        # Multi-hop context retrieval
│   │   ├── improver.py         # Post improvement engine
│   │   ├── creator.py          # Net-new content generation
│   │   └── llm.py              # OpenRouter LLM caller
│   ├── skills/
│   │   ├── comment-analyser.md
│   │   ├── content-improver.md
│   │   └── post-generator.md
│   └── test_pipeline.py        # E2E test with sample data
├── data/
│   ├── sample_posts.json       # 3 sample posts for testing
│   └── chroma/                 # ChromaDB persistence (git-ignored)
├── docs/
│   ├── IMPLEMENTATION_PLAN.md
│   └── TECHNICAL_PLAN.md
├── .gitignore
├── requirements.txt
└── CLAUDE.md
```

---

## Module Reference

### `src/ingest/instagram_api.py` — InstagramGraphAPI

Wraps the official Instagram Graph API (v19.0). Requires a Meta Business App
with `instagram_basic`, `instagram_manage_comments`, `instagram_manage_insights`.

Key methods:
- `get_recent_posts(limit)` — fetch posts with engagement rate computed
- `get_post_comments(media_id, limit)` — fetch comments
- `get_post_insights(media_id)` — reach, impressions, saves, shares
- `get_all_post_data(limit)` — full ingest with rate limiting (1s between requests)

### `src/analyse/sentiment.py` — SentimentAnalyser

BERT-based sentiment scoring using `nlptown/bert-base-multilingual-uncased-sentiment`.
Returns 1-5 stars normalised to -1..1 range with labels (positive/neutral/negative).

### `src/analyse/themes.py` — ThemeExtractor

LDA topic modeling via scikit-learn. Extracts recurring themes from comment batches.
Requires minimum 5 comments. Returns top keywords per theme.

### `src/ingest/embedder.py` — VaultEmbedder

Upserts data into all 5 ChromaDB collections. Handles posts, comments (with sentiment),
performance metrics, brand voice docs, and strategy learnings.

### `src/generate/retriever.py` — ContextRetriever

Multi-hop retrieval across all collections. Two main methods:
- `get_content_context(query, post_id)` — general context for content generation
- `get_post_with_feedback(post_id)` — specific post + its comments + metrics

Returns prompt-ready formatted strings. Designed for drop-in replacement with
Context-1 when its agent harness ships.

### `src/generate/improver.py` — ContentImprover

Takes an underperforming post ID, retrieves full context, and generates an
improved caption via OpenRouter LLM. Returns JSON with improved_caption,
changes_made, predicted_impact, hashtags.

### `src/generate/creator.py` — ContentCreator

Generates net-new posts from vault-derived patterns. Accepts optional
content_pillar and topic_hint. Returns caption, image_brief, suggested_time,
reasoning. Has `create_batch(count)` for generating multiple ideas.

### `src/generate/llm.py` — call_llm()

Thin wrapper around OpenRouter API. Supports JSON response mode.
Default model: `anthropic/claude-sonnet-4-20250514`.

---

## Running the Pipeline

### 1. Test with sample data (no credentials needed)

```bash
pip install chromadb transformers textblob scikit-learn httpx python-dotenv
python -m src.test_pipeline
```

Expected output: 6/6 checks pass, all collections populated.

### 2. Run with live Instagram data

Create `config/.env`:
```
INSTAGRAM_ACCESS_TOKEN=<your-long-lived-token>
INSTAGRAM_ACCOUNT_ID=<your-ig-business-account-id>
OPENROUTER_API_KEY=<your-openrouter-key>
```

```bash
python -m src.ingest.pipeline --limit 10
```

### 3. Generate improved content

```python
from src.generate.improver import ContentImprover
improver = ContentImprover()
result = improver.improve("sample_003")  # the low-performer
```

### 4. Generate new content

```python
from src.generate.creator import ContentCreator
creator = ContentCreator()
posts = creator.create_batch(count=3, content_pillar="Behind-the-scenes engineering")
```

---

## Dependencies

```
chromadb>=0.5.0        # Vector store
transformers>=4.40.0   # BERT sentiment model
textblob>=0.18.0       # NLP utilities
scikit-learn>=1.4.0    # LDA topic modeling
httpx>=0.27.0          # HTTP client (Graph API + OpenRouter)
python-dotenv>=1.0.0   # Env file loading
```

---

## Next Steps

1. **Validate sample pipeline** — run `python -m src.test_pipeline`
2. **Set up Meta Developer App** — get Graph API token
3. **Run live ingest** on small sample (10 posts)
4. **Install Hermes Agent** — wire up skills and cron
5. **Set up Telegram gateway** — approval flow
6. **Monitor first cycle** — tune sentiment thresholds and retrieval quality
