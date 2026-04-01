---
name: content-improver
description: Generate improved versions of underperforming posts based on feedback
trigger: cron "0 17 * * 5"
---

# Content Improver

## Steps
1. Query `post_history` for posts from last 7 days with engagement_rate below median
2. For the lowest performer, retrieve full context:
   - Original caption and metrics
   - Comment sentiment breakdown
   - Similar high-performing posts
   - Brand voice guidelines
3. Generate improved caption via LLM (OpenRouter)
4. Send to Telegram for approval with before/after comparison
5. If approved, queue for repost or save as template

## Inputs
- ChromaDB: post_history, comment_feedback, brand_voice, performance_signals
- OpenRouter API key + model

## Outputs
- Improved caption + change rationale
- Telegram approval request

## Self-improvement
Track: improved_post_engagement / original_post_engagement ratio.
- If ratio > 1.2: improvement strategy worked — reinforce in strategy_learnings
- If ratio < 1.0: improvement strategy failed — adjust approach
Store result as a strategy_learning after 48hrs of post performance data.
