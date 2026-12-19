
from qdrant_client import QdrantClient, models
from pathlib import Path


COLLECTION_NAME = "sushi_knowledge"
DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "bm25"


def create_qdrant_client(storage_path):
    client = QdrantClient(path=str(storage_path))
    return client


def create_collection(client, collection_name, dense_dimensions=384):

    if client.collection_exists(collection_name):
        print(f"Collection '{collection_name}' already exists.")
        return

    client.create_collection(
        collection_name=collection_name,

        vectors_config={
            DENSE_VECTOR_NAME: models.VectorParams(
                size=dense_dimensions,
                distance=models.Distance.COSINE
            )
        },

        sparse_vectors_config={
            SPARSE_VECTOR_NAME: models.SparseVectorParams(
                modifier=models.Modifier.IDF
            )
        }
    )

    print(f"Collection '{collection_name}' created successfully.")


def insert_chunks(
    client,
    collection_name,
    chunks,
    dense_embeddings,
    sparse_model
):

    chunk_texts = [chunk["content"] for chunk in chunks]

    sparse_embeddings = list(
        sparse_model.embed(chunk_texts)
    )

    points = []

    for index, chunk in enumerate(chunks):

        sparse_embedding = sparse_embeddings[index]

        point = models.PointStruct(
            id=index,

            vector={
                DENSE_VECTOR_NAME: dense_embeddings[index].tolist(),

                SPARSE_VECTOR_NAME: models.SparseVector(
                    indices=list(sparse_embedding.indices),
                    values=list(sparse_embedding.values)
                )
            },

            payload={
                "content": chunk["content"],
                **chunk["metadata"]
            }
        )

        points.append(point)

    client.upsert(
        collection_name=collection_name,
        points=points,
        wait=True
    )

    print(f"Successfully inserted {len(points)} chunks.")
