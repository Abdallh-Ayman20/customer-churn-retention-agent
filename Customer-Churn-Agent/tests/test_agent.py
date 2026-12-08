
from langchain_core.messages import AIMessage, HumanMessage

from agent.routing import (
    route_after_agent,
    route_after_tools
)


def test_agent_routes_to_tools():

    state = {
        "messages": [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "predict_churn",
                        "args": {"tenure": 12},
                        "id": "call_1"
                    }
                ]
            )
        ],
        "iteration_count": 0,
        "tool_logs": [],
        "final_answer": ""
    }

    assert route_after_agent(state) == "tools"


def test_agent_routes_to_end():

    state = {
        "messages": [
            AIMessage(content="The customer is at risk.")
        ],
        "iteration_count": 1,
        "tool_logs": [],
        "final_answer": "The customer is at risk."
    }

    assert route_after_agent(state) == "end"


def test_agent_stops_after_five_iterations():

    state = {
        "messages": [],
        "iteration_count": 5,
        "tool_logs": [],
        "final_answer": ""
    }

    assert route_after_tools(state) == "final"


def test_agent_continues_before_five_iterations():

    state = {
        "messages": [],
        "iteration_count": 3,
        "tool_logs": [],
        "final_answer": ""
    }

    assert route_after_tools(state) == "agent"
