# Architecture

## 1. LangGraph workflow

The agent is a LangGraph `StateGraph` with three nodes
(`Customer-Churn-Agent/agent/graph.py`).

```mermaid
flowchart TD
    START([START]) --> agent

    agent["<b>agent</b> node (LLM)<br/>reads the messages + previous tool results<br/>and decides: call tool(s) or answer"]
    tools["<b>tools</b> node (ToolNode)<br/>runs the selected tool(s)<br/>iteration_count + 1"]
    final["<b>final</b> node (LLM, no tools)<br/>summarises what was found<br/>and what is still unresolved"]

    agent -- "route_after_agent:<br/>AIMessage has tool_calls" --> tools
    agent -- "route_after_agent:<br/>no tool_calls (answer or question to user)<br/>or LLM error" --> END([END])
    tools -- "route_after_tools:<br/>iteration_count < 5" --> agent
    tools -- "route_after_tools:<br/>iteration_count >= 5" --> final
    final --> END
```

**State** (`agent/state.py`)

| Field | Type | Purpose |
|---|---|---|
| `messages` | list of messages (`add_messages` reducer) | user question, LLM replies, tool results (JSON) |
| `iteration_count` | int | number of tool rounds done; the loop stops at 5 |
| `tool_logs` | list of dicts (appended) | one entry per step: `iteration`, `action`, `tool_input`, `tool_output` |
| `final_answer` | str | text shown to the user |

**One iteration** = the LLM picks an action and the tools node runs it.
The LLM may stop early (answer, or ask the user for missing information).
If 5 tool rounds are used, the `final` node answers with what was found and
what is unresolved.

## 2. Tools and data stores

```mermaid
flowchart LR
    UI["Streamlit chat<br/>streamlit_app.py"] --> AG["LangGraph agent<br/>(Groq LLM: openai/gpt-oss-120b)"]
    CLI["Command line<br/>Customer-Churn-Agent/main.py"] --> AG

    AG -->|"predict_churn(10 features)"| T1
    AG -->|"search_retention_policies(query, topic, top_k)"| T2
    AG -->|"query_customer_graph(query_type, ...)"| T3

    subgraph T1 [Tool 1 - Machine Learning]
        P["ml/predict.py<br/>validate input"] --> M[("ml/churn_pipeline.joblib<br/>OneHotEncoder + RandomForest")]
    end
    subgraph T2 [Tool 2 - Vector DB]
        VS["chromadb_module/vector_service.py"] --> C[("ChromaDB<br/>44 chunks of 9 retention docs<br/>MiniLM ONNX embeddings")]
    end
    subgraph T3 [Tool 3 - Graph DB]
        GS["neo4j_module/graph_service.py"] --> N[("Neo4j<br/>Customer, Segment, Offer,<br/>EligibilityRule, SubscriptionType,<br/>ContractLength")]
    end
```

All three tools live in `Customer-Churn-Agent/integration/dependencies.py`.
Each returns a **JSON string** with a `status` field
(`ok`, `missing_input`, `invalid_input`, `not_found`, `error`) and never raises,
so a broken database or a bad argument becomes a message the LLM can react to.

## 3. Neo4j graph model

```mermaid
flowchart LR
    Customer -->|HAS_SUBSCRIPTION_TYPE| SubscriptionType
    Customer -->|HAS_CONTRACT_LENGTH| ContractLength
    Customer -->|HAS_GENDER| Gender
    Customer -->|HAS_CHURN_STATUS| ChurnStatus
    Offer -->|AVAILABLE_ON| SubscriptionType
    Offer -->|TARGETS| Segment
    Offer -->|REQUIRES| EligibilityRule
    Segment -->|DEFINED_BY| EligibilityRule
    SubscriptionType -->|UPGRADES_TO| SubscriptionType
    ContractLength -->|UPGRADES_TO| ContractLength
```

- `Customer`, `Gender`, `ChurnStatus` and the customer links come from the CSV
  (`neo4j_module/import_data.py`).
- `Segment`, `Offer`, `EligibilityRule` and the upgrade paths are the retention
  knowledge (`neo4j_module/knowledge_graph.py`). The offers are a **sample
  catalogue written for this project**.
- An offer is *eligible* for a customer when every `EligibilityRule` it
  `REQUIRES` is true for the customer's values (`graph_service.evaluate_offers`).

## 4. Example flow (customer ID)

```mermaid
sequenceDiagram
    participant U as User
    participant A as agent (LLM)
    participant T as tools
    U->>A: Is customer 2 likely to churn? What offers can we give them?
    A->>T: iteration 1: query_customer_graph(offers_for_customer, 2)
    T-->>A: {"status":"ok", customer profile, segments, eligible offers}
    A->>T: iteration 2: predict_churn(stored values)
    T-->>A: {"status":"ok", churn_probability 0.97, risk "high"}
    A->>T: iteration 3: search_retention_policies("payment delay 18 days, 5 support calls ...")
    T-->>A: {"status":"ok", passages + source files}
    A-->>U: Risk, why, eligible offers, actions (with sources)
```

Real runs of this and the other test cases are in [`logs/test_logs.md`](../logs/test_logs.md).
