"""Streamlit chat UI for the Customer Churn Retention Agent.

Run locally:   streamlit run streamlit_app.py
The same file is the entry point on Streamlit Community Cloud.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
for folder in ("Customer-Churn-Agent", "ml", "chromadb_module", "neo4j_module", "scripts"):
    sys.path.append(str(ROOT / folder))

# On Streamlit Cloud the keys live in st.secrets; copy them to env vars
# so every module reads configuration the same way.
try:
    for key, value in st.secrets.items():
        if isinstance(value, (str, int, float)):
            os.environ.setdefault(key, str(value))
except Exception:
    pass  # no secrets.toml locally -> .env is used

from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402

from agent.graph import build_agent  # noqa: E402
from integration.dependencies import get_llm, get_tools  # noqa: E402

st.set_page_config(page_title="Churn Retention Agent", page_icon="📉", layout="wide")


# st.cache_resource = run once and keep the result while the server runs
# (Streamlit re-runs this whole file on every click / message).
@st.cache_resource(show_spinner="Preparing tools (ChromaDB, model, Neo4j)...")
def prepare():
    """Run the setup of the 3 tools; returns {tool name: status text}."""
    from bootstrap import run_all
    return run_all()


@st.cache_resource(show_spinner="Starting the agent...")
def load_agent():
    return build_agent(get_llm(), get_tools())


def run_agent(agent, history, user_text):
    """Run the LangGraph agent once. A new state per question, so the
    iteration counter starts at 0; `history` gives memory of earlier turns."""
    state = {
        "messages": [*history, HumanMessage(content=user_text)],
        "iteration_count": 0,
        "tool_logs": [],
        "final_answer": "",
    }
    return asyncio.run(agent.ainvoke(state))


def show_logs(logs, iterations):
    """Show the iteration log (action, tool input, tool output) under an answer."""
    with st.expander(f"Agent trace: {iterations} tool iteration(s), {len(logs)} log entries"):
        for entry in logs:
            output = entry.get("tool_output")
            if isinstance(output, str):
                try:
                    entry = {**entry, "tool_output": json.loads(output)}
                except ValueError:
                    pass
            st.markdown(f"**Iteration {entry.get('iteration')} · {entry.get('action')}**")
            st.json(entry, expanded=False)


# ---------------- Sidebar ----------------
status = prepare()
with st.sidebar:
    st.header("Tools status")
    for name, text in status.items():
        (st.error if "FAILED" in text or "MISSING" in text else st.success)(f"{name}: {text}")
    if st.button("Retry setup"):  # e.g. after Neo4j comes back online
        prepare.clear()
        st.rerun()
    st.divider()
    st.subheader("Try")
    examples = [
        "Is customer 2 likely to churn? What offers can we give them?",
        "A Basic monthly customer, age 30, female, tenure 5 months, uses the service 3 times a month, 8 support calls, 25 days payment delay, spent 300, last contact 25 days ago. Will they churn and what should we do?",
        "Which offers are available on the Standard plan?",
        "How should we talk to a customer who has been inactive for a month?",
        "Predict churn for a 40 year old customer.",
    ]
    for text in examples:
        if st.button(text[:70] + ("..." if len(text) > 70 else ""), use_container_width=True):
            st.session_state.pending = text
    if st.button("Clear chat", type="secondary"):
        st.session_state.history, st.session_state.chat = [], []
        st.rerun()

# ---------------- Chat ----------------
st.title("📉 Customer Churn Retention Agent")
st.caption("LangGraph agent · Random Forest churn model · ChromaDB policies · Neo4j graph. "
           "Predictions are estimates for staff support, not final decisions.")

st.session_state.setdefault("history", [])   # LangChain messages for the agent
st.session_state.setdefault("chat", [])      # what the UI shows

for item in st.session_state.chat:
    with st.chat_message(item["role"]):
        st.markdown(item["content"])
        if item.get("logs") is not None:
            show_logs(item["logs"], item["iterations"])

prompt = st.chat_input("Ask about a customer, churn risk or retention offers...")
prompt = prompt or st.session_state.pop("pending", None)

if prompt:
    st.session_state.chat.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            agent = load_agent()
            with st.spinner("Thinking..."):
                result = run_agent(agent, st.session_state.history, prompt)
            answer = result["final_answer"] or "I could not produce an answer."
            logs, iterations = result["tool_logs"], result["iteration_count"]
            # keep only user/assistant text turns as memory -> short, valid history
            st.session_state.history += [HumanMessage(content=prompt), AIMessage(content=answer)]
        except Exception as error:
            answer, logs, iterations = f"⚠️ The agent failed: `{error}`", [], 0
        st.markdown(answer)
        show_logs(logs, iterations)
    st.session_state.chat.append(
        {"role": "assistant", "content": answer, "logs": logs, "iterations": iterations})
