import unittest
from unittest.mock import Mock

import requests

from app.services.wishlist_client import WishlistAPIError, WishlistClient


class WishlistClientErrorTests(unittest.TestCase):

    def make_client(self, status_code):
        client = WishlistClient.__new__(WishlistClient)
        client.endpoint = "http://storefront/api/sushi/wishlist"
        client.session = Mock()

        response = Mock()
        response.status_code = status_code
        response.json.return_value = {
            "error": {
                "message": "A detailed backend error that must not reach Groq."
            }
        }
        client.session.request.side_effect = requests.exceptions.HTTPError(
            response=response,
        )
        return client

    def test_authentication_error_gives_sign_in_guidance_without_raw_details(self):
        client = self.make_client(401)

        with self.assertRaises(WishlistAPIError) as raised:
            client.list_wishlists("expired-token")

        self.assertEqual(raised.exception.status_code, 401)
        self.assertIn("authentication failed", str(raised.exception))
        self.assertNotIn("detailed backend error", str(raised.exception))

    def test_api_error_is_not_misreported_as_a_missing_wishlist_id(self):
        client = self.make_client(500)

        with self.assertRaises(WishlistAPIError) as raised:
            client.list_wishlists("customer-token")

        self.assertEqual(raised.exception.status_code, 500)
        self.assertIn("wishlist data could not be verified", str(raised.exception))
        self.assertNotIn("detailed backend error", str(raised.exception))

    def test_wishlist_reads_keep_action_fields_and_drop_unneeded_payload(self):
        client = WishlistClient.__new__(WishlistClient)
        client.endpoint = "http://storefront/api/sushi/wishlist"
        client.session = Mock()
        response = Mock()
        response.status_code = 200
        wishlist_response = {
            "id": "wish_1",
            "name": "My Wishlist",
            "token": "private-token",
            "items": [{
                "id": "item_1",
                "variant_id": "variant_1",
                "product_id": "product_1",
                "quantity": 1,
                "internal_data": "unneeded",
                "product": {
                    "id": "product_1",
                    "name": "Espresso Machine",
                    "slug": "espresso-machine",
                    "description": "Long product description",
                },
            }],
            "internal_data": "unneeded",
        }
        list_response = {
            "data": [{
                "id": "wish_1",
                "name": "My Wishlist",
                "token": "private-token",
                "internal_data": "unneeded",
            }],
            "meta": {"count": 1, "internal_data": "unneeded"},
        }
        get_response = Mock()
        get_response.status_code = 200
        get_response.json.return_value = wishlist_response
        list_response_mock = Mock()
        list_response_mock.status_code = 200
        list_response_mock.json.return_value = list_response
        client.session.request.side_effect = [
            get_response,
            list_response_mock,
        ]

        result = client.get_wishlist("wish_1", "customer-token")

        self.assertEqual(result["id"], "wish_1")
        self.assertEqual(result["items"][0]["id"], "item_1")
        self.assertEqual(
            result["items"][0]["product"],
            {
                "id": "product_1",
                "name": "Espresso Machine",
                "slug": "espresso-machine",
            },
        )
        self.assertNotIn("token", result)
        self.assertNotIn("internal_data", result)
        self.assertNotIn(
            "internal_data",
            result["items"][0]["product"],
        )

        list_result = client.list_wishlists("customer-token")
        self.assertEqual(
            list_result,
            {
                "data": [{
                    "id": "wish_1",
                    "name": "My Wishlist",
                }],
                "meta": {"count": 1},
            },
        )

    def test_find_wishlist_items_matches_product_name_across_customer_lists(self):
        client = WishlistClient.__new__(WishlistClient)
        client.list_wishlists = Mock(return_value={
            "data": [
                {"id": "wish_1", "name": "My Wishlist"},
                {"id": "wish_2", "name": "Gift Ideas"},
            ],
        })
        client.get_wishlist = Mock(side_effect=[
            {
                "items": [{
                    "id": "item_1",
                    "product": {"name": "Cordless Beard Trimmer"},
                }],
            },
            {"items": []},
        ])

        result = client.find_wishlist_items(
            "beard trimmer",
            "customer-token",
        )

        self.assertEqual(result["matches"], [{
            "wishlist_id": "wish_1",
            "wishlist_name": "My Wishlist",
            "item_id": "item_1",
            "product_name": "Cordless Beard Trimmer",
        }])
        client.get_wishlist.assert_any_call("wish_1", "customer-token")
        client.get_wishlist.assert_any_call("wish_2", "customer-token")
