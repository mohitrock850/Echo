# src/agent/graph.py
"""
LangGraph agent graph for ECHO.
Flow: retrieve_memory → agent (LLM + tools) → tools (if needed) → agent → …
"""

from typing import Annotated, Sequence, TypedDict

from langchain_core.messages import (
    BaseMessage, HumanMessage, AIMessage, SystemMessage, ToolMessage
)
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.graph.message import add_messages

from src.utils.logger import logger
from src.memory.vector_db import retrieve_relevant_memories
from src.agent.tools import all_tools
from src.agent.llm import llm
from src.agent.system_prompt import SYSTEM_PROMPT

# ── State ──────────────────────────────────────────────────────────────────────
class AgentState(TypedDict):
    messages:       Annotated[Sequence[BaseMessage], add_messages]
    memory_context: str


# ── Bind tools to LLM ─────────────────────────────────────────────────────────
llm_with_tools = llm.bind_tools(all_tools)


# ── Node: retrieve relevant memories ─────────────────────────────────────────
def retrieve_memory(state: AgentState) -> AgentState:
    """Query the vector DB for memories relevant to the user's latest message."""
    last_human = next(
        (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)),
        None,
    )
    if last_human:
        memories = retrieve_relevant_memories(last_human.content)
        if memories:
            logger.info(f"[Memory] Injecting {len(memories)} relevant memories.")
            state["memory_context"] = "\n".join(memories)
        else:
            state["memory_context"] = ""
    return state


# ── Node: call LLM ────────────────────────────────────────────────────────────
def call_model(state: AgentState) -> AgentState:
    """Build the full prompt (system + memory + history) and call the LLM."""
    messages: list[BaseMessage] = [SystemMessage(content=SYSTEM_PROMPT)]

    if state.get("memory_context"):
        messages.append(
            SystemMessage(
                content=f"Relevant memories about the user:\n{state['memory_context']}"
            )
        )

    # Append conversation (skip any SystemMessages already added)
    for msg in state["messages"]:
        if not isinstance(msg, SystemMessage):
            messages.append(msg)

    response = llm_with_tools.invoke(messages)
    return {"messages": [response], "memory_context": state.get("memory_context", "")}


# ── Node: execute tools ───────────────────────────────────────────────────────
tool_node = ToolNode(all_tools)


# ── Edge: continue to tools or end? ──────────────────────────────────────────
def should_continue(state: AgentState) -> str:
    last = state["messages"][-1]
    if hasattr(last, "tool_calls") and last.tool_calls:
        logger.debug(f"[Graph] Tool calls: {[t['name'] for t in last.tool_calls]}")
        return "tools"
    return END


# ── Build graph ───────────────────────────────────────────────────────────────
workflow = StateGraph(AgentState)

workflow.add_node("retrieve_memory", retrieve_memory)
workflow.add_node("agent",           call_model)
workflow.add_node("tools",           tool_node)

workflow.set_entry_point("retrieve_memory")
workflow.add_edge("retrieve_memory", "agent")
workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
workflow.add_edge("tools", "agent")

app_graph = workflow.compile()
logger.debug("[Graph] LangGraph compiled successfully.")