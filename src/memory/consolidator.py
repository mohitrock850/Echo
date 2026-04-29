# src/memory/consolidator.py
"""
ECHO Phase 5 — Memory Consolidation Engine

Runs during SLEEPING state. Does 4 things:
  1. DEDUP    — removes near-duplicate memories (cosine sim > 0.92)
  2. MERGE    — combines related memories into one richer fact
  3. PRUNE    — deletes stale/low-value memories older than MAX_AGE_DAYS
  4. SUMMARIZE — compresses conversation history > SUMMARY_THRESHOLD turns

This keeps ChromaDB lean and retrieval fast over time.
"""

import time
import datetime
from src.utils.logger import logger
from src.memory.vector_db import (
    memory_collection, embeddings,
    cosine_similarity, save_memory, delete_memory,
)

MAX_AGE_DAYS       = 30    # prune memories older than this
SUMMARY_THRESHOLD  = 16    # summarize conversation if > this many messages
SIM_MERGE_THRESHOLD = 0.85  # merge memories more similar than this


def _get_all_with_embeddings() -> list[dict]:
    """Fetch all memories with their embeddings and metadata."""
    try:
        result = memory_collection.get(include=["documents","embeddings","metadatas"])
        ids       = result.get("ids", [])
        docs      = result.get("documents", [])
        embeds    = result.get("embeddings", [])
        metas     = result.get("metadatas", [])
        return [
            {"id": i, "doc": d, "embed": list(e), "meta": m}
            for i, d, e, m in zip(ids, docs, embeds or [[]]*len(ids), metas or [{}]*len(ids))
        ]
    except Exception as e:
        logger.error(f"[Consolidator] Failed to fetch memories: {e}")
        return []


def deduplicate_memories() -> int:
    """
    Remove near-duplicate memories. Returns count of removed entries.
    Uses greedy clustering: keep first, remove similar ones.
    """
    memories = _get_all_with_embeddings()
    if len(memories) < 2:
        return 0

    removed  = 0
    kept_ids = set()
    to_delete = []

    for i, m1 in enumerate(memories):
        if m1["id"] in to_delete:
            continue
        kept_ids.add(m1["id"])
        for m2 in memories[i+1:]:
            if m2["id"] in to_delete:
                continue
            if not m1["embed"] or not m2["embed"]:
                continue
            sim = cosine_similarity(m1["embed"], m2["embed"])
            if sim >= 0.92:
                logger.info(f"[Consolidator] Duplicate removed (sim={sim:.3f}): '{m2['doc'][:60]}'")
                to_delete.append(m2["id"])
                removed += 1

    if to_delete:
        try:
            memory_collection.delete(ids=to_delete)
        except Exception as e:
            logger.error(f"[Consolidator] Delete failed: {e}")

    return removed


def merge_related_memories(llm) -> int:
    """
    Find pairs of related memories (sim 0.85-0.92) and merge them
    into a single richer fact using the LLM.
    Returns count of merges performed.
    """
    memories = _get_all_with_embeddings()
    if len(memories) < 2:
        return 0

    merged = 0
    processed = set()

    for i, m1 in enumerate(memories):
        if m1["id"] in processed:
            continue
        for m2 in memories[i+1:]:
            if m2["id"] in processed:
                continue
            if not m1["embed"] or not m2["embed"]:
                continue
            sim = cosine_similarity(m1["embed"], m2["embed"])
            if SIM_MERGE_THRESHOLD <= sim < 0.92:
                # Merge with LLM
                try:
                    prompt = (
                        f"Merge these two related facts about the user into one concise sentence. "
                        f"Keep all key information. Return only the merged fact, nothing else.\n"
                        f"Fact 1: {m1['doc']}\n"
                        f"Fact 2: {m2['doc']}"
                    )
                    response = llm.invoke(prompt)
                    merged_text = response.content.strip()
                    if merged_text:
                        # Delete both, save merged
                        memory_collection.delete(ids=[m1["id"], m2["id"]])
                        save_memory(merged_text, {"source": "consolidation", "merged": True})
                        logger.info(f"[Consolidator] Merged: '{merged_text[:80]}'")
                        processed.add(m1["id"])
                        processed.add(m2["id"])
                        merged += 1
                        break
                except Exception as e:
                    logger.error(f"[Consolidator] Merge LLM error: {e}")

    return merged


def prune_old_memories() -> int:
    """
    Delete memories older than MAX_AGE_DAYS that haven't been accessed recently.
    Returns count pruned.
    """
    memories = _get_all_with_embeddings()
    pruned   = 0
    cutoff   = time.time() - (MAX_AGE_DAYS * 86400)
    to_delete = []

    for m in memories:
        ts = m["meta"].get("timestamp", 0)
        if ts and float(ts) < cutoff:
            logger.info(f"[Consolidator] Pruning old memory: '{m['doc'][:60]}'")
            to_delete.append(m["id"])
            pruned += 1

    if to_delete:
        try:
            memory_collection.delete(ids=to_delete)
        except Exception as e:
            logger.error(f"[Consolidator] Prune delete failed: {e}")

    return pruned


def summarize_conversation(history: list, llm) -> list:
    """
    If conversation history exceeds SUMMARY_THRESHOLD messages,
    compress the oldest half into a single summary message.
    Returns the new (shorter) history list.
    """
    from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

    if len(history) <= SUMMARY_THRESHOLD:
        return history

    # Keep newest 8 messages verbatim; summarize the rest
    to_summarize = history[:-8]
    to_keep      = history[-8:]

    turns = []
    for msg in to_summarize:
        if isinstance(msg, HumanMessage):
            turns.append(f"User: {msg.content}")
        elif isinstance(msg, AIMessage):
            turns.append(f"Echo: {msg.content}")

    try:
        prompt = (
            "Summarize this conversation history in 3-5 sentences. "
            "Focus on key facts, decisions made, and user preferences revealed. "
            "Write from Echo's perspective as a memory aide.\n\n" +
            "\n".join(turns)
        )
        response  = llm.invoke(prompt)
        summary   = response.content.strip()
        summary_msg = SystemMessage(
            content=f"[Conversation summary from earlier]: {summary}"
        )
        logger.info(f"[Consolidator] Summarized {len(to_summarize)} messages → 1 summary")
        return [summary_msg] + to_keep
    except Exception as e:
        logger.error(f"[Consolidator] Summary failed: {e}")
        return history


def run_full_consolidation(llm) -> dict:
    """
    Run all consolidation steps. Call this during SLEEPING state.
    Returns a report dict with counts.
    """
    logger.info("[Consolidator] Starting memory consolidation…")
    start = time.time()

    deduped = deduplicate_memories()
    merged  = merge_related_memories(llm)
    pruned  = prune_old_memories()

    elapsed = time.time() - start
    report  = {
        "deduped": deduped,
        "merged":  merged,
        "pruned":  pruned,
        "elapsed": round(elapsed, 2),
        "total_memories": memory_collection.count(),
    }

    logger.info(
        f"[Consolidator] Done in {elapsed:.1f}s — "
        f"deduped={deduped}, merged={merged}, pruned={pruned}, "
        f"total={report['total_memories']}"
    )
    return report