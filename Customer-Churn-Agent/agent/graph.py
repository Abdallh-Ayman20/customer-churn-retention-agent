"""Build the LangGraph workflow of the agent.

The graph has 3 nodes:
    agent  -> the LLM reads the conversation and decides: call tool(s) or answer
    tools  -> runs the tool(s) the LLM asked for, then counts one iteration
    final  -> only used when 5 iterations are used up: writes the last answer

Flow:
    START -> agent -> (tools -> agent -> tools -> ...) -> END
                       after 5 tool rounds: tools -> final -> END
"""
from langgraph.graph import StateGraph, START, END

from agent.state import AgentState
from agent.nodes import (
    create_agent_node,
    create_tool_node,
    create_final_node
)
from agent.routing import (
    route_after_agent,
    route_after_tools
)


def build_agent(llm, tools):
    """Create and compile the graph. `llm` is a chat model with tool calling,
    `tools` is the list of the 3 LangChain tools."""

    if not tools:
        raise ValueError("At least one tool must be provided.")

    # The project requires exactly these three tools; stop early if one is missing.
    required_tools = {
        "predict_churn",
        "search_retention_policies",
        "query_customer_graph"
    }

    provided_tools = {
        tool.name for tool in tools
    }

    missing_tools = required_tools - provided_tools

    if missing_tools:
        raise ValueError(
            f"Missing required tools: {sorted(missing_tools)}"
        )

    # The graph shares one state object (see state.py) between all nodes.
    workflow = StateGraph(AgentState)

    # Create nodes.
    workflow.add_node(
        "agent",                      # LLM node: decides what to do
        create_agent_node(llm, tools)
    )

    workflow.add_node(
        "tools",                      # Tool node: executes the selected tools
        create_tool_node(tools)
    )

    workflow.add_node(
        "final",                      # used only when the 5 iterations are used up
        create_final_node(llm)
    )

    # Every run starts with the LLM.
    workflow.add_edge(START, "agent")

    # Conditional edge 1: after the LLM, go to the tools or finish.
    workflow.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "end": END
        }
    )

    # Conditional edge 2: after the tools, go back to the LLM
    # or (if 5 iterations are done) to the final node.
    workflow.add_conditional_edges(
        "tools",
        route_after_tools,
        {
            "agent": "agent",
            "final": "final"
        }
    )

    workflow.add_edge("final", END)

    # compile() checks the graph and returns a runnable object
    # (we call it with agent.ainvoke(state)).
    return workflow.compile()
