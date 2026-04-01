# Context Vault

Self-improving content ecosystem for Instagram. Ingests brand content + audience feedback via ChromaDB, uses Hermes Agent for autonomous learning and content generation.

## Architecture
- **Ingest:** `src/ingest/` — Instagram Graph API + ChromaDB embedding
- **Analyse:** `src/analyse/` — BERT sentiment + LDA topic modeling
- **Generate:** `src/generate/` — Context retrieval + LLM-based content creation via OpenRouter
- **Skills:** `src/skills/` — Hermes skill definitions (comment-analyser, content-improver, post-generator)

## Key Commands
- `python config/collections.py` — Init ChromaDB collections
- `python -m src.ingest.pipeline` — Run ingest pipeline
- `python -m src.test_pipeline` — Run end-to-end test with sample data

## Collections (ChromaDB)
brand_voice, post_history, comment_feedback, performance_signals, strategy_learnings

## Tech Stack
chromadb, transformers (BERT), scikit-learn (LDA), httpx (OpenRouter + Instagram Graph API), Hermes Agent

## Config
- API keys in `config/.env` (git-ignored)
- Brand guidelines in `config/brand_voice.json`
- Instagram data via Graph API (requires IG Business/Creator account + Meta app)
