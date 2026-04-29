# src/agent/llm.py
"""
ECHO LLM Configuration

WHY NOT OLLAMA FOR MAIN LLM:
  Small local models (qwen2.5:7b, llama3.1:8b) narrate tool calls
  instead of actually invoking them. They say "[Cloning repo...]"
  in text rather than calling clone_repo(). This breaks all tools.

COST COMPARISON (per ~100 queries/day):
  GPT-4o        ~$2.00/day   ← was using this
  GPT-4o-mini   ~$0.05/day   ← NOW using this (40x cheaper, same tool calling)
  Ollama local  $0.00/day    ← unusable for tools (no reliable function calling)

HYBRID APPROACH (best of both worlds):
  Main LLM     → gpt-4o-mini  (reliable tools, cheap)
  Embeddings   → nomic-embed-text via Ollama (free, local)
  STT          → faster-whisper (free, local)
  TTS          → piper (free, local)
  Wake Word    → porcupine (free, local)

Set in .env:
  OPENAI_API_KEY=sk-...
  OPENAI_MODEL=gpt-4o-mini   ← optional, this is the default
"""

import os
from langchain_openai import ChatOpenAI

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

llm = ChatOpenAI(
    model=OPENAI_MODEL,
    temperature=0.7,
    api_key=os.getenv("OPENAI_API_KEY"),
)