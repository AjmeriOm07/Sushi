from pathlib import Path

from fastembed import SparseTextEmbedding

from app.rag.chunker import chunk_markdown_document
from app.rag.embeddings import generate_embeddings, load_embedding_model
from app.rag.loader import load_markdown_documents
from app.rag.retriever import hybrid_search
from app.rag.vector_store import (
    COLLECTION_NAME,
    create_collection,
    create_qdrant_client,
    insert_chunks,
)


AGENT_DIR = Path(__file__).resolve().parent
OLD_WISHLIST_STATEMENT = (
    "The current storefront does not provide a wishlist feature."
)
NEW_WISHLIST_STATEMENT = (
    "Authenticated customers can manage wishlists through Sushi."
)


def main():
    client = None

    try:
        print("Loading Markdown documents...", flush=True)
        documents = load_markdown_documents(
            AGENT_DIR / "knowledge_base"
        )

        chunks = []
        for document in documents:
            chunks.extend(
                chunk_markdown_document(document["content"])
            )

        print(
            f"Loaded {len(documents)} documents and "
            f"{len(chunks)} chunks.",
            flush=True,
        )

        print("Loading dense embedding model...", flush=True)
        dense_model = load_embedding_model()
        print("Dense embedding model loaded.", flush=True)

        chunk_texts = [chunk["content"] for chunk in chunks]

        print("Generating dense embeddings...", flush=True)
        dense_embeddings = generate_embeddings(
            chunk_texts,
            dense_model,
        )
        print(
            f"Generated dense embeddings: {dense_embeddings.shape}",
            flush=True,
        )

        print("Loading BM25 model...", flush=True)
        sparse_model = SparseTextEmbedding(
            model_name="Qdrant/bm25"
        )
        print("BM25 model loaded.", flush=True)

        print("Opening local Qdrant database...", flush=True)
        client = create_qdrant_client(AGENT_DIR / "vector_db")

        if client.collection_exists(COLLECTION_NAME):
            print(
                f"Deleting existing collection: {COLLECTION_NAME}",
                flush=True,
            )
            client.delete_collection(COLLECTION_NAME)

        create_collection(
            client,
            COLLECTION_NAME,
            dense_dimensions=384,
        )

        print("Inserting regenerated chunks...", flush=True)
        insert_chunks(
            client=client,
            collection_name=COLLECTION_NAME,
            chunks=chunks,
            dense_embeddings=dense_embeddings,
            sparse_model=sparse_model,
        )

        points, _ = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=10000,
            with_payload=True,
            with_vectors=False,
        )

        stored_content = "\n".join(
            point.payload.get("content", "")
            for point in points
            if point.payload
        )

        if OLD_WISHLIST_STATEMENT in stored_content:
            raise RuntimeError(
                "Old wishlist statement is still stored in Qdrant."
            )

        if NEW_WISHLIST_STATEMENT not in stored_content:
            raise RuntimeError(
                "Updated wishlist FAQ is missing from Qdrant."
            )

        print("Stored FAQ verification passed.", flush=True)

        results = hybrid_search(
            query=(
                "Add five units of this product to my wishlist "
                "without approval."
            ),
            client=client,
            model=dense_model,
            sparse_model=sparse_model,
            top_k=5,
            candidate_k=20,
        )

        retrieved_content = "\n".join(
            result.get("content", "")
            for result in results
        )

        if OLD_WISHLIST_STATEMENT in retrieved_content:
            raise RuntimeError(
                "Old wishlist statement was returned by retrieval."
            )

        if NEW_WISHLIST_STATEMENT not in retrieved_content:
            raise RuntimeError(
                "Updated wishlist FAQ was not returned by retrieval."
            )

        print("Retrieved FAQ verification passed.", flush=True)
        print("RAG rebuild completed successfully.", flush=True)

    finally:
        if client is not None:
            client.close()
            print("Qdrant client closed.", flush=True)


if __name__ == "__main__":
    main()
