# Customer Churn Retention Agent -- ChromaDB (Person 2)

## 1. Overview
This module is the **retention knowledge base**. It stores retention documents in ChromaDB
and exposes semantic search so the agent can answer: *"What should we do to keep this customer?"*

Neo4j (Person 3) holds **facts about customers**. ChromaDB holds **advice on what to do**.

## 2. Pipeline
```text
retention_docs/*.md -> chunking.py -> embeddings.py -> ChromaDB (chroma_store/) -> search.py -> vector_service.py
```
1. **Collect**: 9 documents in `retention_docs/`, one per churn driver found in the dataset
   (payment delay, support calls, usage, contract length, tenure, inactivity, subscription tier,
   high spend) plus communication guidelines.
2. **Chunk**: split by `##` headings, then by paragraph (max 600 chars, 100 overlap). Each chunk keeps
   the document title and section heading. Result: **44 chunks**.
3. **Embed**: `all-MiniLM-L6-v2` (sentence-transformers), the same model for ingestion and search.
4. **Store**: persistent ChromaDB collection `retention_knowledge`, cosine distance.
5. **Search**: `semantic_search(query, top_k, topic=None)` returns text, source, section, topic and score.

Chunk metadata: `source`, `title`, `section`, `topic`, `risk_signal`, `chunk_index`.

> **Note on content:** the documents are an internal retention playbook written for this project
> using standard retention practice. They are not copied from external sources. To add your own,
> drop `.md`/`.txt` files in `retention_docs/` (optional front matter: `title`, `topic`, `risk_signal`)
> and re-run `python ingest.py`.

## 3. Setup
```bash
pip install -r requirements.txt
copy .env.example .env      # optional, defaults work
python ingest.py
```
The first run downloads the embedding model (~90 MB), so internet is needed once.
Re-running `ingest.py` rebuilds the collection from scratch.

## 4. Integration interface for Person 5 / LangGraph
```python
from vector_service import (
    retention_search_tool,
    retention_topic_search_tool,
    retention_for_customer_tool,
    vector_statistics_tool,
)
```
| Function | Parameters | Purpose |
|---|---|---|
| `retention_search_tool` | `query: str`, `top_k: int = 3` | Semantic search over all documents |
| `retention_topic_search_tool` | `query: str`, `topic: str`, `top_k: int = 3` | Search inside one topic |
| `retention_for_customer_tool` | `profile: dict`, `top_k: int = 6` | Advice matched to a customer's risk signals |
| `vector_statistics_tool` | none | Number of stored chunks |

Valid topics: `payment_delay`, `support_calls`, `low_usage`, `contract`, `tenure`, `inactivity`,
`subscription`, `high_value`, `communication`.

### Combining with Neo4j and the ML model
```python
from graph_service import customer_profile_tool          # Person 3
from vector_service import retention_for_customer_tool   # Person 2

profile = customer_profile_tool(2)                        # dict from Neo4j
advice = retention_for_customer_tool(profile)
print(advice["signals"])      # e.g. ['payment_delay', 'support_calls', 'Basic_plan']
for r in advice["results"]:
    print(r["title"], "|", r["section"], "|", r["score"])
```
`retention_for_customer_tool` runs one search per detected risk signal and merges the results,
so each problem is covered. The thresholds (e.g. payment delay > 7 days, support calls >= 5)
only choose *which advice to retrieve*. They are simple rules, not model outputs. Person 5 can
pass the ML churn probability to the LLM separately.

These are plain Python functions, not yet LangChain tools. Person 5 can wrap them.

## 5. Tests
```bash
python -m pytest tests -q                                   # structure tests, offline
EMBEDDING_BACKEND=sentence-transformers python -m pytest tests -q   # also checks retrieval quality
```
`EMBEDDING_BACKEND=hash` is an offline stand-in for tests only (word matching, no meaning).
Never use it in the real project.

## 6. Files
| File | Responsibility |
|---|---|
| `config.py` | Paths and settings from `.env` |
| `chunking.py` | Load documents and split into chunks |
| `embeddings.py` | Embedding function |
| `vector_store.py` | ChromaDB connection |
| `ingest.py` | Build the vector store |
| `search.py` | Semantic search |
| `vector_service.py` | Public functions for the agent |
| `retention_docs/` | Knowledge base documents |
| `tests/` | Tests |

## 7. Handoff notes
Send all files above **except** `chroma_store/` (rebuilt locally in seconds by `python ingest.py`).
Unlike Neo4j, no server is needed: ChromaDB runs inside Python.
