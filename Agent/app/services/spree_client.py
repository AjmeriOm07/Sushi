
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(ENV_PATH)

class SpreeAPIError(Exception):
    def __init__(self, message, status_code=None):
        self.status_code = status_code
        super().__init__(message)

class SpreeClient:

    def __init__(self, customer_token=None):

        self.base_url = os.getenv("SPREE_API_URL")
        self.publishable_key = os.getenv("SPREE_PUBLISHABLE_KEY")

        if not self.base_url:
            raise ValueError("SPREE_API_URL is missing from Agent/.env")

        if not self.publishable_key:
            raise ValueError("SPREE_PUBLISHABLE_KEY is missing from Agent/.env")

        self.base_url = self.base_url.rstrip("/")

        # Every client instance owns its own HTTP session.
        self.session = requests.Session()

        self.session.headers.update({
            "Accept": "application/json",
            "X-Spree-Api-Key": self.publishable_key
        })

        # Customer-specific authentication.
        if customer_token:
            self.session.headers.update({
                "Authorization": f"Bearer {customer_token}"
            })

    @property
    def is_authenticated(self):
        return "Authorization" in self.session.headers

    def _request(
        self,
        method,
        endpoint,
        params=None,
        json=None,
        customer_token=None,
    ):

        url = f"{self.base_url}/api/v3/store/{endpoint.lstrip('/')}"
        headers = {}

        if customer_token:
            headers["Authorization"] = f"Bearer {customer_token}"

        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                json=json,
                headers=headers,
                timeout=15
            )

            response.raise_for_status()

            if not response.content:
                return {}

            return response.json()

        except requests.exceptions.HTTPError as exc:
            status = exc.response.status_code

            try:
                error_details = exc.response.json()
            except ValueError:
                error_details = exc.response.text

            raise SpreeAPIError(
                f"Spree API returned HTTP {status}: {error_details}",
                status_code=status
            ) from exc

        except requests.exceptions.RequestException as exc:
            raise SpreeAPIError(
                f"Could not connect to Spree: {exc}"
            ) from exc

        except ValueError as exc:
            raise SpreeAPIError(
                "Spree returned an invalid JSON response."
            ) from exc

    # Product operations

    def list_products(self):
        return self._request("GET", "products")

    def get_product(self, product_id):
        return self._request("GET", f"products/{product_id}")

    def login_customer(self, email, password):
        return self._request(
            "POST",
            "auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

    # Cart operations

    def get_active_cart(self, customer_token):
        self._require_customer_token(customer_token)
        response = self._request(
            "GET",
            "carts",
            params={"expand": "items"},
            customer_token=customer_token,
        )
        carts = response.get("data", [])

        if not carts:
            return {
                "cart_id": None,
                "line_items": [],
            }

        cart = carts[0]
        return {
            "cart_id": cart.get("id"),
            "line_items": cart.get("items", []),
        }

    def add_to_cart(
        self,
        cart_id,
        variant_id,
        customer_token,
        quantity=1,
    ):
        self._require_customer_token(customer_token)
        return self._request(
            "POST",
            f"carts/{cart_id}/items",
            json={
                "variant_id": variant_id,
                "quantity": quantity,
            },
            customer_token=customer_token,
        )

    def remove_from_cart(
        self,
        cart_id,
        line_item_id,
        customer_token,
    ):
        self._require_customer_token(customer_token)
        return self._request(
            "DELETE",
            f"carts/{cart_id}/items/{line_item_id}",
            customer_token=customer_token,
        )

    def update_cart_quantity(
        self,
        cart_id,
        line_item_id,
        quantity,
        customer_token,
    ):
        self._require_customer_token(customer_token)
        return self._request(
            "PATCH",
            f"carts/{cart_id}/items/{line_item_id}",
            json={"quantity": quantity},
            customer_token=customer_token,
        )

    # Wishlist operations

    def list_wishlists(self):
        self._require_authentication()
        return self._request("GET", "wishlists")

    def get_wishlist(self, wishlist_id):
        self._require_authentication()
        return self._request(
            "GET",
            f"wishlists/{wishlist_id}",
            params={"expand": "items.product"}
        )

    def create_wishlist(self, name="My Wishlist"):
        self._require_authentication()
        return self._request(
            "POST",
            "wishlists",
            json={
                "name": name,
                "is_private": True,
                "is_default": True
            }
        )

    def add_wishlist_item(self, wishlist_id, variant_id, quantity=1):
        self._require_authentication()
        return self._request(
            "POST",
            f"wishlists/{wishlist_id}/items",
            json={
                "variant_id": variant_id,
                "quantity": quantity
            }
        )

    def remove_wishlist_item(self, wishlist_id, item_id):
        self._require_authentication()
        return self._request(
            "DELETE",
            f"wishlists/{wishlist_id}/items/{item_id}"
        )

    def _require_authentication(self):
        if not self.is_authenticated:
            raise PermissionError(
                "Customer login is required for this operation."
            )

    def _require_customer_token(self, customer_token):
        if not customer_token:
            raise PermissionError(
                "Customer login is required for this operation."
            )

    def close(self):
        self.session.close()