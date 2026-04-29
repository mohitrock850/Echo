from langchain_core.tools import tool
from src.memory.vector_db import save_memory

@tool
def remember_fact(fact: str) -> str:
    """
    Store a personal fact about the user in long‑term memory.
    Use this tool when the user tells you something about themselves that they might want you to remember later.
    Example: "I have a dog named Buddy" → remember_fact("I have a dog named Buddy")
    """
    save_memory(fact, metadata={"source": "user_fact"})
    return f"I've remembered: {fact}"