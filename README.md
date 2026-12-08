# Customer Churn Retention Agent

*Introduction to Data Science - Final Project 6 (LLM agent with LangGraph and three tools)*

A chat assistant for customer-retention staff. It predicts whether a customer is
likely to churn, finds the retention offers the customer is eligible for, and
recommends what to do and how to talk to the customer. An LLM, controlled by a
**LangGraph** workflow, decides which of three tools to call:

| # | Tool | Technology | Answers the question |
|---|---|---|---|
| 1 | `predict_churn` | scikit-learn Random Forest (classification) | *Will this customer churn?* |
| 2 | `search_retention_policies` | ChromaDB semantic search | *What do our retention policies say?* |
| 3 | `query_customer_graph` | Neo4j graph database | *Who is this customer, which segment, which offers can they get?* |

Predictions are estimates that support staff; they are not final decisions.

> **Quick start (Arabic, step by step for the team): [SETUP_AR.md](SETUP_AR.md)**

---

## Contents
1. [Architecture](#1-architecture)
2. [How each tool works](#2-how-each-tool-works)
3. [The agent loop](#3-the-agent-loop)
4. [Run with Docker (recommended)](#4-run-with-docker-recommended)
5. [Run without Docker](#5-run-without-docker)
6. [Deploy on Streamlit Community Cloud](#6-deploy-on-streamlit-community-cloud)
7. [Tests and test logs](#7-tests-and-test-logs)
8. [Project structure](#8-project-structure)
9. [Team roles](#9-team-roles)

---

## 1. Architecture

```mermaid
flowchart TD
    START([START]) --> agent["agent node (LLM)<br/>choose tool(s) or answer"]
    agent -- "tool_calls" --> tools["tools node<br/>run tool(s), iteration_count + 1"]
    agent -- "no tool_calls" --> END([END])
    tools -- "iteration_count < 5" --> agent
    tools -- "iteration_count >= 5" --> final["final node<br/>found + unresolved"]
    final --> END
    tools -.-> ML[(ML model<br/>churn_pipeline.joblib)]
    tools -.-> CH[(ChromaDB<br/>retention docs)]
    tools -.-> NEO[(Neo4j<br/>customers, segments, plans,<br/>offers, eligibility rules)]
```

Full diagrams (state, tools, graph model, example sequence):
**[docs/architecture.md](docs/architecture.md)**.

- **LLM:** Groq `openai/gpt-oss-120b` with tool calling (`LLM_MODEL` in `.env`).
- **UI:** Streamlit chat (`streamlit_app.py`) with a per-iteration trace and a
  tool-status sidebar. A command-line chat is in `Customer-Churn-Agent/main.py`.

## 2. How each tool works

All three tools are defined in
[`Customer-Churn-Agent/integration/dependencies.py`](Customer-Churn-Agent/integration/dependencies.py).
Each one returns a **JSON string** with a `status` field and **never raises**:

| status | meaning | what the agent does |
|---|---|---|
| `ok` | result in the JSON | uses it in the answer |
| `missing_input` | list of missing fields | asks the user for exactly those fields |
| `invalid_input` | list of wrong values | tells the user what is wrong |
| `not_found` | e.g. unknown customer ID | explains it, asks for the data |
| `error` | e.g. Neo4j unreachable | explains it, continues with other tools |

### Tool 1 - ML classification (`ml/`)
- **Data:** `customer_churn_dataset-training-master.csv` (440,832 customers, 12
  columns, target `Churn` 0/1). Not in git - put it in `data/`.
- **Training:** [`ml/train.py`](ml/train.py) drops `CustomerID` (an identifier is
  not behaviour), removes empty/duplicate rows and trains a scikit-learn
  **Pipeline** = `OneHotEncoder` (Gender, Subscription Type, Contract Length)
  + `RandomForestClassifier(100 trees, max_depth 10)`. 80/20 stratified split,
  test accuracy ~0.99 ([`ml/metrics.json`](ml/metrics.json)).
- **Why a Pipeline:** the old notebook model (`ml/model_RF.pkl`) was saved without
  its scaler and label encoders, so it could not be used on new inputs. The
  Pipeline saves preprocessing and model together in `ml/churn_pipeline.joblib`.
- **Prediction:** [`ml/predict.py`](ml/predict.py) `predict_churn(dict)` validates
  the 10 features (types, allowed values, ranges) and returns
  `churn_probability`, `prediction`, `risk_level` (low < 0.4 <= medium < 0.7 <= high).

### Tool 2 - Vector database (`chromadb_module/`)
- **Documents:** 9 retention policy documents in
  [`chromadb_module/retention_docs/`](chromadb_module/retention_docs/) (payment
  delay, support calls, low usage, onboarding, win-back, plans, contracts,
  high-value customers, communication tone).
- **Chunking:** split by `##` heading, long sections by paragraph (600 chars,
  100 overlap); metadata = source file, title, section, topic -> 44 chunks.
- **Embeddings:** `all-MiniLM-L6-v2` through Chroma's built-in ONNX runtime (no
  PyTorch needed). Cosine similarity.
- **Search:** `search_retention_policies(query, topic=None, top_k=3)` returns
  the passages with source file and similarity score; `topic` filters by
  document topic.

### Tool 3 - Graph database (`neo4j_module/`)
- **Customer graph** ([`import_data.py`](neo4j_module/import_data.py)): one
  `Customer` node per CSV row linked to `Gender`, `SubscriptionType`,
  `ContractLength`, `ChurnStatus`.
- **Retention knowledge graph** ([`knowledge_graph.py`](neo4j_module/knowledge_graph.py)):
  `Segment`, `Offer` and `EligibilityRule` nodes, `UPGRADES_TO` paths between
  plans and contracts.
  > **Note:** the offers catalogue (9 offers, 8 segments, 10 rules) is a
  > **sample written for this project**, consistent with the retention documents.
  > It is not real company data.
- **Queries** (`query_type`): `customer_profile`, `offers_for_customer`
  (profile + segments + eligible / not-eligible offers with the reasons),
  `offers_for_profile` (same check for a new customer), `plan_offers`,
  `segments`, `upgrade_paths`, `subscription_churn_summary`,
  `customers_by_churn`, `graph_statistics`.

## 3. The agent loop

Code: [`Customer-Churn-Agent/agent/`](Customer-Churn-Agent/agent/) (`graph.py`,
`nodes.py`, `routing.py`, `state.py`, `prompts.py`).

| Requirement | Where |
|---|---|
| Max 5 iterations, counter in state | `state.iteration_count`, `routing.route_after_tools` (>= 5 -> `final`) |
| Chooses tools dynamically, may stop early | `agent` node: LLM with `bind_tools`; no tool call -> END |
| Asks for missing info | `predict_churn` returns `missing_input`; prompt says ask, not guess |
| Invalid input / tool errors do not crash | tools return JSON errors; `ToolNode(handle_tool_errors=True)`; try/except in every node |
| Tool results passed back as JSON | every tool returns `json.dumps({...})` -> `ToolMessage` |
| Logs every iteration | `state.tool_logs`: `iteration`, `action`, `tool_input`, `tool_output` (shown in the UI trace) |
| Answer grounded in tool results | system prompt rules + sources named in the answer |
| 5 iterations used -> found + unresolved | `final` node prompt |

## 4. Run with Docker (recommended)

Needs Docker Desktop. Runs Neo4j 5 + the Streamlit app.

```powershell
git clone https://github.com/ABDULLAH-ibrahimm/customer-churn-retention-agent.git
cd customer-churn-retention-agent
copy .env.example .env        # then edit .env: GROQ_API_KEY and NEO4J_PASSWORD
mkdir data                    # put customer_churn_dataset-training-master.csv here
docker compose up --build -d
docker compose logs -f app    # wait for "[bootstrap] neo4j: Neo4j ready ..."
```

- App: <http://localhost:8501> - the sidebar must show 3 green tools.
- Neo4j Browser: <http://localhost:7474> (user `neo4j`, your password).
- First start: downloads the embedding model (~80 MB), ingests ChromaDB and
  imports `NEO4J_IMPORT_LIMIT` customers (default 50,000, ~1 minute).
  Later starts are fast: `scripts/bootstrap.py` is idempotent.
- Command-line chat: `docker compose exec app sh -c "cd Customer-Churn-Agent && python main.py"`
- Stop: `docker compose down` (data stays in Docker volumes;
  `docker compose down -v` deletes it).

## 5. Run without Docker

Needs Python 3.13 and a Neo4j 5 database (Neo4j Desktop, or a free
[Neo4j Aura](docs/deploy_streamlit_cloud.md#step-1---create-a-neo4j-aura-free-instance) instance).

```powershell
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # set GROQ_API_KEY, NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD
python scripts/bootstrap.py   # ChromaDB ingest + model check + Neo4j seed/import
streamlit run streamlit_app.py
```

Individual steps (if you want to run them one by one):

```powershell
python ml/train.py --csv data/customer_churn_dataset-training-master.csv   # retrain model
cd chromadb_module; python ingest.py; cd ..                                # rebuild ChromaDB
cd neo4j_module; python knowledge_graph.py; python import_data.py ../data/customer_churn_dataset-training-master.csv --limit 50000; cd ..
```

The ChromaDB store (`chromadb_module/chroma_store/`) is not in git; it is
rebuilt from `retention_docs/` by `ingest.py` / `bootstrap.py`.

## 6. Deploy on Streamlit Community Cloud

Step-by-step guide: **[docs/deploy_streamlit_cloud.md](docs/deploy_streamlit_cloud.md)**
(Neo4j Aura Free, importing 20,000 customers, secrets, main file `streamlit_app.py`).
If Neo4j is unreachable the app still starts: the other two tools work and the
sidebar shows the Neo4j error.

## 7. Tests and test logs

```powershell
# inside Docker
docker compose exec app python -m pytest -q                         # tools + agent (20 tests)
docker compose exec app sh -c "cd chromadb_module && python -m pytest tests -q"
docker compose exec app python scripts/run_test_cases.py            # 5 end-to-end cases with the LLM

# without Docker: the same commands without "docker compose exec app"
```

| File | What it tests |
|---|---|
| [`tests/test_tools.py`](tests/test_tools.py) | each tool on its own: valid input, missing / invalid input, unknown customer, bad plan, empty query (Neo4j tests are skipped if Neo4j is down) |
| [`tests/test_agent_loop.py`](tests/test_agent_loop.py) | with a fake LLM that always calls a tool: the loop stops after 5 iterations and the `final` node answers |
| [`Customer-Churn-Agent/tests/test_agent.py`](Customer-Churn-Agent/tests/test_agent.py) | routing functions |
| [`chromadb_module/tests/test_chroma.py`](chromadb_module/tests/test_chroma.py) | chunking, ingestion, search, topic filter |
| [`scripts/run_test_cases.py`](scripts/run_test_cases.py) | the agent end-to-end; writes [`logs/test_logs.md`](logs/test_logs.md) and `logs/test_logs.json` |

End-to-end cases (results in [`logs/test_logs.md`](logs/test_logs.md)):

| Case | Question | Tools used |
|---|---|---|
| a | Is customer 2 likely to churn? What offers can we give them? | graph (offers_for_customer) -> predict_churn -> policies |
| b | Full description of a new customer | predict_churn -> policies -> graph (offers_for_profile) |
| c | Predict churn for a 40 year old customer. | none: asks for the 9 missing fields |
| d | Is customer 999999999 likely to churn? | graph -> `not_found`, asks for the data |
| e | What does our retention policy say about customers who pay late? | policies only |

## 8. Project structure

```text
streamlit_app.py              Streamlit chat UI (entry point, also on Streamlit Cloud)
Customer-Churn-Agent/
  agent/                      LangGraph: state, nodes, routing, graph, system prompt
  integration/dependencies.py the 3 tools + LLM factory
  main.py                     command-line chat
  tests/test_agent.py
ml/                           train.py, predict.py, churn_pipeline.joblib, metrics.json, notebook
chromadb_module/              chunking, embeddings, ingest, search, vector_service, retention_docs/
neo4j_module/                 database, schema, import_data, knowledge_graph, queries, graph_service
scripts/bootstrap.py          one-command setup of all three tools (idempotent)
scripts/run_test_cases.py     end-to-end test cases -> logs/
tests/                        tool tests + agent loop test
docs/                         architecture.md, deploy_streamlit_cloud.md
logs/                         test_logs.md / test_logs.json
Dockerfile, docker-compose.yml, requirements.txt, .env.example, .streamlit/secrets.toml.example
```

Secrets: `.env` and `.streamlit/secrets.toml` are git-ignored. Never commit API keys.

## 9. Team roles

| Person | Name | Responsibility |
|---|---|---|
| 1 | | Machine learning model (`ml/`) |
| 2 | | ChromaDB retention knowledge base (`chromadb_module/`) |
| 3 | | Neo4j graph (`neo4j_module/`) |
| 4 | | LangGraph workflow (`Customer-Churn-Agent/agent/`) |
| 5 | | LLM and tool integration (`Customer-Churn-Agent/integration/`) |
| 6 | | Streamlit UI, Docker, testing, documentation |
