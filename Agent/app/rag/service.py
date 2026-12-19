
import hashlib
import time
from collections import OrderedDict
from pathlib import Path

from fastembed import SparseTextEmbedding

from app.rag.embeddings import load_embedding_model
from app.rag.vector_store import (
    COLLECTION_NAME,
    create_qdrant_client
)
from app.rag.retriever import hybrid_search


AGENT_DIR = Path(__file__).resolve().parents[2]


class RAGService:

    CACHE_TTL_SECONDS = 300
    CACHE_MAX_ENTRIES = 128

    def __init__(self, top_k=5, candidate_k=20):

        print("Loading RAG components...")

        # Load the dense embedding model once.
        self.embedding_model = load_embedding_model()

        # Load the sparse BM25 model once.
        self.sparse_model = SparseTextEmbedding(
            model_name="Qdrant/bm25"
        )

        # Open the existing persistent Qdrant database.
        self.client = create_qdrant_client(
            AGENT_DIR / "vector_db"
        )

        if not self.client.collection_exists(COLLECTION_NAME):
            self.client.close()
            raise RuntimeError(
                f"Qdrant collection '{COLLECTION_NAME}' does not exist. "
                "Build and populate the knowledge base first."
            )

        self.top_k = top_k
        self.candidate_k = candidate_k
        self._retrieval_cache = OrderedDict()

        print("RAG components loaded successfully.")

    def retrieve_context(self, query):
        cache_key = hashlib.sha256(query.encode("utf-8")).digest()
        now = time.monotonic()
        cached = self._retrieval_cache.get(cache_key)

        if cached is not None:
            expires_at, context = cached
            if expires_at > now:
                self._retrieval_cache.move_to_end(cache_key)
                return context
            del self._retrieval_cache[cache_key]

        results = hybrid_search(
            query=query,
            client=self.client,
            model=self.embedding_model,
            sparse_model=self.sparse_model,
            top_k=self.top_k,
            candidate_k=self.candidate_k
        )

        context_parts = []

        for index, result in enumerate(results or [], start=1):

            context_parts.append(
                f"""Source {index}
Document: {result.get('document')}
Section: {result.get('section')}
Status: {result.get('status')}
Content:
{result.get('content')}
"""
            )

        context = "\n\n".join(context_parts)
        self._retrieval_cache[cache_key] = (
            now + self.CACHE_TTL_SECONDS,
            context,
        )
        self._retrieval_cache.move_to_end(cache_key)

        while len(self._retrieval_cache) > self.CACHE_MAX_ENTRIES:
            self._retrieval_cache.popitem(last=False)

        return context

    def close(self):
        self._retrieval_cache.clear()
        self.client.close()
