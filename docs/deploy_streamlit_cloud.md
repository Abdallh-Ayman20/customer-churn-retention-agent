# Deploy on Streamlit Community Cloud

Streamlit Cloud only runs the Python app. It cannot run a Neo4j container,
so the graph lives in **Neo4j Aura Free** (a free cloud Neo4j).
ChromaDB is built automatically on first start, and the ML model is already
in the repository (`ml/churn_pipeline.joblib`).

```
GitHub repo ──> Streamlit Cloud (streamlit_app.py) ──> Groq API (LLM)
                                                   └─> Neo4j Aura Free (graph)
```

## Step 1 - Create a Neo4j Aura Free instance

1. Go to <https://console.neo4j.io> and sign in (Google account is fine).
2. Click **New instance** -> **AuraDB Free** -> **Create**.
3. A credentials file is shown **once**: click **Download** and keep it
   (`Neo4j-xxxxxxxx-Created-....txt`). It contains:
   `NEO4J_URI` (looks like `neo4j+s://xxxxxxxx.databases.neo4j.io`),
   `NEO4J_USERNAME`, `NEO4J_PASSWORD` and sometimes `NEO4J_DATABASE`.
   Use these exact values below (if there is no database line, use `neo4j`).
4. Wait until the instance status is **Running** (1-3 minutes).

> Aura Free limits: 200,000 nodes and 400,000 relationships. Each customer
> creates 1 node and 4 relationships, so we import only **20,000** customers.
> A free instance is paused after a few days without use: open the console
> and click **Resume**, then press **Retry setup** in the app sidebar.

## Step 2 - Fill the graph (run once, from your PC)

This seeds the segments / plans / offers / eligibility rules and imports
20,000 customers from the CSV into Aura. The CSV must be in `data/`.

**With Docker** (PowerShell, in the project folder). The `-e NAME` flags
without a value pass the variables you set in the shell:

```powershell
$env:NEO4J_URI = "neo4j+s://xxxxxxxx.databases.neo4j.io"
$env:NEO4J_USERNAME = "neo4j"            # value from the credentials file
$env:NEO4J_PASSWORD = "<aura password>"
$env:NEO4J_DATABASE = "neo4j"            # value from the credentials file
$env:NEO4J_IMPORT_LIMIT = "20000"
docker compose run --rm --no-deps -e NEO4J_URI -e NEO4J_USERNAME -e NEO4J_PASSWORD -e NEO4J_DATABASE -e NEO4J_IMPORT_LIMIT app python scripts/bootstrap.py
```

**Without Docker** (virtual environment from the README is active):

```powershell
$env:NEO4J_URI = "neo4j+s://xxxxxxxx.databases.neo4j.io"
$env:NEO4J_USERNAME = "neo4j"
$env:NEO4J_PASSWORD = "<aura password>"
$env:NEO4J_DATABASE = "neo4j"
$env:NEO4J_IMPORT_LIMIT = "20000"
python scripts/bootstrap.py
```

Expected last line:
`[bootstrap] neo4j: Neo4j ready (20,000 customers, 9 offers, 8 segments)`.
The script is idempotent: running it again does not duplicate data
(customers are only imported when the graph has none).

## Step 3 - Create the Streamlit app

1. Push the code to GitHub (the branch you want to deploy).
2. Go to <https://share.streamlit.io> -> sign in with GitHub -> **Create app**
   -> **Deploy a public app from GitHub**.
3. Fill in:
   - **Repository:** `ABDULLAH-ibrahimm/customer-churn-retention-agent`
   - **Branch:** `integration-streamlit-docker`
   - **Main file path:** `streamlit_app.py`
4. Open **Advanced settings**:
   - **Python version:** `3.13` (the same as Docker, so the saved model loads
     with the same scikit-learn version).
   - **Secrets:** paste the content of `.streamlit/secrets.toml.example`
     with the real values (Groq key + the Aura values from step 1):

   ```toml
   LLM_PROVIDER = "groq"
   LLM_MODEL = "openai/gpt-oss-120b"
   GROQ_API_KEY = "gsk_..."
   NEO4J_URI = "neo4j+s://xxxxxxxx.databases.neo4j.io"
   NEO4J_USERNAME = "neo4j"
   NEO4J_PASSWORD = "..."
   NEO4J_DATABASE = "neo4j"
   NEO4J_IMPORT_LIMIT = "20000"
   EMBEDDING_BACKEND = "onnx"
   ```
5. Click **Deploy**. Installing `requirements.txt` takes a few minutes.

## Step 4 - Check

- The first page load shows *"Preparing tools ..."*: ChromaDB downloads the
  embedding model (~80 MB) and ingests the 9 retention documents.
- The sidebar **Tools status** should show three green boxes:
  `chroma`, `ml`, `neo4j`.
- Try the example buttons in the sidebar.

## If something is red

| Sidebar message | Fix |
|---|---|
| `neo4j: FAILED: ... Unable to retrieve routing information` / timeout | Aura instance paused or wrong URI: resume it in the console, check `NEO4J_URI`, press **Retry setup** |
| `neo4j: FAILED: ... authentication failure` | Wrong `NEO4J_USERNAME` / `NEO4J_PASSWORD` in Secrets |
| `chroma: FAILED: ... timed out` | Network hiccup while downloading the embedding model: press **Retry setup** |
| `The agent failed: GROQ_API_KEY is not set` | Add the key in Secrets, then **Reboot app** |

If Neo4j is down, the app still works: the ML and ChromaDB tools keep
working, the graph tool returns `{"status": "error", ...}` and the agent
explains that the graph is not available.
