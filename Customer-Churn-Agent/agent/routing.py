"""Conditional edges: functions that decide which node runs next.

They only read the state and return the name of the next step.
"""
from langchain_core.messages import AIMessage

from agent.state import AgentState

MAX_ITERATIONS = 5  # project rule: at most five tool iterations


def route_after_agent(state: AgentState) -> str:
    """Runs after the agent (LLM) node."""

    # The LLM already wrote an answer (or the agent node caught an error).
    if state["final_answer"]:
        return "end"

    last_message = state["messages"][-1]

    if not isinstance(last_message, AIMessage):
        return "end"

    # The LLM asked for one or more tools -> run them.
    if last_message.tool_calls:
        return "tools"

    # No tool call = the LLM answered or asked the user a question.
    return "end"


def route_after_tools(state: AgentState) -> str:
    """Runs after the tools node."""

    # 5 tool rounds done -> stop and summarise (final node).
    if state["iteration_count"] >= MAX_ITERATIONS:
        return "final"

    # Otherwise give the tool results back to the LLM to decide the next step.
    return "agent"
