"""Load retention documents and split them into chunks.

Strategy: split each markdown document by its `##` headings first (so a chunk
never mixes two topics), then split long sections by paragraph with a small
overlap. Every chunk keeps the document title and section heading as metadata
and as a text prefix, which helps retrieval.
"""
import re
from pathlib import Path

from config import CHUNK_OVERLAP, CHUNK_SIZE, DOCS_DIR


def parse_front_matter(text):
    """Return (metadata dict, body) for a file with simple `key: value` front matter."""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.DOTALL)
    if not match:
        return {}, text
    meta = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta, match.group(2)


def split_sections(body):
    """Split markdown body into (heading, text) pairs using `##` headings."""
    sections, heading, buffer = [], "Introduction", []
    for line in body.splitlines():
        if line.startswith("## "):
            if "".join(buffer).strip():
                sections.append((heading, "\n".join(buffer).strip()))
            heading, buffer = line[3:].strip(), []
        elif line.startswith("# "):
            continue  # document title is stored separately
        else:
            buffer.append(line)
    if "".join(buffer).strip():
        sections.append((heading, "\n".join(buffer).strip()))
    return sections


def split_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Split text on paragraph boundaries into pieces of at most `chunk_size` characters."""
    if len(text) <= chunk_size:
        return [text]
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, current = [], ""
    for para in paragraphs:
        if current and len(current) + len(para) + 2 > chunk_size:
            chunks.append(current)
            tail = current[-overlap:] if overlap else ""
            current = (tail.split(" ", 1)[-1] + "\n\n" + para) if tail else para
        else:
            current = f"{current}\n\n{para}" if current else para
    if current:
        chunks.append(current)
    return chunks


def load_documents(docs_dir=DOCS_DIR):
    docs_dir = Path(docs_dir)
    files = sorted(docs_dir.glob("*.md")) + sorted(docs_dir.glob("*.txt"))
    if not files:
        raise FileNotFoundError(f"No .md or .txt documents found in {docs_dir}")
    documents = []
    for path in files:
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        documents.append({
            "source": path.name,
            "title": meta.get("title", path.stem),
            "topic": meta.get("topic", "general"),
            "risk_signal": meta.get("risk_signal", "general"),
            "body": body,
        })
    return documents


def chunk_documents(documents, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Return a list of {id, text, metadata} ready to be stored in ChromaDB."""
    chunks = []
    for doc in documents:
        index = 0
        for heading, section_text in split_sections(doc["body"]):
            for piece in split_text(section_text, chunk_size, overlap):
                chunks.append({
                    "id": f"{Path(doc['source']).stem}-{index:03d}",
                    "text": f"{doc['title']} - {heading}\n{piece}",
                    "metadata": {
                        "source": doc["source"],
                        "title": doc["title"],
                        "section": heading,
                        "topic": doc["topic"],
                        "risk_signal": doc["risk_signal"],
                        "chunk_index": index,
                    },
                })
                index += 1
    return chunks
