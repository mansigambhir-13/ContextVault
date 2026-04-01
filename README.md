# Context Vault

**Self-Improving Content Ecosystem for Instagram**

Context Vault is an AI-powered content loop that ingests Instagram posts and audience feedback, learns from sentiment and engagement patterns, and generates improved captions with matching image generation prompts — all backed by ChromaDB vector search.

Built for **NeuralEDGE** (Synlex Technologies PVT. LTD.)

---

## How It Works

```
[Instagram Post] → [Graph API: Comments + Metrics] → [ChromaDB Context Vault]
                                                              ↓
                                                    [Multi-hop Context Retrieval]
                                                    Brand voice, past performance,
                                                    comment sentiment patterns
                                                              ↓
                                                    [LLM via Groq]
                                                    Analyse → Learn →
                                                    Generate improved caption +
                                                    Image generation prompt
                                                              ↓
                                                    [Dashboard / Telegram Review]
                                                              ↓
                                                    [Publish] → feeds back into loop
```

## Features

- **Sentiment Analysis** — BERT-based comment scoring (positive/neutral/negative)
- **Theme Extraction** — LDA topic modeling to surface recurring audience themes
- **Content Improvement** — LLM generates improved captions addressing negative feedback
- **Image Prompt Generation** — Matching DALL-E/Midjourney/Flux prompts for each caption
- **Content Creation** — Net-new posts from learned audience patterns
- **Multi-hop Retrieval** — 6-hop context chain across brand voice, similar posts, top performers, comments, learnings, and prior generations
- **ChromaDB Vector Store** — 6 collections with cosine similarity search
- **Dashboard** — FastAPI + vanilla JS frontend for browsing, analysing, and generating content
- **Hermes Agent Skills** — Cron-based automation with Telegram approval flow

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Vector DB | ChromaDB (PersistentClient, cosine similarity) |
| Sentiment | BERT (`nlptown/bert-base-multilingual-uncased-sentiment`) |
| Topics | LDA via scikit-learn |
| LLM | Groq API (`llama-3.3-70b-versatile`) |
| IG Data | Instagram Graph API (official) |
| Backend | FastAPI + Uvicorn |
| Frontend | Vanilla HTML/CSS/JS (dark theme dashboard) |
| Agent | Hermes Agent (skills, cron, Telegram gateway) |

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
│   │   └── pipeline.py         # Ingest orchestrator
│   ├── analyse/
│   │   ├── sentiment.py        # BERT sentiment analysis
│   │   ├── themes.py           # LDA topic modeling
│   │   └── run_comments.py     # CLI for comment analysis
│   ├── generate/
│   │   ├── retriever.py        # Multi-hop context retrieval
│   │   ├── improver.py         # Caption + image prompt improvement
│   │   ├── creator.py          # Net-new post + image prompt generation
│   │   ├── llm.py              # Groq API caller
│   │   ├── run_improve.py      # CLI for improvement
│   │   └── run_create.py       # CLI for creation
│   ├── api/
│   │   └── server.py           # FastAPI backend
│   ├── frontend/
│   │   ├── index.html          # Dashboard
│   │   ├── styles.css          # Dark theme styles
│   │   └── app.js              # Frontend logic
│   ├── skills/                 # Hermes skill references
│   └── test_pipeline.py        # E2E test with sample data
├── data/
│   ├── sample_posts.json       # 3 sample posts for testing
│   └── chroma/                 # ChromaDB persistence (git-ignored)
├── docs/
│   ├── IMPLEMENTATION_PLAN.md
│   ├── TECHNICAL_PLAN.md
│   └── HERMES_SETUP.md
├── requirements.txt
└── CLAUDE.md
```

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Test the pipeline (no API keys needed)

```bash
python3 -m src.test_pipeline
```

### 3. Run the dashboard

```bash
python3 -m uvicorn src.api.server:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`, click **"Load Sample Data"**, then explore posts, run sentiment analysis, and generate content.

### 4. Enable LLM features

Create `config/.env`:

```
GROQ_API_KEY=your_groq_api_key
```

Now the **Improve** and **Generate** buttons will call Groq's Llama 3.3 70B to produce improved captions and image prompts.

### 5. Connect live Instagram data

Add to `config/.env`:

```
INSTAGRAM_ACCESS_TOKEN=your_long_lived_token
INSTAGRAM_ACCOUNT_ID=your_ig_business_account_id
```

```bash
python3 -m src.ingest.pipeline --limit 10
```

## ChromaDB Collections

| Collection | Documents | Purpose |
|-----------|-----------|---------|
| `brand_voice` | Brand guidelines, tone docs | Grounds all generation in brand identity |
| `post_history` | Past post captions + metadata | Source for pattern matching |
| `comment_feedback` | Comments with sentiment scores | Audience feedback signals |
| `performance_signals` | Reach, impressions, saves, shares | Engagement metrics |
| `strategy_learnings` | Agent-generated insights | Self-improvement memory |
| `generated_content` | Generated captions + image prompts | Deduplication + history |

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/stats` | Collection counts + sentiment breakdown |
| `GET` | `/api/posts` | All posts sorted by engagement |
| `GET` | `/api/posts/{id}` | Post detail + comments + metrics |
| `POST` | `/api/ingest/sample` | Load sample data |
| `GET` | `/api/analyse/{id}` | Sentiment + theme analysis |
| `POST` | `/api/generate/improve/{id}` | Improve caption + generate image prompt |
| `POST` | `/api/generate/create` | Generate new post + image prompt |
| `GET` | `/api/generated` | List all generated content |
| `GET` | `/api/learnings` | Strategy learnings |
| `GET` | `/api/brand-voice` | Brand voice config |

## Hermes Agent Integration

Three skills are installed at `~/.hermes/skills/context-vault/`:

- **comment-analyser** — Daily cron (8am), analyses new comments
- **content-improver** — Weekly cron (Friday 5pm), improves lowest performer
- **post-generator** — Weekly cron (Monday 10am), generates 3 new posts

See [docs/HERMES_SETUP.md](docs/HERMES_SETUP.md) for setup instructions.

## License

Proprietary — NeuralEDGE (Synlex Technologies PVT. LTD.)
