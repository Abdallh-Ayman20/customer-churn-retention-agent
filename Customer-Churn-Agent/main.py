"""Command-line chat with the agent (the Streamlit app is the web version).

Run from inside this folder:
    cd Customer-Churn-Agent
    python main.py
Type 'exit' to quit.
"""
import asyncio
import logging

from langchain_core.messages import HumanMessage

from agent.graph import build_agent
from integration.dependencies import get_llm, get_tools


# Print the agent/tool log lines (iteration, action, input, output) while it runs.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


async def main():

    print("=" * 55)
    print("       CUSTOMER CHURN RETENTION AGENT")
    print("=" * 55)

    # Load llm and tools
    llm = get_llm()
    tools = get_tools()

    # LangGraph workflow.
    agent = build_agent(llm, tools)

    # Messages of earlier turns, so the agent remembers the conversation.
    conversation_history = []

    print("\nAgent is ready!")
    print("Type 'exit' to quit to end.\n")

    while True:

        user_input = input("You: ").strip()

        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break

        if not user_input:
            print("Please enter a valid message.\n")
            continue

        # A fresh state for every question: iteration counter starts at 0.
        initial_state = {
            "messages": [
                *conversation_history,
                HumanMessage(content=user_input)
            ],
            "iteration_count": 0,
            "tool_logs": [],
            "final_answer": ""
        }

        try:

            result = await agent.ainvoke(initial_state)  # run the graph (async)

            conversation_history = result["messages"]

            print("\nAssistant:")
            print(result["final_answer"])

            print("\nIterations:", result["iteration_count"])

            print("\nExecution Logs:")

            for log in result["tool_logs"]:
                print(log)

            print("\n" + "-" * 55 + "\n")

        except Exception:

            logging.exception("Agent execution failed")

            print(
                "\nAn unexpected error occurred. "
                "Please try again.\n"
            )


if __name__ == "__main__":
    asyncio.run(main())
