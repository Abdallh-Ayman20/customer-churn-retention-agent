"""The three nodes of the graph: agent (LLM), tools, final.

Each `create_..._node` function returns an async function. LangGraph calls
that function with the current state; it returns a dict with the fields
of the state it wants to update.
"""
import json
import logging
from typing import Any

from langchain_core.messages import (
    AIMessage,
    SystemMessage,
    ToolMessage,
)
from langgraph.prebuilt import ToolNode

from agent.state import AgentState
from agent.prompts import AGENT_SYSTEM_PROMPT


logger = logging.getLogger(__name__)


def serialize_result(value: Any) -> str:
    """Turn any value into text for the log (JSON when possible)."""
    try:
        return json.dumps(value, default=str)
    except (TypeError, ValueError):
        return str(value)


# ----------------------------------------------------------------------------
# 1) Agent node: the LLM decides the next action
# ----------------------------------------------------------------------------
def create_agent_node(llm, tools):

    # bind_tools sends the tool names, descriptions and argument schemas to
    # the LLM, so it can answer with "tool_calls" instead of plain text.
    llm_with_tools = llm.bind_tools(tools)

    async def agent_node(state: AgentState) -> dict:

        # System prompt (rules) + the whole conversation so far,
        # including the JSON results of earlier tool calls.
        messages = [
            SystemMessage(content=AGENT_SYSTEM_PROMPT),
            *state["messages"]
        ]

        try:
            response = await llm_with_tools.ainvoke(messages)

            if not isinstance(response, AIMessage):
                raise TypeError("LLM must return an AIMessage.")

            tool_calls = response.tool_calls or []

            # The LLM either asks for tools or gives a text answer
            # (a final answer or a question to the user).
            if tool_calls:
                action = "tool_call"
            else:
                action = "final_answer"

            # Log the decision of this iteration.
            log_entry = {
                "iteration": state["iteration_count"] + 1,
                "action": action,
                "tool_input": [
                    {
                        "tool_name": call["name"],
                        "arguments": call["args"]
                    }
                    for call in tool_calls
                ],
                "tool_output": None
            }

            logger.info(
                "Agent decision: %s",
                serialize_result(log_entry)
            )

            return {
                "messages": [response],          # appended to the conversation
                "tool_logs": [log_entry],        # appended to the logs
                "final_answer": (
                    str(response.content)
                    if not tool_calls
                    else ""                      # empty -> routing goes to "tools"
                )
            }

        except Exception as error:
            # e.g. the LLM API is down or the key is wrong:
            # do not crash, return a polite message and log the error.

            logger.exception("Agent node failed")

            error_message = (
                "I encountered an error while processing your request. "
                "Please try again."
            )

            return {
                "final_answer": error_message,
                "tool_logs": [{
                    "iteration": state["iteration_count"] + 1,
                    "action": "agent_error",
                    "tool_input": None,
                    "tool_output": str(error)
                }]
            }

    return agent_node


# ----------------------------------------------------------------------------
# 2) Tool node: run the tools the LLM selected (= one iteration)
# ----------------------------------------------------------------------------
def create_tool_node(tools):

    # ToolNode (from LangGraph) reads the tool_calls of the last AIMessage,
    # runs the matching tools and returns one ToolMessage per call.
    # handle_tool_errors=True: an exception becomes an error message for
    # the LLM instead of crashing the graph.
    tool_executor = ToolNode(
        tools,
        handle_tool_errors=True
    )

    async def tool_node(state: AgentState) -> dict:

        last_message = state["messages"][-1]

        if not isinstance(last_message, AIMessage):
            return {
                "iteration_count": state["iteration_count"] + 1,
                "tool_logs": [{
                    "iteration": state["iteration_count"] + 1,
                    "action": "invalid_tool_request",
                    "tool_input": None,
                    "tool_output": "Expected an AIMessage."
                }]
            }

        tool_calls = last_message.tool_calls or []

        try:

            result = await tool_executor.ainvoke({
                "messages": state["messages"]
            })

            tool_messages = result.get("messages", [])

        except Exception as error:
            # Safety net: give every tool call an error result.

            logger.exception("Tool execution failed")

            tool_messages = [
                ToolMessage(
                    content=f"Tool execution failed: {str(error)}",
                    tool_call_id=call["id"],
                    name=call["name"]
                )
                for call in tool_calls
            ]

        # Log input + output of every tool call of this iteration.
        logs = []

        for tool_call in tool_calls:

            # find the result that belongs to this call (same id)
            matching_result = next(
                (
                    message
                    for message in tool_messages
                    if isinstance(message, ToolMessage)
                    and message.tool_call_id == tool_call["id"]
                ),
                None
            )

            output = (
                matching_result.content          # the JSON string from the tool
                if matching_result
                else "No tool result was returned."
            )

            log_entry = {
                "iteration": state["iteration_count"] + 1,
                "action": "tool_execution",
                "tool_input": {
                    "tool_name": tool_call["name"],
                    "arguments": tool_call["args"]
                },
                "tool_output": output
            }

            logs.append(log_entry)

            logger.info(
                "Tool execution: %s",
                serialize_result(log_entry)
            )

        return {
            "messages": tool_messages,                         # results go back to the LLM
            "iteration_count": state["iteration_count"] + 1,   # one more iteration done
            "tool_logs": logs
        }

    return tool_node


# ----------------------------------------------------------------------------
# 3) Final node: only reached after 5 iterations
# ----------------------------------------------------------------------------
def create_final_node(llm):

    async def final_node(state: AgentState) -> dict:

        # Plain llm (no bind_tools): it cannot call more tools here.
        final_instruction = SystemMessage(
            content="""
You must now provide the final response.

The agent has reached its maximum number of tool iterations.

Review the conversation and all available tool results.

Requirements:
- Summarize what was successfully discovered.
- Clearly mention unresolved information.
- Never invent missing data.
- Do not request or execute additional tools.
- Give the user a clear and useful response.
"""
        )

        try:

            response = await llm.ainvoke(
                [
                    final_instruction,
                    *state["messages"]
                ]
            )

            answer = str(response.content)

        except Exception:

            logger.exception("Final response generation failed")

            answer = (
                "The maximum number of tool iterations was reached. "
                "Some information was collected, but I could not "
                "generate a complete final response. "
                "Please review the available tool results."
            )

        # Log this last step too, so the trace shows why the agent stopped.
        return {
            "final_answer": answer,
            "tool_logs": [{
                "iteration": state["iteration_count"] + 1,
                "action": "final_answer_after_max_iterations",
                "tool_input": None,
                "tool_output": None
            }]
        }

    return final_node
