
from qdrant_client import models

from app.rag.embeddings import generate_embedding


COLLECTION_NAME = "sushi_knowledge"

DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "bm25"



def format_results(points):

    results = []

    for point in points:

        payload = point.payload or {}

        results.append({
            "score": float(point.score),
            "document": payload.get("document"),
            "category": payload.get("category"),
            "policy_type": payload.get("policy_type"),
            "version": payload.get("version"),
            "status": payload.get("status"),
            "section": payload.get("section"),
            "content": payload.get("content")
        })

    return results

def dense_search(query, client, model, top_k=5):

    query_vector = generate_embedding(query, model)

    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector.tolist(),
        using=DENSE_VECTOR_NAME,
        limit=top_k,
        with_payload=True
    )

    return format_results(response.points)


def sparse_search(query, client, sparse_model, top_k=5):

    sparse_embedding = list(
        sparse_model.query_embed(query)
    )[0]

    sparse_vector = models.SparseVector(
        indices=sparse_embedding.indices.tolist(),
        values=sparse_embedding.values.tolist()
    )

    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query=sparse_vector,
        using=SPARSE_VECTOR_NAME,
        limit=top_k,
        with_payload=True
    )

    return format_results(response.points)


def hybrid_search(
    query,
    client,
    model,
    sparse_model,
    top_k=5,
    candidate_k=20
):

    dense_vector = generate_embedding(query, model)

    sparse_embedding = list(
        sparse_model.query_embed(query)
    )[0]

    sparse_vector = models.SparseVector(
        indices=sparse_embedding.indices.tolist(),
        values=sparse_embedding.values.tolist()
    )

    response = client.query_points(
        collection_name=COLLECTION_NAME,

        prefetch=[
            models.Prefetch(
                query=dense_vector.tolist(),
                using=DENSE_VECTOR_NAME,
                limit=candidate_k
            ),

            models.Prefetch(
                query=sparse_vector,
                using=SPARSE_VECTOR_NAME,
                limit=candidate_k
            )
        ],

        query=models.FusionQuery(
            fusion=models.Fusion.RRF
        ),

        limit=top_k,
        with_payload=True
    )

    return format_results(response.points)
