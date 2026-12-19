import unittest

from app.rag.embeddings import generate_embedding, generate_embeddings


class FakeEmbeddingModel:

    def __init__(self):
        self.query = None
        self.passages = None
        self.batch_size = None

    def query_embed(self, query):
        self.query = query
        return iter(["query-vector"])

    def passage_embed(self, texts, batch_size):
        self.passages = texts
        self.batch_size = batch_size
        return iter(["passage-vector"])


class EmbeddingTests(unittest.TestCase):

    def test_query_embedding_uses_retrieval_instruction(self):
        model = FakeEmbeddingModel()

        vector = generate_embedding("find a product", model)

        self.assertEqual(vector, "query-vector")
        self.assertEqual(
            model.query,
            "Represent this sentence for searching relevant passages: "
            "find a product",
        )

    def test_document_embeddings_use_passage_model(self):
        model = FakeEmbeddingModel()

        vectors = generate_embeddings(["product details"], model, batch_size=8)

        self.assertEqual(vectors, ["passage-vector"])
        self.assertEqual(model.passages, ["product details"])
        self.assertEqual(model.batch_size, 8)


if __name__ == "__main__":
    unittest.main()
