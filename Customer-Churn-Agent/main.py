import asyncio
import logging

from langchain_core.messages import HumanMessage

from agent.graph import build_agent
from integration.dependencies import get_llm, get_tools


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


async def main():

    print("=" * 55)
    print("       CUSTOMER CHURN RETENTION AGENT")
    print("=" * 55)

    # load llm and tools
    llm = get_llm()
    tools = get_tools()

    # LangGraph workflow.
    agent = build_agent(llm, tools)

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
