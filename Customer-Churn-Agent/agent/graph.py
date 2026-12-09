"""Build the LangGraph workflow of the agent.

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

    if not tools:
        raise ValueError("At least one tool must be provided.")
#required_tools 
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

    workflow = StateGraph(AgentState)

    # Create nodes.
    workflow.add_node(
        "agent",                      
        create_agent_node(llm, tools)
    )

    workflow.add_node(
        "tools",                      
        create_tool_node(tools)
    )

    workflow.add_node(
        "final",                     
        create_final_node(llm)
    )

    #starts with the LLM.
    workflow.add_edge(START, "agent")

    workflow.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "end": END
        }
    )

    workflow.add_conditional_edges(
        "tools",
        route_after_tools,
        {
            "agent": "agent",
            "final": "final"
        }
    )

    workflow.add_edge("final", END)

    return workflow.compile()
