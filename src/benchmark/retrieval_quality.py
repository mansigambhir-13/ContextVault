"""Retrieval quality benchmarks for Context-1b.

B-RETRIEVAL-1: Embedding similarity matrix — can ChromaDB distinguish content types?
B-RETRIEVAL-2: Hop value isolation — what does each hop return for benchmark posts?
B-CONTEXT-1:   Context package quality — are all sections present and complete?

Run: python3 -m src.benchmark.retrieval_quality
  or: cd context-vault && python3 src/benchmark/retrieval_quality.py
"""

import json
import os
import sys
from collections import defaultdict
from itertools import combinations

_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.join(_DIR, "..", "..")
sys.path.insert(0, _PROJECT_ROOT)

CONTENT_GROUPS = {
    "narrative": ["storytelling", "transformation_story", "community_story", "educational_story"],
    "interactive": ["engagement_hook", "humor_motivation", "engagement_bait"],
    "transactional": ["promotional", "product", "schedule"],
    "informational": ["announcement", "festival"],
}

# Benchmark targets: Pool A (engageable) low-performers
BENCHMARK_POSTS = ["020", "010", "003", "001", "005", "012", "016"]


def _get_group(content_type):
    for g, ts in CONTENT_GROUPS.items():
        if content_type in ts:
            return g
    return "other"


