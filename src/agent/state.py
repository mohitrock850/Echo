from typing import Annotated, TypedDict
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    # The 'add_messages' reducer ensures new messages are appended, not overwritten
    messages: Annotated[list, add_messages]