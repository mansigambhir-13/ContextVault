---
name: post-generator
description: Generate net-new content based on learned audience patterns
trigger: cron "0 10 * * 1"
---

# Post Generator

## Steps
1. Query `strategy_learnings` for top insights from past 2 weeks
2. Query `post_history` for top 5 performers in last 30 days
3. Query `comment_feedback` for trending positive themes
4. Generate 3 new post ideas:
   - Caption text
   - Image brief (for designer/AI image gen)
   - Suggested posting time (based on historical engagement windows)
5. Send all 3 to Telegram for selection
6. Approved posts queued for the week

## Inputs
- ChromaDB: all collections
- OpenRouter API key + model
- brand_voice.json

## Outputs
- 3 post drafts with image briefs
- Telegram selection message

## Self-improvement
Track approval rate per cycle:
- If <50% approved: review rejection patterns, store as negative learnings
- If >80% approved: current strategy is aligned, reinforce patterns
After posting, track engagement at 24h and 48h marks.
Store each generation outcome as a strategy_learning.
