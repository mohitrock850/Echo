# src/memory/vector_db.py
"""
Vector memory using OpenAI embeddings (text-embedding-3-small)

WHY NOT OLLAMA EMBEDDINGS:
  Ollama must be running as a separate process. If it's not running,
  every memory operation crashes the entire graph turn silently.
  OpenAI embeddings are always available when the API key is set,
  cost ~$0.0001 per 1000 queries (negligible), and are faster.

Cost reality:
  100 memory ops/day × $0.00002 = $0.002/day ← essentially free
  vs Ollama crashing every turn when not running

⚠️  If switching from Ollama embeddings (768 dims) or old OpenAI (1536 dims):
    DELETE data/chroma/ folder before restarting — dimension mismatch will crash.
    New dimension: 1536 (text-embedding-3-small)
"""

import os
import uuid
import chromadb
from langchain_openai import OpenAIEmbeddings
from src.utils.logger import logger

DB_DIR = os.path.join(os.getcwd(), "data", "chroma")
os.makedirs(DB_DIR, exist_ok=True)
logger.debug(f"Initializing ChromaDB at {DB_DIR}")

# OpenAI embeddings — always available, no separate process needed
embeddings = OpenAIEmbeddings(
    model="text-embedding-3-small",
    api_key=os.getenv("OPENAI_API_KEY"),
)

chroma_client     = chromadb.PersistentClient(path=DB_DIR)
memory_collection = chroma_client.get_or_create_collection(
    name="user_memory",
    metadata={"hnsw:space": "cosine"},
)

SIMILARITY_THRESHOLD = 0.92


def _embed(text: str) -> list[float]:
    return embeddings.embed_query(text)


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    dot   = sum(a * b for a, b in zip(v1, v2))
    norm1 = sum(a * a for a in v1) ** 0.5
    norm2 = sum(b * b for b in v2) ** 0.5
    return dot / (norm1 * norm2) if norm1 and norm2 else 0.0


def save_memory(text: str, metadata: dict = None) -> None:
    """Save a memory, skipping near-duplicates."""
    import time
    logger.info(f"[Memory] Checking duplicate: '{text}'")
    new_embed = _embed(text)

    if memory_collection.count() > 0:
        results = memory_collection.query(
            query_embeddings=[new_embed],
            n_results=1,
            include=["embeddings", "distances"],
        )
        emb_list = results.get("embeddings") or []
        if len(emb_list) > 0 and len(emb_list[0]) > 0:
            stored = list(emb_list[0][0])
            sim = cosine_similarity(new_embed, stored)
            logger.debug(f"[Memory] Similarity: {sim:.3f}")
            if sim >= SIMILARITY_THRESHOLD:
                logger.info(f"[Memory] Duplicate skipped (sim={sim:.3f}): '{text}'")
                return

    meta = metadata or {"source": "conversation"}
    meta["timestamp"] = str(time.time())

    memory_collection.add(
        ids=[str(uuid.uuid4())],
        embeddings=[new_embed],
        documents=[text],
        metadatas=[meta],
    )
    logger.info(f"[Memory] Saved: '{text}'")


def retrieve_relevant_memories(query: str, n_results: int = 4) -> list[str]:
    """Return memories most relevant to the query."""
    if memory_collection.count() == 0:
        return []
    embed   = _embed(query)
    results = memory_collection.query(
        query_embeddings=[embed],
        n_results=min(n_results, memory_collection.count()),
    )
    docs = results.get("documents") or []
    if len(docs) > 0 and len(docs[0]) > 0:
        logger.debug(f"[Memory] Retrieved {len(docs[0])} memories.")
        return docs[0]
    return []


def list_all_memories() -> list[str]:
    return memory_collection.get().get("documents", [])


def delete_memory(doc_text: str) -> bool:
    result = memory_collection.get()
    for doc_id, doc in zip(result.get("ids", []), result.get("documents", [])):
        if doc == doc_text:
            memory_collection.delete(ids=[doc_id])
            logger.info(f"[Memory] Deleted: '{doc_text}'")
            return True
    return False