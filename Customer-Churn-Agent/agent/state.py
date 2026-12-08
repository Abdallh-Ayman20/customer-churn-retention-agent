"""The state: the data that travels through the graph.

Every node receives the current state and returns only the fields it wants
to change. LangGraph merges that update into the state.
"""
from typing import Annotated, Any, TypedDict
import operator

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):

    # The whole conversation: user question, LLM replies (with tool calls),
    # and tool results (ToolMessage with the JSON returned by the tool).
    # `add_messages` = new messages are APPENDED, not replacing the list.
    messages: Annotated[list[AnyMessage], add_messages]

    # How many tool rounds were done. The tools node adds 1 each time.
    # routing.py stops the loop when it reaches 5.
    iteration_count: int

    # One dict per step: iteration, action, tool_input, tool_output.
    # `operator.add` = lists returned by nodes are concatenated (appended).
    tool_logs: Annotated[list[dict[str, Any]], operator.add]

    # The text shown to the user at the end.
    final_answer: str
