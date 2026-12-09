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
    try:
        return json.dumps(value, default=str)
    except (TypeError, ValueError):
        return str(value)

#call with llm and take des
def create_agent_node(llm, tools):

    llm_with_tools = llm.bind_tools(tools)

    async def agent_node(state: AgentState) -> dict:

        messages = [
            SystemMessage(content=AGENT_SYSTEM_PROMPT),
            *state["messages"]
        ]

        try:
            response = await llm_with_tools.ainvoke(messages)

            if not isinstance(response, AIMessage):
                raise TypeError("LLM must return an AIMessage.")

            tool_calls = response.tool_calls or []

            if tool_calls:
                action = "tool_call"
            else:
                action = "final_answer"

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
                "messages": [response],         
                "tool_logs": [log_entry],        
                "final_answer": (
                    str(response.content)
                    if not tool_calls
                    else ""                      
                )
            }

        except Exception as error:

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


def create_tool_node(tools):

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

            logger.exception("Tool execution failed")

            tool_messages = [
                ToolMessage(
                    content=f"Tool execution failed: {str(error)}",
                    tool_call_id=call["id"],
                    name=call["name"]
                )
                for call in tool_calls
            ]

        logs = []

        for tool_call in tool_calls:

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
                matching_result.content          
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
            "messages": tool_messages,                         
            "iteration_count": state["iteration_count"] + 1,   
            "tool_logs": logs
        }

    return tool_node

#when reach max iterations
def create_final_node(llm):

    async def final_node(state: AgentState) -> dict:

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
