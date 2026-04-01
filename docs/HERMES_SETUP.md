# Hermes Agent Setup — Context Vault Integration

## Prerequisites
- Context Vault pipeline working (`python -m src.test_pipeline` passes)
- API keys in `config/.env` (INSTAGRAM_ACCESS_TOKEN, OPENROUTER_API_KEY)
- Telegram bot token from @BotFather

---

## Step 1: Install Hermes Agent

```bash
cd ~/Desktop/context-vault
curl -fsSL https://raw.githubusercontent.com/NousResearch/hermes-agent/main/scripts/install.sh | bash
```

## Step 2: Configure Model Provider

```bash
hermes setup
```

Choose OpenRouter (recommended) or Nous Portal. Enter your API key when prompted.

## Step 3: Verify Skills Are Detected

Skills are installed at `~/.hermes/skills/context-vault/`. Verify:

```bash
hermes skills list
```

You should see:
- `comment-analyser` — Analyse Instagram comments
- `content-improver` — Improve underperforming posts
- `post-generator` — Generate new posts

## Step 4: Set Up Cron Jobs

```bash
# Daily comment analysis at 8am
hermes cron add "0 8 * * *" "Run the /comment-analyser skill on all recent posts from the last 24 hours"

# Weekly content generation on Monday 10am
hermes cron add "0 10 * * 1" "Run the /post-generator skill to create 3 new post ideas for the week"

# Weekly content improvement on Friday 5pm
hermes cron add "0 17 * * 5" "Run the /content-improver skill on the lowest-performing post of the week"
```

Verify cron jobs:
```bash
hermes cron list
```

Cron jobs are stored in `~/.hermes/cron/jobs.json`. Each run is isolated —
results saved to `~/.hermes/cron/output/{job_id}/{timestamp}.md`.

## Step 5: Set Up Telegram Gateway

```bash
# Interactive setup — enter bot token + allowed user IDs
hermes gateway setup

# Test in foreground
hermes gateway

# Install as systemd service (production)
hermes gateway install
```

Once running, you can:
- Receive daily comment reports
- Get weekly post drafts for approval
- Send commands: `/comment-analyser`, `/content-improver`, `/post-generator`
- Approve/reject generated content inline

## Step 6: Test the Full Loop

```bash
# 1. Manually trigger comment analysis
hermes run "Run /comment-analyser on sample data"

# 2. Manually trigger content improvement
hermes run "Run /content-improver on the lowest-performing sample post"

# 3. Manually trigger post generation
hermes run "Run /post-generator for 3 new AI-focused posts"
```

---

## How the Self-Improvement Loop Works

```
Week 1:
  Mon 10am  → post-generator creates 3 posts → sent to Telegram
  You       → approve 2, reject 1 with feedback
  Hermes    → stores approval/rejection as strategy_learnings
  Daily 8am → comment-analyser processes new comments
  Fri 5pm   → content-improver improves worst post → sent to Telegram

Week 2:
  Mon 10am  → post-generator now uses Week 1 learnings
              (knows what was approved, what was rejected, which themes resonated)
  ...and so on

After 5+ complex tool calls, Hermes may autonomously create new skills
(e.g. "hashtag-optimizer" or "best-time-to-post" based on patterns it discovers).
```

---

## Monitoring

```bash
# Check cron job outputs
ls ~/.hermes/cron/output/

# Check agent memory
hermes memory

# View skill versions
hermes skills list --verbose

# Check if gateway is running
hermes gateway status
```

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Skills not showing | Verify files at `~/.hermes/skills/context-vault/*/SKILL.md` |
| Cron not firing | Check `hermes cron list`, ensure gateway is running |
| Graph API 401 | Token expired — refresh via Meta Developer Console |
| LLM errors | Check OPENROUTER_API_KEY in config/.env |
| ChromaDB empty | Run `python -m src.ingest.pipeline --sample` first |
