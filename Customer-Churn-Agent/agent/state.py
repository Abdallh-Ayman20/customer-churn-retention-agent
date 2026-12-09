"""The state: the data that travels through the graph.
"""
from typing import Annotated, Any, TypedDict
import operator

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):

    messages: Annotated[list[AnyMessage], add_messages]

    iteration_count: int

    tool_logs: Annotated[list[dict[str, Any]], operator.add]

    final_answer: str
