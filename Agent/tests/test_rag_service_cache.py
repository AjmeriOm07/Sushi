import unittest
from collections import OrderedDict
from unittest.mock import patch

from app.rag.service import RAGService


class RAGServiceCacheTests(unittest.TestCase):

    def create_service(self):
        service = RAGService.__new__(RAGService)
        service.embedding_model = object()
        service.sparse_model = object()
        service.client = object()
        service.top_k = 5
        service.candidate_k = 20
        service._retrieval_cache = OrderedDict()
        return service

    def test_repeated_query_reuses_formatted_context(self):
        service = self.create_service()
        results = [{
            "document": "catalog",
            "section": "trimmers",
            "status": "published",
            "content": "Beard trimmer details",
        }]

        with patch(
            "app.rag.service.hybrid_search",
            return_value=results,
        ) as search:
            first = service.retrieve_context("beard trimmer")
            second = service.retrieve_context("beard trimmer")

        self.assertEqual(second, first)
        self.assertIn("Beard trimmer details", first)
        search.assert_called_once()

    def test_expired_result_is_retrieved_again(self):
        service = self.create_service()
        results = [
            [{
                "document": "catalog",
                "section": "first",
                "status": "published",
                "content": "First result",
            }],
            [{
                "document": "catalog",
                "section": "second",
                "status": "published",
                "content": "Updated result",
            }],
        ]

        with patch(
            "app.rag.service.time.monotonic",
            side_effect=[100.0, 399.0, 400.0],
        ):
            with patch(
                "app.rag.service.hybrid_search",
                side_effect=results,
            ) as search:
                first = service.retrieve_context("same query")
                cached = service.retrieve_context("same query")
                refreshed = service.retrieve_context("same query")

        self.assertEqual(cached, first)
        self.assertIn("Updated result", refreshed)
        self.assertEqual(search.call_count, 2)

    def test_cache_size_is_bounded(self):
        service = self.create_service()

        with patch("app.rag.service.hybrid_search", return_value=[]):
            for index in range(RAGService.CACHE_MAX_ENTRIES + 1):
                service.retrieve_context(f"query {index}")

        self.assertEqual(
            len(service._retrieval_cache),
            RAGService.CACHE_MAX_ENTRIES,
        )


if __name__ == "__main__":
    unittest.main()
