"""Initialise all ChromaDB collections for the Context Vault."""

import chromadb
import os

CHROMA_DIR = os.getenv("CHROMA_PERSIST_DIR", "./data/chroma")


def get_client() -> chromadb.ClientAPI:
    return chromadb.PersistentClient(path=CHROMA_DIR)


def init_collections(client: chromadb.ClientAPI = None):
    client = client or get_client()

    collection_names = [
        "brand_voice",
        "post_history",
        "comment_feedback",
        "performance_signals",
        "strategy_learnings",
        "generated_content",
    ]

    created = {}
    for name in collection_names:
        created[name] = client.get_or_create_collection(
            name=name,
            metadata={"hnsw:space": "cosine"},
        )
        print(f"  [ok] {name} ({created[name].count()} docs)")

    return created


if __name__ == "__main__":
    print("Initialising Context Vault collections...")
    init_collections()
    print("Done.")
