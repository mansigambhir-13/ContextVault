# Context Vault — Self-Improving Content Ecosystem

## Implementation Plan: Hermes Agent x Chroma Context-1

**Owner:** NeuralEDGE (Synlex Technologies PVT. LTD.)
**Working Directory:** `~/Desktop/context-vault/`
**Target:** Build a self-improving content loop — ingest brand content + audience feedback, learn, generate improved + net-new content autonomously.

---

## System Architecture

### The Core Loop

```
[Instagram Post] --> [Graph API: Comments + Metrics] --> [ChromaDB Context Vault]
                                                                  |
                                                       [Context Retrieval]
                                                       Multi-hop search across
                                                       brand voice, past performance,
                                                       comment sentiment patterns
                                                                  |
                                                       [Hermes Agent]
                                                       Analyse -> Learn -> Create skill
                                                       -> Generate improved post
                                                       -> Generate net-new post
                                                                  |
                                                       [Review Queue via Telegram]
                                                                  |
                                                       [Publish] --> feeds back into loop
```

### Core Components

| Component | Role |
|-----------|------|
| **Hermes Agent** (Nous Research) | The brain — persistent memory, skill creation, self-improvement |
| **ChromaDB** | The vault — vector store for all brand intelligence |
| **Instagram Graph API** | Official data source — posts, comments, insights (no scraping) |
| **Context-1** (future) | Agentic retrieval — swap in when harness ships |

---

## Data Source: Instagram Graph API

**Why Graph API instead of scraping:**
- Official Meta API — no risk of account bans
- Business/Creator account insights (reach, impressions, saves, shares)
- Stable rate limits (200 calls/hour per user token)
- Supports webhooks for real-time comment notifications (Phase 4)

**Required setup:**
1. Instagram Business or Creator account
2. Meta Developer App with permissions: `instagram_basic`, `instagram_manage_comments`, `instagram_manage_insights`
3. Long-lived access token (60-day, auto-refreshable)

**Endpoints used:**
- `GET /{user-id}/media` — list posts
- `GET /{media-id}?fields=...` — post details
- `GET /{media-id}/comments` — comments
- `GET /{media-id}/insights` — reach, impressions, saves, shares

---

## ChromaDB Collections

| Collection | What It Stores | Key Metadata |
|-----------|----------------|-------------|
| `brand_voice` | Brand guidelines, tone docs, examples | `client_id`, `category` |
| `post_history` | All past posts (caption embedded) | `post_id`, `engagement_rate`, `likes`, `comments_count`, `posted_at` |
| `comment_feedback` | Individual comments with sentiment | `post_id`, `sentiment_score`, `sentiment_label`, `commenter` |
| `performance_signals` | Per-post reach/impressions/saves/shares | `post_id`, `reach`, `impressions`, `saved`, `shares` |
| `strategy_learnings` | Agent-generated insights per cycle | `cycle_id`, `learning_type`, `confidence` |

---

## Phase Summary

| Phase | Days | Goal |
|-------|------|------|
| 0 | 1 | Environment setup, ChromaDB init, sample data test |
| 1 | 2-4 | Ingest pipeline: Graph API -> sentiment -> embed |
| 2 | 5-7 | Context retrieval layer (multi-hop ChromaDB search) |
| 3 | 8-12 | Hermes skills: comment-analyser, content-improver, post-generator |
| 4 | 13-17 | Telegram gateway, closed loop with HITL approval |
| 5 | 18-21 | Self-evolution via DSPy + GEPA |

---

## Testing Strategy: Small Samples First

The pipeline ships with `data/sample_posts.json` — 3 realistic posts with 20 comments,
covering high-performer, mid-performer, and low-performer scenarios. Run:

```bash
python -m src.test_pipeline
```

This validates the full loop (ingest -> analyse -> embed -> retrieve) with zero API calls.
Once validated, connect live Graph API credentials for real data.

---

## Key Technical Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Vector store | ChromaDB | Native Python, lightweight, Context-1 built for it |
| IG data access | Instagram Graph API | Official, no ban risk, includes insights |
| Sentiment model | BERT (multilingual) | Accurate for nuanced comments, runs locally |
| Retrieval | Custom multi-hop now, Context-1 later | Drop-in replaceable interface |
| LLM provider | OpenRouter | 200+ models, easy switching |
| Review channel | Telegram via Hermes gateway | Built into Hermes, mobile-friendly |

---

## Risk Register

| Risk | Mitigation |
|------|-----------|
| Graph API token expiry | Auto-refresh long-lived tokens (60-day cycle) |
| Rate limits (200/hr) | Built-in 1s sleep between requests; batch during off-hours |
| Context-1 harness delayed | Custom ChromaDB wrapper is production-ready independently |
| Content quality drift | Human-in-the-loop via Telegram; hard guardrails in brand_voice.json |

---

## Success Metrics (30 Days)

| Metric | Baseline | Target |
|--------|----------|--------|
| Avg engagement rate | Current client benchmark | +25% |
| Comment sentiment (positive %) | Measure in Week 1 | +15% shift |
| Content generation approval rate | 0% (no system) | >60% |
| Time to create weekly content | Manual (hours) | <15 min review |
| Self-improvement cycles completed | 0 | 4+ weekly cycles |
