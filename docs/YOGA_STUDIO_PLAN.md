# Self-Improving Instagram Caption Generator for Breakfree Yoga Studio

## Revised Implementation Plan v2 — With Full Context-1b Benchmarking

**Status:** Planning  
**Created:** 2026-04-01  
**Revision:** v2 (addresses 16 critical issues from v1 review)  
**Prerequisites:** Python 3.12, ChromaDB, Groq API key  
**LLM:** Llama 3.3 70B via Groq (existing `llm.py` integration)

---

## Table of Contents

0. [What Is Context-1b](#section-0--what-is-context-1b)
1. [Data Preparation](#section-1--data-preparation)
2. [Ingest Pipeline](#section-2--ingest-pipeline)
3. [Pattern Analysis + Benchmarking](#section-3--pattern-analysis--benchmarking)
4. [Multi-Hop Retrieval + Retrieval Quality Benchmark](#section-4--multi-hop-retrieval--retrieval-quality-benchmark)
5. [Caption Generation — Cycle 1](#section-5--caption-generation--cycle-1)
6. [Output Benchmarking Framework](#section-6--output-benchmarking-framework)
7. [Scoring & Structured Feedback Loop](#section-7--scoring--structured-feedback-loop)
8. [Self-Improvement Cycles 2 & 3 + Compounding Benchmark](#section-8--self-improvement-cycles-2--3--compounding-benchmark)
9. [Full Benchmark Suite: Context-1b vs Baselines](#section-9--full-benchmark-suite-context-1b-vs-baselines)
10. [Demo Script](#section-10--demo-script)
11. [File Inventory & Execution Order](#section-11--file-inventory--execution-order)

---

## Section 0 — What Is Context-1b

### Definition

Context-1b is **not** "RAG with ChromaDB." It is a specific retrieval-augmented generation architecture with four distinct components, each independently benchmarkable:

| Component | What It Does | Standard RAG Equivalent | Context-1b Difference |
|-----------|-------------|------------------------|----------------------|
| **C1: Multi-Hop Retrieval** | 5-hop structured retrieval across collections | Single vector search | Chains queries: target → comments → similar-better → gold-standard → brand voice |
| **C2: Pattern Analysis Layer** | Computes statistical patterns from raw data and stores as typed learnings | Not present | Engagement analytics (content type ranking, timing, length, hashtag density, save rate) injected as structured metadata |
| **C3: Self-Improvement Loop** | Stores human feedback as structured learnings, retrieves relevant learnings per-post-type on next cycle | Not present | Feedback is typed, tagged by `content_type`, timestamped, weighted by recency, and can supersede prior learnings |
| **C4: Brand Voice Injection** | Loads full brand guidelines directly (not via embedding search) | Embedded and retrieved by similarity | Always included in full — no retrieval loss |

### What the Benchmark Proves

The benchmark isolates **each** component's contribution:

```
Condition A:  Zero-shot              → LLM + generic prompt only
Condition B:  Single-hop             → LLM + original post caption
Condition C:  Exemplars-only         → LLM + top 3 posts (no retrieval, no learnings)
Condition D:  Human-curated context  → LLM + hand-picked best exemplars + comments
Condition E:  Context-1b (full)      → LLM + C1 + C2 + C3 + C4
```

**Key comparisons:**
- E vs A: Total system value (expected: large)
- E vs C: Value of retrieval + learnings beyond just showing exemplars (the real test)
- E vs D: Does automated retrieval match human-curated context? (the hardest test)
- E(cycle 3) vs E(cycle 1): Does the self-improvement loop compound? (proves C3)

### What "1b" Means

"1b" = version 1, variant b. Variant (a) was the NeuralEDGE tech brand demo with 3 sample posts. Variant (b) is the yoga studio with 20 posts, richer data, and a benchmarking harness. The underlying architecture is the same.

---

## Section 1 — Data Preparation

### Step 1.1: Yoga post data

Source: `~/Documents/test-context-1b/instagram_posts.json` (20 posts, already created).  
Destination: `~/Desktop/context-vault/data/yoga_posts.json`

**Data profile (20 posts):**

| Content Type | Count | Avg Engagement | Benchmark Category |
|-------------|-------|---------------|-------------------|
| community_story | 1 | 0.142 | — (exemplar) |
| humor_motivation | 1 | 0.131 | — (exemplar) |
| transformation_story | 1 | 0.118 | — (exemplar) |
| storytelling | 3 | 0.104 | — (exemplar) |
| engagement_hook | 2 | 0.103 | — (exemplar) |
| educational_story | 1 | 0.095 | — (exemplar) |
| festival | 1 | 0.045 | — (mid, excluded) |
| announcement | 2 | 0.023 | utility (separate benchmark) |
| promotional | 5 | 0.021 | **engageable** (benchmark target) |
| schedule | 1 | 0.019 | utility (separate benchmark) |
| product | 1 | 0.013 | **engageable** (benchmark target) |
| engagement_bait | 1 | 0.008 | **engageable** (benchmark target) |

**Critical design decision:** Split benchmark targets into two pools:

**Pool A — Engageable posts (7 posts):** These SHOULD have higher engagement. Improving them is the system's job.
- 001 (promotional, 0.021)
- 003 (promotional, 0.017)
- 005 (promotional, 0.019)
- 010 (product, 0.013)
- 012 (promotional, 0.021)
- 016 (promotional, 0.027)
- 020 (engagement_bait, 0.008)

**Pool B — Utility posts (3 posts):** These exist to inform, not engage. Scored on clarity + completeness, not engagement.
- 008 (announcement, 0.032)
- 014 (schedule, 0.019)
- 018 (announcement, 0.013)

**Pool C — Exemplars (10 posts):** These are the "gold standard" that teach the system. Never used as benchmark targets.

### Step 1.2: Brand voice config

File: `config/yoga_brand_voice.json`

```json
{
  "client_id": "breakfree",
  "brand_name": "Breakfree Yoga Studio",
  "tone": {
    "warm": "Like a friend who happens to teach yoga, not a guru on a pedestal",
    "raw": "Admit struggle, show imperfection, no toxic positivity",
    "conversational": "Write like you talk — contractions, fragments, rhetorical questions",
    "vulnerable": "Share real moments — tears in savasana, wobbling in tree pose",
    "non_preachy": "Never 'you should do yoga.' Always 'here's what happened when I did.'"
  },
  "avoid": [
    "Leading with CTAs ('Book now!', 'DM for details', 'Link in bio')",
    "Generic hashtag spam (>3 hashtags per post)",
    "Corporate wellness speak ('holistic wellness journey')",
    "Follow-for-follow energy ('Like, share and save!')",
    "Unearned authority ('Yoga will change your life')",
    "Mentioning nonexistent teachers, classes, or offers"
  ],
  "content_pillars": [
    {
      "name": "Transformation stories",
      "description": "Real student journeys with specific details — the pose, the timeline, the emotion",
      "example_pattern": "She walked in [timeframe] ago unable to [specific limitation]. Yesterday she [specific achievement]."
    },
    {
      "name": "Mindset reframes",
      "description": "Take a yoga cliché and flip it. Use unexpected analogies.",
      "example_pattern": "I used to think [common belief]. Now I know [reframe]. Because [vulnerable admission]."
    },
    {
      "name": "Community belonging",
      "description": "The studio as a place where people are noticed, not just exercised",
      "example_pattern": "We asked [specific person]. They didn't say [expected answer]. They said [surprising human answer]."
    },
    {
      "name": "Accessible education",
      "description": "Teach something specific about the body. Lead with a surprising fact.",
      "example_pattern": "Your [body part] is [specific fact]. Most people don't have a 'bad [X].' They have [reframe]."
    },
    {
      "name": "Humor + motivation",
      "description": "Relatable analogies that make people tag friends. Self-deprecating, never preachy.",
      "example_pattern": "POV: You told yourself [excuse]. That's like saying [absurd analogy]."
    }
  ],
  "audience": {
    "demographics": "25-55, urban India (primarily Delhi), mix of professionals and homemakers",
    "psychographics": "Seeking stress relief, community, body acceptance. Many are beginners intimidated by 'yoga culture.'",
    "pain_points": [
      "Feel too inflexible/old/unfit to start",
      "Intimidated by advanced practitioners in class",
      "Don't see results fast enough and quit",
      "Scheduling conflicts (too early/too late)",
      "Can't justify the cost"
    ],
    "what_makes_them_engage": [
      "Seeing themselves represented (beginners, older adults, different body types)",
      "Being asked a question they can answer from personal experience",
      "Stories that name the fear they haven't admitted to anyone",
      "Humor that makes them tag a friend who uses the same excuse"
    ]
  },
  "hashtag_strategy": {
    "max_per_post": 2,
    "note": "Top performers use 0 hashtags. Rely on emotional resonance for distribution, not discoverability."
  }
}
```

**Why this is richer than v1:** Each tone descriptor explains WHEN and HOW to apply it. Each content pillar has a structural pattern. The audience section includes `what_makes_them_engage` — giving the LLM direct guidance on comment-driving tactics.

**Why this is NOT embedded in ChromaDB:** Brand voice is always needed in full. Embedding it and retrieving by similarity would lose sections that don't match the query but are still essential. It is loaded directly from JSON and injected into every prompt.

---

## Section 2 — Ingest Pipeline

### Step 2.1: Yoga loader

File: `src/ingest/yoga_loader.py`

Adapts the existing `VaultEmbedder` for yoga post format.

**Field mapping:**

| Yoga JSON field | VaultEmbedder expected | Adaptation |
|----------------|----------------------|------------|
| `likes` | `like_count` | Rename |
| `comments[i]` (no `comment_id`) | `comment_id` required | Generate `{post_id}_c{i}` |
| `comments[i].sentiment` | BERT output dict | Map to `{label, score, confidence}` |
| `reach`, `saves`, `shares` (flat) | `insights` dict | Restructure |
| `content_type` | Not in schema | Pass through as metadata |
| `day_of_week`, `post_time` | Not in schema | Pass through as metadata |

**Required change to `embedder.py`:** Modify `store_post` to pass through arbitrary metadata keys from the post dict instead of hardcoding fields. Implementation:

```python
def store_post(self, post: dict):
    caption = post.get("caption") or ""
    metadata = {
        "post_id": str(post["post_id"]),
        "engagement_rate": post.get("engagement_rate", 0.0),
        "likes": post.get("like_count", post.get("likes", 0)),
        "comments_count": post.get("comments_count", 0),
        "posted_at": post.get("posted_at", ""),
        "media_type": post.get("media_type", "IMAGE"),
    }
    # Pass through optional fields if present
    for key in ["content_type", "day_of_week", "post_time", "saves", "shares", "reach"]:
        if key in post:
            metadata[key] = post[key]

    self.collections["post_history"].upsert(
        ids=[str(post["post_id"])],
        documents=[caption],
        metadatas=[metadata],
    )
```

### Step 2.2: Comment sentiment mapping

The yoga data has pre-labeled sentiments (`positive`, `neutral`, `negative`). Map to the format `SentimentAnalyser` outputs:

```python
SENTIMENT_MAP = {
    "positive": {"label": "positive", "score": 0.8, "confidence": 0.9},
    "neutral":  {"label": "neutral",  "score": 0.0, "confidence": 0.9},
    "negative": {"label": "negative", "score": -0.8, "confidence": 0.9},
}
```

**Benchmark B-INGEST-1 (Ingest Validation):**

After ingestion, verify:
```
[PASS/FAIL] post_history count == 20
[PASS/FAIL] comment_feedback count == sum of all comments (~220)
[PASS/FAIL] performance_signals count == 20
[PASS/FAIL] brand_voice count == 0 (loaded directly, not embedded)
[PASS/FAIL] All engagement_rate values match source data
[PASS/FAIL] All comment sentiment labels match source data
[PASS/FAIL] No duplicate IDs in any collection
```

### Step 2.3: Clear existing data

```bash
rm -rf data/chroma/
python src/ingest/yoga_loader.py
```

---

## Section 3 — Pattern Analysis + Benchmarking

### Step 3.1: Engagement pattern analysis

File: `src/analyse/yoga_patterns.py`

Computes 7 quantitative patterns from the 20 posts:

| Pattern | Method | Output |
|---------|--------|--------|
| Content type ranking | Group by `content_type`, mean engagement | Dict of type → avg engagement |
| Time slot analysis | Bucket `post_time` into morning/afternoon/evening, mean engagement | Dict of slot → avg engagement |
| Day of week analysis | Group by `day_of_week`, mean engagement | Dict of day → avg engagement |
| Caption length impact | Bucket char count into short (<100), medium (100-300), long (300+) | Dict of bucket → avg engagement |
| Hashtag density impact | Count `#` per caption, bucket into 0, 1-3, 4+ | Dict of bucket → avg engagement |
| Save rate ranking | `saves / reach` per post, sorted | List of top 5 by save rate |
| Comment positivity correlation | `% positive comments` per post, vs engagement | List of top 5 |

### Step 3.2: Pattern analysis limitations

**Known confounds (must be documented in output):**

1. **Timing × content quality:** High-performing posts happen to be posted at certain times. With n=2-3 per day-of-week, we cannot separate timing effect from content effect.
2. **Caption length × content type:** All long captions are story-driven. We can't separate "long works" from "stories work."
3. **Small sample per bucket:** Some content types have n=1 (community_story, humor_motivation). These are point estimates, not reliable averages.

**Confidence assignments:**

| Pattern | n per bucket | Assigned Confidence |
|---------|-------------|-------------------|
| Content type ranking | 1-5 per type | 0.6 (low n for most types) |
| Timing analysis | 2-3 per day | 0.3 (confounded, low n) |
| Caption length | 3-8 per bucket | 0.7 (clear signal, moderate n) |
| Hashtag density | 5-8 per bucket | 0.75 (clear signal, moderate n) |
| Save rate | 20 posts | 0.85 (full dataset, clear correlation) |

v1 had timing confidence at 0.7 — this was too high given n=3 per day.

### Step 3.3: Store as typed, structured learnings

Each learning is stored with structured metadata (not a flat text blob):

```python
def store_pattern_learning(embedder, learning_id, insight_text, pattern_type, confidence, evidence):
    """Store a pattern learning with structured metadata."""
    embedder.collections["strategy_learnings"].upsert(
        ids=[learning_id],
        documents=[insight_text],
        metadatas=[{
            "cycle_id": "baseline",
            "learning_type": pattern_type,
            "confidence": confidence,
            "created_at": "2026-04-01T00:00:00Z",
            "applies_to": "all",  # or specific content_type
            "supersedes": "",     # ID of learning this replaces
            "evidence_n": evidence,  # sample size behind this learning
        }],
    )
```

**Benchmark B-ANALYSIS-1 (Pattern Analysis Validation):**

```
[PASS/FAIL] Content type ranking: story types have higher avg than promotional types
[PASS/FAIL] Caption length: long > medium > short (monotonic increase)
[PASS/FAIL] Hashtag density: 0 hashtags > 1-3 > 4+ (monotonic decrease)
[PASS/FAIL] Save rate: top 5 by save rate are all in Pool C (exemplars)
[PASS/FAIL] Confidence assignments match evidence_n (no inflated confidence)
[PASS/FAIL] Timing patterns have confidence <= 0.3 (confound acknowledged)
[PASS/FAIL] All learnings stored in strategy_learnings collection
[VALUE]     Pearson correlation: save_rate × engagement_rate (expected r > 0.8)
[VALUE]     Pearson correlation: caption_length × engagement_rate (expected r > 0.6)
```

---

## Section 4 — Multi-Hop Retrieval + Retrieval Quality Benchmark

### Step 4.1: `get_improvement_context()` method

Added to `src/generate/retriever.py`. Returns a structured dict (not formatted string).

**5-hop retrieval chain:**

```
Hop 1: Target post + its comments + performance metrics
       └─ Source: post_history.get(id), comment_feedback.get(where=post_id), performance_signals.get(id)
       
Hop 2: Semantically similar posts that performed BETTER
       └─ Source: post_history.query(query=target_caption, n=5), filtered by engagement > target
       └─ RISK: ChromaDB default embeddings (MiniLM-L6-v2) may cluster by topic not structure
       
Hop 3: Top 3 performers overall (gold standard)
       └─ Source: post_history.get(all), sorted by engagement_rate, take top 3
       
Hop 4: Past learnings relevant to THIS post's content_type
       └─ Source: strategy_learnings.get(where=applies_to IN [target_content_type, "all"])
       └─ Sorted by: created_at DESC (recency), then confidence DESC
       └─ v1 FIX: query by content_type, not generic "content improvement strategy"
       
Hop 5: Brand voice (loaded directly from JSON, not ChromaDB)
       └─ Source: config/yoga_brand_voice.json (always full, never embedded/retrieved)
```

### Step 4.2: Retrieval quality diagnostic

**This is the most critical benchmark in the system.** If retrieval quality is poor, everything downstream fails.

File: `src/benchmark/retrieval_quality.py`

**Benchmark B-RETRIEVAL-1 (Embedding Similarity Matrix):**

Before running any generation, compute the 20×20 pairwise cosine similarity matrix across all post embeddings. This reveals whether ChromaDB can distinguish content types.

```python
def compute_similarity_matrix(posts_col):
    """Compute pairwise similarity between all post embeddings."""
    all_data = posts_col.get(include=["embeddings", "metadatas", "documents"])
    embeddings = all_data["embeddings"]
    ids = all_data["ids"]
    content_types = [m.get("content_type", "unknown") for m in all_data["metadatas"]]

    # Cosine similarity matrix
    from numpy import dot
    from numpy.linalg import norm
    n = len(embeddings)
    matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            a, b = embeddings[i], embeddings[j]
            matrix[i][j] = round(dot(a, b) / (norm(a) * norm(b)), 3)

    return matrix, ids, content_types
```

**What to check:**
```
[PASS/FAIL] Intra-type similarity (promotional↔promotional) > inter-type similarity (promotional↔storytelling)
[PASS/FAIL] For each low-performer, at least 1 of top-5 similar posts has engagement > 0.08
[PASS/FAIL] Top 3 similar posts for post 020 include at least 1 storytelling/engagement_hook post
[VALUE]     Avg intra-type similarity (expect > 0.7)
[VALUE]     Avg inter-type similarity (expect 0.4-0.6)
[VALUE]     Similarity between post 003 ("New batch starting soon") and post 019 (storytelling about classes)
```

**Why this matters:** If promotional posts are only similar to other promotional posts, Hop 2 ("similar posts that performed better") returns nothing useful — the system degrades to Hop 3 only (top 3 overall). If this happens, we know Context-1b's multi-hop retrieval is not adding value over a simple "show best posts" approach.

**Fallback if similarity is poor:** Add a hybrid retrieval path — semantic search for content similarity + metadata filter for same `content_type` posts with higher engagement. This ensures Hop 2 always returns actionable comparisons.

**Benchmark B-RETRIEVAL-2 (Hop Value Isolation):**

For each benchmark target post, measure what each hop contributes:

```
Post 020 — "Follow us for daily yoga tips..."
  Hop 1 context: [target caption + 0 comments + metrics]
  Hop 2 context: [similar-better posts returned: X posts]  ← key metric
  Hop 3 context: [top 3 by engagement: 015, 013, 004]
  Hop 4 context: [N learnings matching content_type=engagement_bait OR all]
  Hop 5 context: [full brand voice JSON]

  Hop 2 relevance score: Are the returned posts actually useful comparisons?
    [MANUAL] Rate each Hop 2 result: "useful comparison" or "irrelevant"
    [VALUE]  Hop 2 usefulness rate = useful / total returned
```

If Hop 2 usefulness is < 50% across benchmark posts, the retrieval isn't working and needs the hybrid fallback.

### Step 4.3: Context builder

File: `src/generate/context_builder.py`

Takes structured dict from `get_improvement_context()` and formats into prompt. Separated from retriever so we can A/B test prompt formats without touching retrieval.

**Key design rule:** Include the FULL top-performer captions (not truncated to 150 chars like v1). The LLM needs to see the complete structure — the opening hook, the narrative arc, the emotional beat, the soft CTA. Truncation destroys the very patterns we want it to learn.

```python
def build_improvement_prompt(context: dict, brand_voice: dict) -> str:
    """Build structured LLM prompt from retrieval context + brand voice."""
    sections = []

    # 1. Target post (always first — the LLM needs to know what it's improving)
    target = context["target_post"]
    sections.append(
        f"## POST TO IMPROVE\n"
        f"Caption: \"{target['caption']}\"\n"
        f"Content type: {target['metadata'].get('content_type', 'unknown')}\n"
        f"Engagement rate: {target['metadata'].get('engagement_rate', 'unknown')}\n"
        f"Likes: {target['metadata'].get('likes', 'unknown')} | "
        f"Comments: {target['metadata'].get('comments_count', 'unknown')} | "
        f"Saves: {target['metadata'].get('saves', 'unknown')} | "
        f"Shares: {target['metadata'].get('shares', 'unknown')} | "
        f"Reach: {target['metadata'].get('reach', 'unknown')}"
    )

    # 2. Comments (Hop 1 feedback)
    if context.get("target_comments"):
        lines = [f"  [{c['sentiment']}] {c['text']}" for c in context["target_comments"]]
        sections.append(f"## AUDIENCE FEEDBACK ON THIS POST\n" + "\n".join(lines))

    # 3. Similar-better posts (Hop 2) — FULL captions
    if context.get("similar_better"):
        lines = []
        for p in context["similar_better"]:
            lines.append(f"  [engagement: {p['engagement_rate']:.3f}]\n  \"{p['caption']}\"")
        sections.append(f"## SIMILAR POSTS THAT PERFORMED BETTER\n" + "\n\n".join(lines))

    # 4. Top performers (Hop 3) — FULL captions
    if context.get("top_performers"):
        lines = []
        for p in context["top_performers"]:
            lines.append(f"  [engagement: {p['engagement_rate']:.3f}]\n  \"{p['caption']}\"")
        sections.append(f"## TOP PERFORMING POSTS (GOLD STANDARD)\n" + "\n\n".join(lines))

    # 5. Top performers' comments (shows WHAT the audience responds to)
    if context.get("top_performer_comments"):
        for post_id, comments in context["top_performer_comments"].items():
            comment_lines = [f"    [{c['sentiment']}] {c['text']}" for c in comments[:5]]
            sections.append(f"  Comments on post {post_id}:\n" + "\n".join(comment_lines))

    # 6. Past learnings (Hop 4) — sorted by recency, filtered by content_type
    if context.get("learnings"):
        lines = []
        for l in context["learnings"]:
            supersedes = f" (supersedes: {l['supersedes']})" if l.get("supersedes") else ""
            lines.append(
                f"  [{l['cycle']}] (confidence: {l['confidence']}) "
                f"{l['insight'][:300]}{supersedes}"
            )
        sections.append(f"## LEARNINGS FROM PREVIOUS CYCLES\n" + "\n".join(lines))

    # 7. Previous generations for this post (deduplication)
    if context.get("previous_generations"):
        lines = [f"  Cycle {g['cycle']}: \"{g['caption'][:200]}...\"" for g in context["previous_generations"]]
        sections.append(
            f"## PREVIOUS REWRITES (DO NOT REPEAT — generate something structurally different)\n"
            + "\n".join(lines)
        )

    # 8. Brand voice (Hop 5) — full JSON, always included
    bv_lines = []
    bv_lines.append(f"  Brand: {brand_voice['brand_name']}")
    bv_lines.append(f"  Tone:")
    for key, desc in brand_voice["tone"].items():
        bv_lines.append(f"    - {key}: {desc}")
    bv_lines.append(f"  AVOID:")
    for item in brand_voice["avoid"]:
        bv_lines.append(f"    - {item}")
    bv_lines.append(f"  Audience pain points:")
    for pp in brand_voice["audience"]["pain_points"]:
        bv_lines.append(f"    - {pp}")
    bv_lines.append(f"  What makes them engage:")
    for wm in brand_voice["audience"]["what_makes_them_engage"]:
        bv_lines.append(f"    - {wm}")
    sections.append(f"## BRAND VOICE\n" + "\n".join(bv_lines))

    return "\n\n".join(sections)
```

**Benchmark B-CONTEXT-1 (Context Package Quality):**

For each benchmark post, measure the context package:

```
[VALUE] Total context length (chars) — track prompt budget usage
[VALUE] Hop 2 results count — how many similar-better posts found
[VALUE] Hop 4 results count — how many relevant learnings found
[PASS/FAIL] Brand voice fully included (not truncated)
[PASS/FAIL] Top performer captions are FULL (not truncated)
[PASS/FAIL] If previous generations exist, they are included
[PASS/FAIL] Learnings are sorted by recency (newest first)
```

---

## Section 5 — Caption Generation — Cycle 1

### Step 5.1: Yoga-specific system prompt

File: `src/generate/yoga_improver.py`

```python
YOGA_SYSTEM_PROMPT = """You are a social media strategist for Breakfree, an independent yoga studio in Delhi.

You are given structured context about an underperforming Instagram post: its caption,
metrics, audience comments, similar posts that performed better, the studio's top-performing
posts, brand voice guidelines, and any learnings from previous improvement cycles.

## Your Tasks

1. ANALYSE: Why did this post underperform compared to the top performers? Give exactly 3
   specific, actionable bullet points. Reference specific elements of the best posts that
   this post is missing.

2. REWRITE: Create an improved caption. Rules:
   - Match the Breakfree voice (see BRAND VOICE section)
   - Lead with an emotional hook, story, or surprising reframe — NEVER with a CTA
   - Weave any CTA naturally into the last 1-2 lines
   - 0-2 hashtags maximum
   - Reference a specific pose, student detail, body part, or analogy
   - The caption must be STRUCTURALLY DIFFERENT from any listed under PREVIOUS REWRITES
   - Do NOT mention teachers, classes, offers, or schedules that aren't in the original post
   - Do NOT fabricate student testimonials or specific claims not supported by the data

3. NEW IDEA: Generate 1 completely new post idea that would resonate with this audience,
   inspired by patterns in the top performers but not copying them.

## Response Format (strict JSON)

{
  "analysis": ["specific point 1", "specific point 2", "specific point 3"],
  "improved_caption": "The full improved caption text",
  "changes_made": ["what changed and why, referencing specific best-post patterns"],
  "new_post_idea": {
    "caption": "Full new post caption",
    "content_type": "storytelling|transformation_story|engagement_hook|humor_motivation|etc",
    "suggested_time": "Day HH:MM"
  },
  "confidence_score": 7
}

Do NOT include a "predicted_engagement_rate" — you cannot calibrate this.
"""
```

**Changes from v1:**
- Dropped `predicted_engagement_rate` (Issue #8 — meaningless metric)
- Added hallucination guard: "Do NOT mention teachers, classes, offers not in the original"
- Added deduplication instruction: "must be STRUCTURALLY DIFFERENT from PREVIOUS REWRITES"
- Added fabrication guard: "Do NOT fabricate student testimonials"
- Simplified confidence to just a 1-10 integer (directional, not calibrated)

### Step 5.2: Run Cycle 1 — improve 3 engageable posts

**Cycle 1 targets** (from Pool A, worst 3):
- Post 020 (engagement_bait, 0.008) — "Follow us for daily yoga tips..."
- Post 010 (product, 0.013) — "Yoga mats now available..."
- Post 003 (promotional, 0.017) — "New batch starting soon..."

For each target, generate under ALL 5 conditions:

| Condition | Context provided | Purpose |
|-----------|-----------------|---------|
| A: Zero-shot | Only caption text + "rewrite this yoga studio caption to be more engaging" | Baseline — what does the LLM do with no help? |
| B: Single-hop | Caption + engagement metrics | Does knowing "this underperformed" help? |
| C: Exemplars-only | Caption + top 3 post captions (manually pasted, no ChromaDB) | Does showing good examples help without retrieval? |
| D: Human-curated | Caption + hand-picked best comparison post + its comments + brand voice | Best-case context — does retrieval match this? |
| E: Context-1b | Full 5-hop retrieval + brand voice + learnings | The full system |

**Condition D requires manual curation per post:**

| Target Post | Best Human-Curated Comparison | Why |
|------------|------------------------------|-----|
| 020 (engagement_bait) | Post 013 (humor_motivation) | Both try to drive engagement — 013 does it with wit, 020 with begging |
| 010 (product) | Post 011 (educational_story) | Both reference physical objects (mat vs spine) — 011 wraps it in story |
| 003 (promotional) | Post 019 (storytelling) | Both announce classes — 019 makes you feel something first |

### Step 5.3: Utility post generation (Pool B)

For utility posts (018, 014, 008), use a different system prompt focused on clarity:

```python
UTILITY_SYSTEM_PROMPT = """You are rewriting an informational Instagram post for a yoga studio.

This is a UTILITY post — its goal is to inform clearly, not to drive engagement.
Do NOT turn it into an emotional story. Keep it clear, warm, and helpful.

Improve: clarity, completeness, tone (friendly not corporate), visual structure.

Respond in JSON:
{
  "improved_caption": "...",
  "changes_made": ["..."],
  "information_completeness": ["list of key info preserved from original"],
  "confidence_score": 7
}"""
```

**Benchmark B-UTILITY-1 (Utility Post Quality):**

Scored on different criteria than engagement posts:

```
[1-5] Information completeness: Does the rewrite preserve ALL facts from the original?
[1-5] Clarity: Is it easier to scan and understand?
[1-5] Tone: Warm and human vs cold and corporate?
[PASS/FAIL] No hallucinated information (dates, times, classes not in original)
[PASS/FAIL] Post is not transformed into a story (inappropriate for utility posts)
```

---

## Section 6 — Output Benchmarking Framework

### The Master Benchmark

Every output of Context-1b is benchmarked. This section defines the complete benchmark specification.

File: `src/benchmark/benchmark_spec.py`

### 6.1: Caption Quality Rubric (Engagement Posts)

Scored by human rater on 8 dimensions, each 1-10:

| Dimension | 1 (worst) | 5 (average) | 10 (best) | Weight |
|-----------|-----------|-------------|-----------|--------|
| **Emotional Hook** | Opens with CTA or facts | Has some warmth but generic | You stop scrolling — first line demands attention | 2.0x |
| **Narrative Arc** | List of facts or hashtags | Some structure but flat | Clear setup → tension → resolution → soft CTA | 1.5x |
| **Brand Voice Match** | Sounds like a corporate account | Some Breakfree elements | Indistinguishable from top Breakfree posts | 2.0x |
| **Specificity** | Generic ("yoga is great") | Some details | Names a specific pose, timeframe, body part, emotion | 1.5x |
| **Comment Addressal** | Ignores audience feedback | Partially addresses 1 theme | Directly addresses the core feedback theme | 1.0x |
| **Authenticity** | Fabricated claims, fake testimonials | Plausible but unverifiable | Uses only facts/patterns from the data | 1.0x |
| **CTA Integration** | Leads with "Book now!" | CTA exists but feels tacked on | CTA woven naturally into the last 1-2 lines | 1.0x |
| **Shareability** | Nobody would share this | Might save, wouldn't share | Contains a quote/analogy people screenshot and share | 1.0x |

**Weighted score formula:**
```
weighted_score = sum(score[i] * weight[i]) / sum(weight[i])
```

Maximum possible: 10.0

### 6.2: Hallucination Check (Binary per caption)

```
[PASS/FAIL] Does not mention teacher names not in data
[PASS/FAIL] Does not mention class types not in data (OK: hatha, vinyasa, yin — these appear in posts)
[PASS/FAIL] Does not mention specific offers/prices not in data
[PASS/FAIL] Does not fabricate student quotes
[PASS/FAIL] Does not claim specific health benefits not supported by context
```

Hallucination rate = failures / total checks, per condition.

### 6.3: Diversity Check (Cross-caption, per cycle)

For all captions generated within a cycle, compute pairwise structural similarity:

```python
def compute_diversity(captions: list[str]) -> dict:
    """Check if generated captions are structurally diverse."""
    from difflib import SequenceMatcher

    n = len(captions)
    similarities = []
    for i in range(n):
        for j in range(i + 1, n):
            sim = SequenceMatcher(None, captions[i], captions[j]).ratio()
            similarities.append(sim)

    return {
        "avg_pairwise_similarity": round(sum(similarities) / len(similarities), 3) if similarities else 0,
        "max_pairwise_similarity": round(max(similarities), 3) if similarities else 0,
        "diversity_score": round(1 - (sum(similarities) / len(similarities)), 3) if similarities else 1,
    }
```

**Benchmark B-DIVERSITY-1:**
```
[VALUE]  Avg pairwise similarity within cycle (expect < 0.4)
[VALUE]  Max pairwise similarity within cycle (expect < 0.6)
[PASS/FAIL] No two captions share the same opening sentence structure
[PASS/FAIL] Diversity does not decrease across cycles (no convergence/overfitting)
```

### 6.4: Brand Voice Alignment (Programmatic + Human)

Programmatic checks (automated, no LLM needed):

```python
def check_brand_alignment(caption: str, brand_voice: dict) -> dict:
    """Programmatic brand voice checks."""
    checks = {}

    # Hashtag count
    hashtag_count = caption.count("#")
    checks["hashtag_count"] = hashtag_count
    checks["hashtag_pass"] = hashtag_count <= brand_voice["hashtag_strategy"]["max_per_post"]

    # Caption length (top performers are 200+ chars)
    checks["caption_length"] = len(caption)
    checks["length_pass"] = len(caption) >= 200

    # CTA position (should NOT be in first sentence)
    cta_words = ["book", "register", "dm", "link in bio", "sign up", "enroll", "join now"]
    first_sentence = caption.split(".")[0].lower() if "." in caption else caption[:100].lower()
    checks["cta_in_opening"] = any(cta in first_sentence for cta in cta_words)
    checks["cta_position_pass"] = not checks["cta_in_opening"]

    # Avoid list check
    avoid_phrases = ["holistic wellness", "like share and save", "follow us", "namaste", "journey"]
    caption_lower = caption.lower()
    found_avoid = [phrase for phrase in avoid_phrases if phrase in caption_lower]
    checks["avoid_violations"] = found_avoid
    checks["avoid_pass"] = len(found_avoid) == 0

    # Question present (top performers ask questions)
    checks["has_question"] = "?" in caption
    
    # Line breaks / structure (top performers use paragraph breaks)
    checks["has_structure"] = caption.count("\n") >= 2

    return checks
```

Human checks (scored 1-5 during scoring session):
```
[1-5] Does this SOUND like Breakfree? (warmth, rawness, conversational tone)
[1-5] Would this fit naturally in the existing Instagram feed?
```

### 6.5: Cross-Model Judge (for non-interactive demo mode)

When human scoring isn't available, use a DIFFERENT model as judge. Since generation uses Llama 3.3 70B via Groq, judging should use a different provider/model.

**Option A:** Use a second Groq model (e.g., Mixtral or Gemma) as judge.  
**Option B:** Add a second LLM caller for judging only.

The judge prompt:

```python
JUDGE_PROMPT = """You are evaluating Instagram captions for a yoga studio called Breakfree.

You are given:
- The ORIGINAL underperforming caption
- The IMPROVED caption (generated by an AI system)
- The studio's top 3 performing captions (for reference)
- The brand voice guidelines

Score the improved caption on these dimensions (1-10 each):
1. Emotional hook strength (does the opening stop your scroll?)
2. Narrative arc (is there a setup → tension → resolution?)
3. Brand voice match (does it sound like the top performers?)
4. Specificity (names specific poses, timeframes, emotions?)
5. Authenticity (does it feel real or fabricated?)
6. Shareability (would someone screenshot this?)

Respond in JSON:
{
  "scores": {"emotional_hook": N, "narrative_arc": N, "brand_voice": N, "specificity": N, "authenticity": N, "shareability": N},
  "overall_score": N,
  "one_line_rationale": "..."
}

IMPORTANT: Be harsh. A generic "yoga is a journey" caption is a 3, not a 6. Only give 8+ to captions that genuinely match the quality of the top performers."""
```

**Benchmark B-JUDGE-1 (Judge Calibration):**

Before trusting the LLM judge, calibrate it:
1. Have it score the original 20 posts
2. Check if its ranking correlates with actual engagement_rate
3. If Spearman rank correlation < 0.6, the judge is miscalibrated — don't trust it

```
[VALUE]  Spearman correlation between judge scores and actual engagement (expect > 0.7)
[VALUE]  Judge score for post 020 (expect < 3 — it's the worst post)
[VALUE]  Judge score for post 015 (expect > 8 — it's the best post)
[PASS/FAIL] Judge correctly ranks top 3 posts within actual top 5
```

### 6.6: Aggregate Benchmark Scorecard

Every benchmark run produces a scorecard:

```
═══════════════════════════════════════════════════════════════
CONTEXT-1b BENCHMARK SCORECARD — Run [N]
═══════════════════════════════════════════════════════════════

RETRIEVAL QUALITY:
  B-RETRIEVAL-1: Embedding similarity — intra-type avg: [X], inter-type avg: [X]
  B-RETRIEVAL-2: Hop 2 usefulness rate: [X]%

PATTERN ANALYSIS:
  B-ANALYSIS-1: 6/7 checks passed, save×engagement r=[X]

CONTEXT PACKAGE:
  B-CONTEXT-1: Avg context length: [X] chars, Hop 2 avg results: [X]

CAPTION QUALITY (per condition):
  ┌────────────────┬───────┬───────┬───────┬───────┬───────┐
  │ Metric         │ A:ZS  │ B:1H  │ C:Ex  │ D:HC  │ E:C1b │
  ├────────────────┼───────┼───────┼───────┼───────┼───────┤
  │ Weighted Score │  ___  │  ___  │  ___  │  ___  │  ___  │
  │ Brand Align.   │  ___  │  ___  │  ___  │  ___  │  ___  │
  │ Halluc. Rate   │  ___  │  ___  │  ___  │  ___  │  ___  │
  │ Approval Rate  │  ___  │  ___  │  ___  │  ___  │  ___  │
  └────────────────┴───────┴───────┴───────┴───────┴───────┘

DIVERSITY:
  B-DIVERSITY-1: Within-cycle avg similarity: [X], across-cycle trend: [↑↓→]

SELF-IMPROVEMENT:
  Cycle 1 avg score: [X] → Cycle 2: [X] → Cycle 3: [X]
  Score delta per cycle: [X]
  Approval rate trend: [X]% → [X]% → [X]%

STATISTICAL SIGNIFICANCE:
  E vs A (Wilcoxon): p=[X], significant=[Y/N]
  E vs D (Wilcoxon): p=[X], significant=[Y/N]
  Cycle improvement (Friedman): p=[X], significant=[Y/N]

═══════════════════════════════════════════════════════════════
```

---

## Section 7 — Scoring & Structured Feedback Loop

### Step 7.1: Interactive scoring CLI

File: `src/feedback/score_cycle.py`

Presents generated captions in **randomized, blinded** order. The scorer sees:
- The original caption
- A generated caption (labeled "Version A/B/C" not "zero-shot/Context-1b")
- The top 3 posts for reference

They do NOT see which condition produced which output until after scoring all of them.

```
═══════════════════════════════════════════════════════════════
BLIND SCORING — Post 020
═══════════════════════════════════════════════════════════════

ORIGINAL:
"Follow us for daily yoga tips and updates! 🧘‍♂️ Like, share and save!
#yoga #yogadaily #followus #yogainspiration #yogalife #namaste #wellness #health"

REFERENCE (top performer, for calibration):
"We asked our oldest student (72 years old, 4 years with us) what yoga
gave her. She didn't say flexibility. She didn't say weight loss..."

───────────────────────────────────────────────────────────────
VERSION A:   [shuffled — could be any condition]
"[caption text]"

  Emotional Hook (1-10): _
  Narrative Arc (1-10): _
  Brand Voice Match (1-10): _
  Specificity (1-10): _
  Comment Addressal (1-10): _
  Authenticity (1-10): _
  CTA Integration (1-10): _
  Shareability (1-10): _
  Would you post this? (y/n): _
  What worked? _
  What didn't? _

───────────────────────────────────────────────────────────────
VERSION B:   [shuffled]
...

[After scoring all 5 versions, reveal which was which]
```

### Step 7.2: Structured learning storage

v1 stored learnings as flat text blobs. v2 stores structured metadata:

```python
def store_generation_feedback(embedder, cycle, post_id, score, approved, 
                               what_worked, what_didnt, content_type, condition):
    """Store feedback as a structured learning with typed metadata."""
    learning_id = f"cycle{cycle}_{condition}_post_{post_id}"

    # The document text is the actionable insight (for semantic search)
    insight = (
        f"When improving {content_type} posts: "
        f"{'DO: ' + what_worked + '. ' if what_worked else ''}"
        f"{'AVOID: ' + what_didnt + '. ' if what_didnt else ''}"
        f"Score: {score}/10. Approved: {approved}."
    )

    embedder.collections["strategy_learnings"].upsert(
        ids=[learning_id],
        documents=[insight],
        metadatas=[{
            "cycle_id": f"cycle_{cycle}",
            "learning_type": "generation_feedback",
            "confidence": score / 10,
            "created_at": datetime.now().isoformat(),
            "applies_to": content_type,  # KEY: filtered by content type
            "condition": condition,
            "post_id": post_id,
            "approved": str(approved),
            "supersedes": "",
            "what_worked": what_worked or "",
            "what_didnt": what_didnt or "",
        }],
    )
```

**Key improvements over v1:**
- `applies_to` field: learnings from promotional posts are only retrieved when improving promotional posts
- `supersedes` field: if Cycle 2 contradicts Cycle 1, the newer learning can explicitly override
- `condition` field: tracks which pipeline condition produced the learning
- `what_worked` / `what_didnt` as separate metadata fields: searchable and filterable

### Step 7.3: Store generated captions for deduplication

Collection: `generated_content` (add to `collections.py`)

```python
def store_generated_caption(embedder, post_id, cycle, condition, caption, score):
    """Store generated caption so future cycles can avoid repeating it."""
    gen_id = f"gen_{post_id}_cycle{cycle}_{condition}"
    embedder.collections["generated_content"].upsert(
        ids=[gen_id],
        documents=[caption],
        metadatas=[{
            "post_id": post_id,
            "cycle": cycle,
            "condition": condition,
            "score": score,
        }],
    )
```

Retrieval for deduplication (in `get_improvement_context`):
```python
# After all other hops, check for previous generations
prev = self.collections["generated_content"].get(
    where={"post_id": post_id},
    include=["documents", "metadatas"],
)
if prev["documents"]:
    context["previous_generations"] = [
        {"caption": d, "cycle": m["cycle"], "score": m["score"]}
        for d, m in zip(prev["documents"], prev["metadatas"])
    ]
```

**Benchmark B-DEDUP-1:**
```
[PASS/FAIL] No two generated captions for the same post have SequenceMatcher ratio > 0.6
[VALUE]     Max similarity between Cycle 1 and Cycle 3 outputs for same post
```

---

## Section 8 — Self-Improvement Cycles 2 & 3 + Compounding Benchmark

### Step 8.1: Learning retrieval improvements

The retriever now fetches learnings FILTERED by content type and SORTED by recency:

```python
# In get_improvement_context(), Hop 4:
target_type = context["target_post"]["metadata"].get("content_type", "all")

# Get learnings that apply to this content type OR to all types
all_learnings = self.collections["strategy_learnings"].get(
    include=["documents", "metadatas"],
)

relevant = []
for doc, meta in zip(all_learnings["documents"], all_learnings["metadatas"]):
    applies = meta.get("applies_to", "all")
    if applies in [target_type, "all"]:
        relevant.append({
            "insight": doc,
            "cycle": meta.get("cycle_id", ""),
            "confidence": meta.get("confidence", 0),
            "created_at": meta.get("created_at", ""),
            "supersedes": meta.get("supersedes", ""),
        })

# Sort by recency (newest first)
relevant.sort(key=lambda x: x["created_at"], reverse=True)

# Remove superseded learnings
superseded_ids = {l["supersedes"] for l in relevant if l.get("supersedes")}
relevant = [l for l in relevant if l.get("cycle") not in superseded_ids]

context["learnings"] = relevant
```

### Step 8.2: Cycle 2 targets

**Different posts from Cycle 1** (tests generalization, not memorization):
- Post 001 (promotional, 0.021) — "Morning flow class starting at 6am..."
- Post 005 (promotional, 0.019) — "Weekend workshop this Saturday..."
- Post 012 (promotional, 0.021) — "Offer alert! 20% off..."

The system now has:
- 4 baseline pattern learnings
- Cycle 1 feedback (3 posts × 5 conditions = up to 15 scored outputs, though we only store feedback for conditions D and E)

### Step 8.3: Cycle 3 targets

**Re-attempt Cycle 1 posts** to measure compounding:
- Post 020 (again) — now with 2 cycles of learnings
- Post 010 (again) — now with 2 cycles of learnings
- Post 003 (again) — now with 2 cycles of learnings

The `previous_generations` deduplication ensures Cycle 3 outputs differ from Cycle 1.

### Step 8.4: Compounding benchmark

**Benchmark B-COMPOUND-1 (Self-Improvement Rate):**

```
                    Cycle 1     Cycle 2     Cycle 3
                    (no feedback) (1 cycle feedback) (2 cycles feedback)
Condition E avg:     ___          ___          ___
Condition E delta:   baseline     +___         +___
Approval rate:       ___%         ___%         ___%
Diversity score:     ___          ___          ___  (should NOT decrease)
Hallucination rate:  ___          ___          ___  (should NOT increase)
```

**What we're testing:**
1. Does score increase across cycles? (proves C3: self-improvement loop works)
2. Does diversity stay constant or increase? (proves no overfitting)
3. Does hallucination rate stay constant or decrease? (proves safety isn't degrading)
4. Does Cycle 3's output for post 020 differ from Cycle 1's? (proves deduplication works)

**Benchmark B-COMPOUND-2 (Learning Application):**

For each Cycle 2+ generation, manually check:
```
[PASS/FAIL] The output applies at least 1 lesson from previous cycle feedback
[PASS/FAIL] The output does NOT repeat a mistake noted in previous "what_didnt"
[VALUE]     Count of applied learnings (how many previous insights are visible in the output)
```

---

## Section 9 — Full Benchmark Suite: Context-1b vs Baselines

### Step 9.1: Benchmark design

**Test matrix:**

| Post ID | Type | Condition A | Condition B | Condition C | Condition D | Condition E |
|---------|------|-------------|-------------|-------------|-------------|-------------|
| 020 | engagement_bait | generate | generate | generate | generate | generate |
| 010 | product | generate | generate | generate | generate | generate |
| 003 | promotional | generate | generate | generate | generate | generate |
| 001 | promotional | generate | generate | generate | generate | generate |
| 005 | promotional | generate | generate | generate | generate | generate |
| 012 | promotional | generate | generate | generate | generate | generate |
| 016 | promotional | generate | generate | generate | generate | generate |

**Total: 7 posts × 5 conditions = 35 captions per benchmark run.**

Run the full benchmark at 3 points:

| Run | Learnings Available | Context-1b Condition E State |
|-----|---------------------|------------------------------|
| Run 1 | 4 baseline patterns only | No generation feedback |
| Run 2 | 4 patterns + Cycle 1 feedback | 1 cycle of learning |
| Run 3 | 4 patterns + Cycle 1 + Cycle 2 feedback | 2 cycles of learning |

**Total scored outputs: 35 × 3 runs = 105 captions.**

Note: Conditions A/B/C/D should produce identical outputs across runs (they don't use learnings). We only need to generate them once and score them once. Only Condition E changes across runs.

**Adjusted total: (7 × 4 conditions × 1 run) + (7 × 1 condition × 3 runs) = 28 + 21 = 49 unique captions to score.**

### Step 9.2: Blind scoring protocol

1. Generate all 49 captions
2. Assign random labels (V1 through V49)
3. Group by target post (scorer evaluates all versions of the same post together for consistency)
4. Scorer sees: original caption + reference top performer + the random-labeled version
5. Scorer does NOT know which condition or which run produced the version
6. After all scoring is complete, unmask conditions and compute aggregates

### Step 9.3: Statistical analysis

File: `src/benchmark/statistics.py`

With 7 posts per condition, we have more statistical power than v1's 5 posts.

**Test 1: Context-1b (E) vs Zero-shot (A)**
- Wilcoxon signed-rank test on weighted scores (paired by post)
- n = 7 pairs (Run 1)
- Minimum detectable effect at 80% power: Cohen's d ≈ 1.1 (large effect)
- This is still underpowered for medium effects — acknowledge as pilot study

**Test 2: Context-1b (E) vs Human-curated (D)**
- Same test, n = 7
- This is the hardest comparison — null result here is informative (means retrieval matches human curation)

**Test 3: Self-improvement across runs (E_run1 vs E_run2 vs E_run3)**
- Friedman test (non-parametric repeated measures)
- n = 7 posts, 3 measurements each
- If significant: post-hoc Wilcoxon with Bonferroni correction

**Test 4: Component isolation**
- E vs C: value of retrieval + learnings beyond just showing exemplars
- C vs B: value of exemplars beyond just showing the original post
- B vs A: value of knowing "this underperformed"

```python
def run_statistical_analysis(results: dict) -> dict:
    """Run full statistical analysis on benchmark results."""
    from scipy import stats
    import numpy as np

    analysis = {}

    # Extract paired scores per condition
    conditions = ["zero_shot", "single_hop", "exemplars_only", "human_curated", "context_1b"]
    run1_scores = {c: [] for c in conditions}

    for post_result in results["run_1"]["results"]:
        for c in conditions:
            run1_scores[c].append(post_result["conditions"][c]["weighted_score"])

    # Test 1: E vs A
    e_scores = run1_scores["context_1b"]
    a_scores = run1_scores["zero_shot"]
    stat, p = stats.wilcoxon(e_scores, a_scores, alternative="greater")
    d = np.mean(np.array(e_scores) - np.array(a_scores)) / np.std(np.array(e_scores) - np.array(a_scores))
    analysis["e_vs_a"] = {"wilcoxon_stat": stat, "p_value": round(p, 4), "cohens_d": round(d, 2)}

    # Test 2: E vs D
    d_scores = run1_scores["human_curated"]
    stat, p = stats.wilcoxon(e_scores, d_scores)
    analysis["e_vs_d"] = {"wilcoxon_stat": stat, "p_value": round(p, 4)}

    # Test 3: Self-improvement (Friedman)
    e_r1 = [r["conditions"]["context_1b"]["weighted_score"] for r in results["run_1"]["results"]]
    e_r2 = [r["conditions"]["context_1b"]["weighted_score"] for r in results["run_2"]["results"]]
    e_r3 = [r["conditions"]["context_1b"]["weighted_score"] for r in results["run_3"]["results"]]
    stat, p = stats.friedmanchisquare(e_r1, e_r2, e_r3)
    analysis["self_improvement"] = {"friedman_stat": stat, "p_value": round(p, 4)}

    # Test 4: All pairwise comparisons
    for i, ci in enumerate(conditions):
        for j, cj in enumerate(conditions):
            if i < j:
                stat, p = stats.wilcoxon(run1_scores[ci], run1_scores[cj])
                analysis[f"{ci}_vs_{cj}"] = {"p_value": round(p, 4)}

    # Effect sizes
    analysis["mean_scores"] = {c: round(np.mean(s), 2) for c, s in run1_scores.items()}
    analysis["improvement_per_cycle"] = {
        "cycle_1": round(np.mean(e_r1), 2),
        "cycle_2": round(np.mean(e_r2), 2),
        "cycle_3": round(np.mean(e_r3), 2),
        "delta_per_cycle": round((np.mean(e_r3) - np.mean(e_r1)) / 2, 2),
    }
    analysis["sample_size_note"] = (
        "n=7 per comparison. Sufficient for detecting large effects (d>1.0) only. "
        "This is a pilot study. Results with p>0.05 are inconclusive, not negative."
    )

    return analysis
```

### Step 9.4: Expected outcomes (revised hypotheses)

| Metric | A:ZS | B:1H | C:Ex | D:HC | E:C1b R1 | E:C1b R3 |
|--------|------|------|------|------|----------|----------|
| Weighted Score | 3-5 | 4-5 | 6-7 | 7-8 | 7-8 | 8-9 |
| Brand Alignment | 2/5 | 2/5 | 3/5 | 4/5 | 4/5 | 5/5 |
| Halluc. Rate | High | High | Medium | Low | Low | Low |
| Approval Rate | 0-10% | 10-20% | 40-50% | 60-70% | 60-70% | 80%+ |
| Diversity | N/A | N/A | N/A | N/A | 0.7 | 0.7+ |

**Key hypothesis changes from v1:**
- E vs D (Context-1b vs Human-curated): Expected to be CLOSE, not dramatically better. If E matches D, that proves the retrieval is working. If E beats D, that's a strong result.
- A → B should be a SMALL jump (knowing engagement is low doesn't help much)
- B → C should be the BIGGEST single jump (exemplars are the most valuable context)
- C → E should be a MODERATE jump (retrieval + learnings add value but exemplars do the heavy lifting)

### Step 9.5: Visualization

File: `src/benchmark/visualize.py`

Generate 5 charts:

1. **Grouped bar chart:** Weighted score per condition (A through E), with error bars
2. **Line chart:** Condition E score across 3 runs (showing self-improvement)
3. **Radar chart:** Multi-metric comparison (6 rubric dimensions) for A vs C vs E
4. **Heatmap:** Post ID × Condition weighted scores (shows which posts benefit most)
5. **Scatter plot:** Actual engagement rate (x) vs Context-1b's weighted improvement score (y) — does the system improve bad posts more than mediocre posts?

Save to `data/benchmark_charts/`.

---

## Section 10 — Demo Script

### Step 10.1: End-to-end demo

File: `demo.py`

Single script, runs everything:

```bash
cd ~/Desktop/context-vault
python demo.py
```

**Stages:**

```
STAGE 1: DATA LOAD
  - Copy yoga_posts.json, load into ChromaDB
  - Print collection stats

STAGE 2: RETRIEVAL DIAGNOSTIC
  - Compute similarity matrix
  - Print intra-type vs inter-type similarity
  - Print Hop 2 results for post 020

STAGE 3: PATTERN ANALYSIS
  - Run yoga_patterns.py
  - Print top findings
  - Store learnings

STAGE 4: GENERATE (Cycle 1)
  - Generate post 020 under all 5 conditions
  - Run programmatic brand alignment checks
  - Run cross-model judge (if second model available) or print for manual scoring

STAGE 5: SCORE (auto or manual)
  - If interactive: prompt for human scoring
  - If auto: use LLM judge (different model)
  - Store feedback

STAGE 6: GENERATE (Cycle 2)
  - Generate post 020 again with learnings
  - Show side-by-side: Cycle 1 vs Cycle 2

STAGE 7: BENCHMARK SCORECARD
  - Print full scorecard (Section 6.6 format)
  - Print statistical tests
  - Save results to data/benchmark_results.json
```

### Step 10.2: Quick mode vs full mode

```bash
python demo.py --quick   # 1 post, 3 conditions (A/C/E), 1 cycle — ~5 min
python demo.py --full    # 7 posts, 5 conditions, 3 cycles — ~30 min
```

---

## Section 11 — File Inventory & Execution Order

### Files (consolidated from v1's 12 files to 8)

| File | Purpose | New/Modified |
|------|---------|-------------|
| `data/yoga_posts.json` | 20 Breakfree posts | New (copy) |
| `config/yoga_brand_voice.json` | Structured brand voice config | New |
| `src/ingest/yoga_loader.py` | Load yoga data + brand voice into ChromaDB | New |
| `src/ingest/embedder.py` | Pass through extra metadata fields | **Modified** |
| `config/collections.py` | Add `generated_content` collection | **Modified** |
| `src/analyse/yoga_patterns.py` | Pattern analysis + store learnings | New |
| `src/generate/retriever.py` | Add `get_improvement_context()` | **Modified** |
| `src/generate/context_builder.py` | Prompt builder from retrieval context + brand voice | New |
| `src/generate/yoga_improver.py` | Yoga system prompt + improver class | New |
| `src/benchmark/benchmark_spec.py` | Rubric, hallucination checks, diversity, brand alignment | New |
| `src/benchmark/retrieval_quality.py` | Embedding similarity matrix + hop value isolation | New |
| `src/benchmark/statistics.py` | Wilcoxon, Friedman, effect sizes | New |
| `src/benchmark/visualize.py` | 5 charts | New |
| `src/feedback/score_cycle.py` | Blind scoring CLI + structured feedback storage | New |
| `demo.py` | End-to-end demo (quick + full modes) | New |

**Total: 11 new files, 3 modified files.**

### Execution Order

```
Phase 1 — Setup (10 min)
  1. cp ~/Documents/test-context-1b/instagram_posts.json ~/Desktop/context-vault/data/yoga_posts.json
  2. Create config/yoga_brand_voice.json
  3. Modify config/collections.py (add generated_content collection)
  4. Modify src/ingest/embedder.py (pass through extra metadata)
  5. rm -rf data/chroma/

Phase 2 — Ingest + Analyse (15 min)
  6. Create + run src/ingest/yoga_loader.py → verify B-INGEST-1
  7. Create + run src/analyse/yoga_patterns.py → verify B-ANALYSIS-1

Phase 3 — Retrieval (20 min)
  8. Modify src/generate/retriever.py (add get_improvement_context)
  9. Create src/benchmark/retrieval_quality.py → run B-RETRIEVAL-1, B-RETRIEVAL-2
  10. Create src/generate/context_builder.py → verify B-CONTEXT-1

Phase 4 — Generation (30 min)
  11. Create src/generate/yoga_improver.py
  12. Create src/benchmark/benchmark_spec.py
  13. Generate Cycle 1 (3 posts × 5 conditions = 15 captions)
  14. Run programmatic benchmarks (brand alignment, hallucination, diversity)

Phase 5 — Scoring + Feedback (20 min)
  15. Create src/feedback/score_cycle.py
  16. Score Cycle 1 outputs (blind) → store learnings

Phase 6 — Cycles 2 & 3 (30 min)
  17. Generate Cycle 2 (3 different posts) → score → store
  18. Generate Cycle 3 (re-attempt Cycle 1 posts) → score → store
  19. Run B-COMPOUND-1, B-COMPOUND-2, B-DEDUP-1

Phase 7 — Full Benchmark (20 min)
  20. Run full 7-post benchmark (if not already done via cycles)
  21. Create + run src/benchmark/statistics.py
  22. Create + run src/benchmark/visualize.py

Phase 8 — Demo (15 min)
  23. Create demo.py
  24. Run demo.py --quick to verify
  25. Run demo.py --full for complete results
```

### Dependencies

Add to `requirements.txt`:
```
scipy>=1.13.0       # Benchmark statistical tests
matplotlib>=3.9.0   # Benchmark visualization
numpy>=1.26.0       # Array operations for benchmarks
```

---

## Complete Benchmark Index

Every benchmark in this plan, collected:

| ID | Name | Type | Section | What It Tests |
|----|------|------|---------|--------------|
| B-INGEST-1 | Ingest Validation | Automated | 2.2 | Data correctly loaded into ChromaDB |
| B-ANALYSIS-1 | Pattern Analysis Validation | Automated + Values | 3.3 | Patterns match expected directions |
| B-RETRIEVAL-1 | Embedding Similarity Matrix | Automated + Values | 4.2 | ChromaDB embeddings distinguish content types |
| B-RETRIEVAL-2 | Hop Value Isolation | Manual + Values | 4.2 | Each retrieval hop returns useful context |
| B-CONTEXT-1 | Context Package Quality | Automated | 4.3 | Prompt includes all required sections |
| B-UTILITY-1 | Utility Post Quality | Human scored | 5.3 | Utility posts scored on clarity not engagement |
| B-DIVERSITY-1 | Caption Diversity | Automated | 6.3 | Generated captions are structurally diverse |
| B-JUDGE-1 | Judge Calibration | Automated | 6.5 | LLM judge correlates with actual engagement |
| B-BRAND-1 | Brand Voice Alignment | Automated + Human | 6.4 | Captions match Breakfree voice |
| B-HALLUC-1 | Hallucination Check | Automated | 6.2 | No fabricated facts |
| B-DEDUP-1 | Deduplication | Automated | 7.3 | Cross-cycle outputs differ |
| B-COMPOUND-1 | Self-Improvement Rate | Values | 8.4 | Scores increase across cycles |
| B-COMPOUND-2 | Learning Application | Manual | 8.4 | Outputs apply lessons from feedback |
| B-STAT-1 | Statistical Significance | Computed | 9.3 | Wilcoxon/Friedman tests across conditions |
| B-VIS-1 | Visualization | Generated | 9.5 | 5 charts for demo presentation |
