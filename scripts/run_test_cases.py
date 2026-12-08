"""Run the agent end-to-end on the 5 required test cases and save the full logs.

Output:
    logs/test_logs.md    readable report (question, every iteration, final answer)
    logs/test_logs.json  the same data as JSON

Usage (Docker):  docker compose exec app python scripts/run_test_cases.py
Usage (local):   python scripts/run_test_cases.py
Needs GROQ_API_KEY, the trained model, ChromaDB and (for cases a/b/d) Neo4j.
"""
import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in ("Customer-Churn-Agent", "ml", "chromadb_module", "neo4j_module"):
    sys.path.insert(0, str(ROOT / folder))

from langchain_core.messages import HumanMessage  # noqa: E402

from agent.graph import build_agent  # noqa: E402
from integration.dependencies import get_llm, get_tools  # noqa: E402

LOG_DIR = ROOT / "logs"

# (id, what we expect the agent to do, question)
TEST_CASES = [
    ("a_known_customer",
     "graph lookup -> predict_churn with the stored values -> offers / policies",
     "Is customer 2 likely to churn? What offers can we give them?"),
    ("b_new_customer_full_profile",
     "predict_churn + offers_for_profile + policy search",
     "New customer: female, age 30, Basic plan, Monthly contract, tenure 5 months, "
     "uses the service 3 times a month, 8 support calls, payment delay 25 days, "
     "total spend 300, last interaction 25 days ago. Will she churn and what should we do?"),
    ("c_missing_information",
     "ask the user for the missing fields, no repeated tool calls",
     "Predict churn for a 40 year old customer."),
    ("d_unknown_customer",
     "graph returns not_found -> explain it gracefully",
     "Is customer 999999999 likely to churn?"),
    ("e_policy_question",
     "only search_retention_policies (ChromaDB)",
     "What does our retention policy say about customers who pay late?"),
]


def tools_used(logs):
    return [entry["tool_input"]["tool_name"] for entry in logs
            if entry["action"] == "tool_execution"]


async def run_case(agent, question):
    state = {"messages": [HumanMessage(content=question)],
             "iteration_count": 0, "tool_logs": [], "final_answer": ""}
    started = time.time()
    result = await agent.ainvoke(state)
    return {
        "final_answer": result["final_answer"],
        "iterations": result["iteration_count"],
        "tools_used": tools_used(result["tool_logs"]),
        "logs": result["tool_logs"],
        "seconds": round(time.time() - started, 1),
    }


def pretty(value):
    """Tool outputs are JSON strings: show them indented in the report."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return value
    return json.dumps(value, indent=2, ensure_ascii=False)


def to_markdown(results):
    lines = ["# Agent test logs", "",
             f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}  ",
             "Model: Groq `llama-3.3-70b-versatile` · max 5 tool iterations", "",
             "| Case | Iterations | Tools used | Time (s) |", "|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['id']} | {r['iterations']} | {', '.join(r['tools_used']) or '-'} | {r['seconds']} |")
    for r in results:
        lines += ["", "---", "", f"## {r['id']}", "",
                  f"**Question:** {r['question']}  ", f"**Expected:** {r['expected']}", "",
                  "### Iteration log", ""]
        for entry in r["logs"]:
            lines.append(f"**Iteration {entry['iteration']} · {entry['action']}**")
            if entry["tool_input"]:
                lines += ["", "Tool input:", "```json", pretty(entry["tool_input"]), "```"]
            if entry["tool_output"] is not None:
                lines += ["", "Tool output:", "```json", pretty(entry["tool_output"]), "```"]
            lines.append("")
        lines += ["### Final answer", "", r["final_answer"], ""]
    return "\n".join(lines)


async def main():
    agent = build_agent(get_llm(), get_tools())
    results = []
    for case_id, expected, question in TEST_CASES:
        print(f"\n=== {case_id}: {question}", flush=True)
        try:
            out = await run_case(agent, question)
        except Exception as error:  # keep going: one failing case must not stop the run
            out = {"final_answer": f"CRASH: {error}", "iterations": 0,
                   "tools_used": [], "logs": [], "seconds": 0}
        print(f"tools: {out['tools_used']} | iterations: {out['iterations']}")
        print(out["final_answer"], flush=True)
        results.append({"id": case_id, "question": question, "expected": expected, **out})
        await asyncio.sleep(5)  # stay under the Groq free-tier tokens-per-minute limit

    LOG_DIR.mkdir(exist_ok=True)
    (LOG_DIR / "test_logs.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    (LOG_DIR / "test_logs.md").write_text(to_markdown(results), encoding="utf-8")
    print(f"\nSaved {LOG_DIR / 'test_logs.md'} and test_logs.json")


if __name__ == "__main__":
    asyncio.run(main())
