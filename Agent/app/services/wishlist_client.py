
import os
import requests

from dotenv import load_dotenv

load_dotenv()


class WishlistAPIError(Exception):
    def __init__(self, message, status_code=None):
        self.status_code = status_code
        super().__init__(message)


class WishlistClient:

    @staticmethod
    def _compact_record(record, fields):
        if not isinstance(record, dict):
            return record

        return {
            field: record[field]
            for field in fields
            if field in record
        }

    @classmethod
    def _compact_wishlist(cls, wishlist, include_items=False):
        fields = ("id", "name", "is_default")
        compacted = cls._compact_record(wishlist, fields)

        if not isinstance(wishlist, dict) or not include_items:
            return compacted

        items = wishlist.get("items")
        if not isinstance(items, list):
            return compacted

        compacted["items"] = []
        for item in items:
            compact_item = cls._compact_record(
                item,
                ("id", "variant_id", "product_id", "quantity"),
            )
            if isinstance(item, dict) and isinstance(item.get("product"), dict):
                compact_item["product"] = cls._compact_record(
                    item["product"],
                    ("id", "name", "slug"),
                )
            compacted["items"].append(compact_item)

        return compacted

    @classmethod
    def _compact_wishlist_response(cls, response, include_items=False):
        if not isinstance(response, dict) or "error" in response:
            return response

        if "data" not in response:
            return cls._compact_wishlist(
                response,
                include_items=include_items,
            )

        data = response["data"]
        if isinstance(data, list):
            compacted_data = [
                cls._compact_wishlist(item, include_items=include_items)
                for item in data
            ]
        else:
            compacted_data = cls._compact_wishlist(
                data,
                include_items=include_items,
            )

        result = {"data": compacted_data}
        meta = response.get("meta")
        if isinstance(meta, dict):
            result["meta"] = cls._compact_record(
                meta,
                ("page", "count", "next"),
            )
        return result

    def __init__(self):
        self.base_url = os.getenv("STOREFRONT_API_URL")
        self.internal_secret = os.getenv("SUSHI_INTERNAL_API_SECRET")

        if not self.base_url:
            raise ValueError("STOREFRONT_API_URL is missing.")

        if not self.internal_secret:
            raise ValueError("SUSHI_INTERNAL_API_SECRET is missing.")

        self.base_url = self.base_url.rstrip("/")
        self.endpoint = f"{self.base_url}/api/sushi/wishlist"

        self.session = requests.Session()

        self.session.headers.update({
            "x-sushi-internal-secret": self.internal_secret,
            "Accept": "application/json",
            "Content-Type": "application/json",
        })

    def _request(self, method, customer_token=None, **kwargs):

        headers = {}

        if customer_token:
            headers["Authorization"] = f"Bearer {customer_token}"

        try:
            response = self.session.request(
                method=method,
                url=self.endpoint,
                headers=headers,
                timeout=20,
                **kwargs
            )

            if response.status_code == 204:
                return {"success": True}

            response.raise_for_status()

            return response.json()

        except requests.exceptions.HTTPError as exc:
            status_code = exc.response.status_code
            if status_code == 401:
                message = (
                    "Customer authentication failed for the wishlist request "
                    "(HTTP 401)."
                )
            else:
                message = (
                    f"Wishlist API request failed (HTTP {status_code}); "
                    "wishlist data could not be verified."
                )
            raise WishlistAPIError(
                message,
                status_code=status_code,
            ) from exc

        except requests.exceptions.RequestException as exc:

            raise WishlistAPIError(
                "Wishlist service could not be reached; wishlist data could "
                "not be verified."
            ) from exc

    def list_wishlists(self, customer_token):
        return self._compact_wishlist_response(
            self._request(
                "GET",
                customer_token=customer_token,
            )
        )

    def get_wishlist(self, wishlist_id, customer_token):
        return self._compact_wishlist_response(
            self._request(
                "GET",
                customer_token=customer_token,
                params={"id": wishlist_id},
            ),
            include_items=True,
        )

    def find_wishlist_items(self, product_name, customer_token):
        query = " ".join(product_name.casefold().split())
        if not query:
            return {"matches": []}

        response = self.list_wishlists(customer_token)
        wishlists = response.get("data")
        if not isinstance(wishlists, list):
            raise WishlistAPIError("Wishlist list response was invalid.")

        matches = []
        for wishlist in wishlists:
            if not isinstance(wishlist, dict):
                continue

            wishlist_id = wishlist.get("id")
            if not isinstance(wishlist_id, str) or not wishlist_id:
                continue

            details = self.get_wishlist(wishlist_id, customer_token)
            items = details.get("items")
            if not isinstance(items, list):
                continue

            for item in items:
                if not isinstance(item, dict):
                    continue
                product = item.get("product")
                if not isinstance(product, dict):
                    continue

                name = product.get("name")
                if not isinstance(name, str):
                    continue

                normalized_name = " ".join(name.casefold().split())
                if query not in normalized_name:
                    continue

                matches.append({
                    "wishlist_id": wishlist_id,
                    "wishlist_name": (
                        wishlist.get("name")
                        if isinstance(wishlist.get("name"), str)
                        else "Wishlist"
                    ),
                    "item_id": item.get("id"),
                    "product_name": name,
                })

        return {"matches": matches}

    def create_wishlist(self, name, customer_token):
        return self._request(
            "POST",
            customer_token=customer_token,
            json={
                "action": "create",
                "name": name,
                "is_private": True,
                "is_default": True
            }
        )

    def add_item(
        self,
        wishlist_id,
        variant_id,
        customer_token,
        quantity=1
    ):
        return self._request(
            "POST",
            customer_token=customer_token,
            json={
                "action": "add_item",
                "wishlist_id": wishlist_id,
                "variant_id": variant_id,
                "quantity": quantity
            }
        )

    def remove_item(self, wishlist_id, item_id, customer_token):
        return self._request(
            "DELETE",
            customer_token=customer_token,
            params={
                "wishlist_id": wishlist_id,
                "item_id": item_id
            }
        )

    def close(self):
        self.session.close()