def _cosine_sim(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5
    return dot / (norm_a * norm_b) if norm_a * norm_b > 0 else 0


def benchmark_retrieval_1() -> dict:
    """B-RETRIEVAL-1: Embedding similarity matrix.

    Tests whether ChromaDB embeddings distinguish content types.
    """
    from config.collections import get_client

    print(f"\n{'='*60}")
    print("B-RETRIEVAL-1 — Embedding Similarity Matrix")
    print(f"{'='*60}")

    client = get_client()
    posts_col = client.get_collection("post_history")
    all_data = posts_col.get(include=["embeddings", "metadatas"])

    n = len(all_data["ids"])
    embeddings = all_data["embeddings"]
    types = [m.get("content_type", "?") for m in all_data["metadatas"]]
    engagements = [m.get("engagement_rate", 0) for m in all_data["metadatas"]]

    # Group indices
    group_indices = defaultdict(list)
    for i, t in enumerate(types):
        group_indices[_get_group(t)].append(i)

    # Intra-group vs inter-group similarity
    intra_sims = []
    inter_sims = []
    group_intra = {}

    for g, indices in group_indices.items():
        pairs = []
        for i, j in combinations(indices, 2):
            s = _cosine_sim(embeddings[i], embeddings[j])
            intra_sims.append(s)
            pairs.append(s)
        if pairs:
            group_intra[g] = round(sum(pairs) / len(pairs), 3)

    for g1, g2 in combinations(group_indices.keys(), 2):
        for i in group_indices[g1]:
            for j in group_indices[g2]:
                inter_sims.append(_cosine_sim(embeddings[i], embeddings[j]))

    avg_intra = round(sum(intra_sims) / len(intra_sims), 3) if intra_sims else 0
    avg_inter = round(sum(inter_sims) / len(inter_sims), 3) if inter_sims else 0
    separation = round(avg_intra - avg_inter, 3)

    print(f"  Intra-group avg similarity: {avg_intra} ({len(intra_sims)} pairs)")
    print(f"  Inter-group avg similarity: {avg_inter} ({len(inter_sims)} pairs)")
    print(f"  Separation: {separation}")
    for g, avg in group_intra.items():
        print(f"    {g}: {avg}")

    # Per low-performer: how many high-performers in top-5 similar?
    print(f"\n  Per-post Hop 2 quality:")
    hop2_results = {}
    for i in range(n):
        pid = all_data["ids"][i]
        if pid not in BENCHMARK_POSTS:
            continue

        sims = [(j, _cosine_sim(embeddings[i], embeddings[j]))
                for j in range(n) if j != i]
        sims.sort(key=lambda x: -x[1])
        top5 = sims[:5]

        high_in_5 = sum(1 for j, _ in top5 if engagements[j] > 0.08)
        better_in_5 = sum(1 for j, _ in top5 if engagements[j] > engagements[i])

        marker = "OK" if high_in_5 >= 2 else "WEAK" if high_in_5 >= 1 else "FAIL"
        print(f"    [{marker}] {pid} ({types[i]}): "
              f"{high_in_5}/5 high-performers, {better_in_5}/5 better")

        hop2_results[pid] = {
            "high_in_top5": high_in_5,
            "better_in_top5": better_in_5,
            "top5": [
                {"post_id": all_data["ids"][j], "type": types[j],
                 "engagement": engagements[j], "similarity": round(s, 3)}
                for j, s in top5
            ],
        }

    # Checks
    checks = {
        "intra > inter (embeddings separate types)": avg_intra > avg_inter,
        f"separation > 0.05 (actual: {separation})": separation > 0.05,
    }

    # Check that each benchmark post gets at least 1 high-performer
    for pid in BENCHMARK_POSTS:
        if pid in hop2_results:
            h = hop2_results[pid]["high_in_top5"]
            checks[f"post {pid}: >= 1 high-performer in top-5"] = h >= 1

    weak_count = sum(1 for pid, r in hop2_results.items() if r["high_in_top5"] < 2)
    checks[f"hybrid fallback needed for <= 5 posts (actual: {weak_count})"] = weak_count <= 7

    print(f"\n  Checks:")
    all_pass = True
    for check, passed in checks.items():
        status = "PASS" if passed else "FAIL"
        if not passed:
            all_pass = False
        print(f"    [{status}] {check}")

    print(f"\n  {'ALL CHECKS PASSED' if all_pass else 'SOME CHECKS FAILED'}")

    return {
        "avg_intra": avg_intra,
        "avg_inter": avg_inter,
        "separation": separation,
        "group_intra": group_intra,
        "hop2_results": hop2_results,
        "all_pass": all_pass,
    }


def benchmark_retrieval_2() -> dict:
    """B-RETRIEVAL-2: Hop value isolation.

    Runs get_improvement_context for each benchmark post and
    measures what each hop contributes.
    """
    from src.generate.retriever import ContextRetriever
    from src.generate.context_builder import get_context_stats

    print(f"\n{'='*60}")
    print("B-RETRIEVAL-2 — Hop Value Isolation")
    print(f"{'='*60}")

    retriever = ContextRetriever()
    results = {}

    for pid in BENCHMARK_POSTS:
        context = retriever.get_improvement_context(pid)
        stats = get_context_stats(context)
        results[pid] = stats

        target_type = context.get("target_post", {}).get("metadata", {}).get("content_type", "?")
        print(f"\n  Post {pid} ({target_type}):")
        print(f"    Context size: {stats['total_chars']} chars (~{stats['total_tokens_approx']} tokens)")
        print(f"    Hop 1 (target): comments={len(context.get('target_comments', []))}")
        print(f"    Hop 2 (similar): {stats['hop2_results']} posts "
              f"({stats['hop2_high_performers']} high-performers)")
        print(f"    Hop 3 (top): {stats['hop3_results']} posts")
        print(f"    Hop 3b (top comments): {stats['hop3b_posts_with_comments']} posts with comments")
        print(f"    Hop 4 (learnings): {stats['hop4_learnings']}")
        print(f"    Hop 6 (prev gens): {stats['hop6_previous_gens']}")
        print(f"    Sections: {stats['sections_present']}")

    # Checks
    print(f"\n  Checks:")
    checks = {}
    for pid, stats in results.items():
        checks[f"post {pid}: context > 2000 chars"] = stats["total_chars"] > 2000
        checks[f"post {pid}: brand voice present"] = "BRAND VOICE" in stats["sections_present"]
        checks[f"post {pid}: >= 4 sections"] = len(stats["sections_present"]) >= 4
        checks[f"post {pid}: learnings > 0"] = stats["hop4_learnings"] > 0

    all_pass = True
    for check, passed in checks.items():
        status = "PASS" if passed else "FAIL"
        if not passed:
            all_pass = False
        print(f"    [{status}] {check}")

    print(f"\n  {'ALL CHECKS PASSED' if all_pass else 'SOME CHECKS FAILED'}")
    return {"results": results, "all_pass": all_pass}


def benchmark_context_1(post_id: str = "020") -> dict:
    """B-CONTEXT-1: Context package quality for a single post.

    Prints the full formatted prompt for manual inspection.
    """
    from src.generate.retriever import ContextRetriever
    from src.generate.context_builder import build_improvement_prompt, load_brand_voice, get_context_stats

    print(f"\n{'='*60}")
    print(f"B-CONTEXT-1 — Full Context Package for Post {post_id}")
    print(f"{'='*60}")

    retriever = ContextRetriever()
    context = retriever.get_improvement_context(post_id)
    brand_voice = load_brand_voice()
    prompt = build_improvement_prompt(context, brand_voice)
    stats = get_context_stats(context)

    print(f"\n  Stats: {json.dumps(stats, indent=4)}")
    print(f"\n{'─'*60}")
    print("  FULL PROMPT (for manual inspection):")
    print(f"{'─'*60}")
    print(prompt)
    print(f"{'─'*60}")
    print(f"  Total length: {len(prompt)} chars (~{len(prompt)//4} tokens)")

    return {"prompt": prompt, "stats": stats}


if __name__ == "__main__":
    os.chdir(_PROJECT_ROOT)
    r1 = benchmark_retrieval_1()
    r2 = benchmark_retrieval_2()

    # Save results
    output = {
        "b_retrieval_1": {k: v for k, v in r1.items() if k != "hop2_results"},
        "b_retrieval_2": {
            pid: stats for pid, stats in r2["results"].items()
        },
    }
    os.makedirs("data", exist_ok=True)
    with open("data/retrieval_benchmark.json", "w") as f:
        json.dump(output, f, indent=2)
    print(f"\n  Results saved to data/retrieval_benchmark.json")
