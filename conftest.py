"""pytest setup: make the project folders importable from any test file.

The code is split in folders that are not Python packages (ml/, chromadb_module/,
neo4j_module/, Customer-Churn-Agent/), so we add them to sys.path here once.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for folder in ("Customer-Churn-Agent", "ml", "chromadb_module", "neo4j_module", "scripts"):
    path = str(ROOT / folder)
    if path not in sys.path:
        sys.path.insert(0, path)
