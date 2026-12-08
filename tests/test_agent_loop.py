"""Test the LangGraph loop rules with a fake LLM (no API key, no network).

The fake LLM ALWAYS asks for another tool call, so the only thing that can
stop the loop is the 5-iteration limit -> the graph must go to the "final"
node and still return an answer.
"""
from langchain_core.messages import AIMessage, HumanMessage

from agent.graph import build_agent
from integration.dependencies import get_tools


class AlwaysCallsToolLLM:
    """Minimal stand-in for a chat model: bind_tools + ainvoke."""

    def __init__(self):
        self.calls = 0

    def bind_tools(self, tools):
        return self

    async def ainvoke(self, messages):
        self.calls += 1
        if "maximum number of tool iterations" in str(messages[0].content):
            # the final node asks for a summary without tools
            return AIMessage(content="Summary of what was found; some data is unresolved.")
        return AIMessage(content="", tool_calls=[{
            "name": "predict_churn", "args": {"age": 40}, "id": f"call_{self.calls}"}])


async def test_agent_stops_after_five_tool_rounds():
    agent = build_agent(AlwaysCallsToolLLM(), get_tools())
    result = await agent.ainvoke({
        "messages": [HumanMessage(content="Predict churn for a 40 year old customer.")],
        "iteration_count": 0, "tool_logs": [], "final_answer": "",
    })
    assert result["iteration_count"] == 5
    assert "unresolved" in result["final_answer"]
    tool_runs = [log for log in result["tool_logs"] if log["action"] == "tool_execution"]
    assert len(tool_runs) == 5
    # every logged tool output is the JSON returned by the tool
    assert all('"missing_input"' in log["tool_output"] for log in tool_runs)
