"""Embedding function used for both ingestion and search (must be the same for both)."""
import hashlib
import re

from config import EMBEDDING_BACKEND, EMBEDDING_MODEL


from chromadb import EmbeddingFunction


class HashEmbeddingFunction(EmbeddingFunction):
    """Offline fallback for tests only. Bag-of-words hashing: same words give similar
    vectors, but it does NOT understand meaning. Use sentence-transformers for real work."""

    def __init__(self, dim=384):
        self.dim = dim

    @staticmethod
    def build_from_config(config):
        return HashEmbeddingFunction(**config)

    def get_config(self):
        return {"dim": self.dim}

    def embed_query(self, input):
        return self.__call__(input)

    def name(self):
        return "hash-bow"

    def __call__(self, input):
        vectors = []
        for text in input:
            vec = [0.0] * self.dim
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                h = int(hashlib.md5(word.encode()).hexdigest(), 16)
                vec[h % self.dim] += 1.0
            norm = sum(v * v for v in vec) ** 0.5 or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


def get_embedding_function():
    if EMBEDDING_BACKEND == "hash":
        return HashEmbeddingFunction()
    if EMBEDDING_BACKEND == "onnx":
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
        return ONNXMiniLM_L6_V2()
    if EMBEDDING_BACKEND == "sentence-transformers":
        from chromadb.utils import embedding_functions
        return embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBEDDING_MODEL)
    raise ValueError(f"Unknown EMBEDDING_BACKEND: {EMBEDDING_BACKEND}")
