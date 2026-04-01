---
name: comment-analyser
description: Analyse new comments on tracked Instagram posts — sentiment + themes
trigger: cron "0 8 * * *"
---

# Comment Analyser

## Steps
1. Load tracked post IDs from ChromaDB `post_history` (last 7 days)
2. For each post, fetch new comments via Instagram Graph API
3. Run BERT sentiment analysis on each comment
4. Extract themes via LDA if >5 new comments on a post
5. Store results in `comment_feedback` collection
6. Generate summary: top positive themes, top negative themes, questions asked
7. Send summary to Telegram gateway

## Inputs
- ChromaDB `post_history` collection (recent posts)
- Instagram Graph API access token
- BERT sentiment model (nlptown/bert-base-multilingual-uncased-sentiment)

## Outputs
- Updated `comment_feedback` collection
- Telegram message with daily feedback report

## Self-improvement
After each cycle, check: did posts that received negative feedback get improved?
If improved posts perform better, increase confidence in the feedback signals
that triggered improvement. Store this as a `strategy_learning`.
