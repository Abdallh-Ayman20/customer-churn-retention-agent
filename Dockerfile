# Image of the Streamlit app (the agent + the 3 tools).
# Neo4j runs in its own container (see docker-compose.yml).

# Python 3.13 on a small Debian Linux
FROM python:3.13-slim

# Do not write .pyc files, print logs immediately, do not keep pip's download cache
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# All project files live in /app inside the container
WORKDIR /app

# Install the libraries first: this layer is cached, so changing the code
# does not reinstall everything
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy the project code (files in .dockerignore are skipped: .env, data, ...)
COPY . .

# Streamlit listens on port 8501
EXPOSE 8501
# Docker marks the container "healthy" when Streamlit answers
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1

# On start: bootstrap (ingest ChromaDB, train model if missing, seed + import Neo4j;
# all steps are skipped if already done) and then start the web app
CMD ["sh", "-c", "python scripts/bootstrap.py && streamlit run streamlit_app.py --server.address=0.0.0.0 --server.port=8501"]
