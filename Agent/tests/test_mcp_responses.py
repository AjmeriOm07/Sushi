import unittest

from app.mcp.responses import compact_product_response


class ProductResponseTests(unittest.TestCase):

    def test_compacts_product_fields_and_preserves_catalog_facts(self):
        response = {
            "data": [{
                "id": "prod_123",
                "name": "Cordless Trimmer",
                "slug": "cordless-trimmer",
                "description": "Cordless, waterproof trimmer.",
                "description_html": "<p>Hidden HTML representation</p>",
                "meta_title": "Internal search title",
                "available": True,
                "purchasable": True,
                "in_stock": False,
                "price": {
                    "id": "price_123",
                    "currency": "USD",
                    "amount": "29.99",
                    "display_amount": "$29.99",
                    "amount_in_cents": 2999,
                    "price_list_id": "internal-price-list",
                },
                "variants": [{
                    "id": "variant_123",
                    "product_id": "prod_123",
                    "options_text": "Black",
                    "purchasable": True,
                    "in_stock": False,
                    "track_inventory": True,
                    "cost_price": "10.00",
                    "price": {
                        "currency": "USD",
                        "amount": "29.99",
                        "display_amount": "$29.99",
                        "amount_in_cents": 2999,
                    },
                }],
            }],
            "meta": {
                "page": 1,
                "limit": 25,
                "count": 70,
                "pages": 3,
                "next": 2,
                "internal_query": "ignored",
            },
        }

        result = compact_product_response(response)

        product = result["data"][0]
        self.assertEqual(product["id"], "prod_123")
        self.assertEqual(product["name"], "Cordless Trimmer")
        self.assertEqual(product["description"], "Cordless, waterproof trimmer.")
        self.assertTrue(product["available"])
        self.assertFalse(product["in_stock"])
        self.assertEqual(
            product["price"],
            {
                "currency": "USD",
                "amount": "29.99",
                "display_amount": "$29.99",
            },
        )
        self.assertEqual(
            product["variants"][0],
            {
                "id": "variant_123",
                "product_id": "prod_123",
                "options_text": "Black",
                "purchasable": True,
                "in_stock": False,
                "price": {
                    "currency": "USD",
                    "amount": "29.99",
                    "display_amount": "$29.99",
                },
            },
        )
        self.assertNotIn("description_html", product)
        self.assertNotIn("meta_title", product)
        self.assertNotIn("cost_price", product["variants"][0])
        self.assertEqual(
            result["meta"],
            {"page": 1, "limit": 25, "count": 70, "pages": 3, "next": 2},
        )

    def test_truncates_long_descriptions_and_keeps_other_response_shapes(self):
        long_description = "x" * 700
        compacted = compact_product_response({
            "data": {
                "id": "prod_456",
                "name": "Product",
                "description": long_description,
            },
        })

        self.assertEqual(
            compacted["data"]["description"],
            "x" * 240 + "... [truncated]",
        )
        self.assertEqual(
            compact_product_response({"error": "unavailable"}),
            {"error": "unavailable"},
        )


if __name__ == "__main__":
    unittest.main()
