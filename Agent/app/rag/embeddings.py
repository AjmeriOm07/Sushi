
from fastembed import TextEmbedding


MODEL_NAME = "BAAI/bge-small-en-v1.5"


def load_embedding_model():
    """
    Load the embedding model.
    Call this once and reuse the loaded model.
    """

    model = TextEmbedding(model_name=MODEL_NAME)

    return model


def generate_embedding(text, model):
    """
    Generate an embedding for a single customer query.

    BGE recommends an instruction prefix for retrieval queries.
    """

    query = (
        "Represent this sentence for searching relevant passages: "
        + text
    )

    return next(model.query_embed(query))


def generate_embeddings(texts, model, batch_size=32):
    """
    Generate embeddings for multiple document chunks.
    """

    return list(model.passage_embed(texts, batch_size=batch_size))
