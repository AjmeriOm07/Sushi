
from typing import Any

from mcp.server.mcpserver import MCPServer

from app.services.spree_client import SpreeClient, SpreeAPIError
from app.services.wishlist_client import WishlistClient, WishlistAPIError
from app.mcp.responses import compact_product_response

mcp = MCPServer(name="Sushi-Spree-Server", version="1.0.0")

# Public product operations
spree = SpreeClient()

# Customer wishlist operations
wishlist = WishlistClient()

@mcp.tool()
def list_products() -> dict[str, Any]:
    """List product names, descriptions, prices, and availability."""
    try:
        return compact_product_response(spree.list_products())
    except SpreeAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def get_product(product_id: str) -> dict[str, Any]:
    """Get one product's description, variants, price, and availability."""
    try:
        return compact_product_response(spree.get_product(product_id))
    except SpreeAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def get_active_cart(customer_token: str) -> dict[str, Any]:
    """Retrieve the authenticated customer's active cart and line items."""
    try:
        return spree.get_active_cart(customer_token)
    except SpreeAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def add_to_cart(
    cart_id: str,
    variant_id: str,
    customer_token: str,
    quantity: int = 1,
) -> dict[str, Any]:
    """Add a variant to the authenticated customer's cart."""
    try:
        return spree.add_to_cart(
            cart_id,
            variant_id,
            customer_token,
            quantity,
        )
    except SpreeAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def remove_from_cart(
    cart_id: str,
    line_item_id: str,
    customer_token: str,
) -> dict[str, Any]:
    """Remove a line item from the authenticated customer's cart."""
    try:
        return spree.remove_from_cart(
            cart_id,
            line_item_id,
            customer_token,
        )
    except SpreeAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def update_cart_quantity(
    cart_id: str,
    line_item_id: str,
    quantity: int,
    customer_token: str,
) -> dict[str, Any]:
    """Update a line item's quantity in the authenticated customer's cart."""
    try:
        return spree.update_cart_quantity(
            cart_id,
            line_item_id,
            quantity,
            customer_token,
        )
    except SpreeAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def list_wishlists(customer_token: str) -> dict[str, Any]:
    """List wishlist IDs and names when the target wishlist is unknown."""
    try:
        return wishlist.list_wishlists(customer_token)
    except WishlistAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def get_wishlist(
    wishlist_id: str,
    customer_token: str,
) -> dict[str, Any]:
    """Get wishlist items and product names; use before removing an item."""
    try:
        return wishlist.get_wishlist(wishlist_id, customer_token)
    except WishlistAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def find_wishlist_item(
    product_name: str,
    customer_token: str,
) -> dict[str, Any]:
    """Find wishlist items matching a product name without changing the wishlist."""
    try:
        return wishlist.find_wishlist_items(product_name, customer_token)
    except WishlistAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def create_wishlist(
    name: str,
    customer_token: str,
) -> dict[str, Any]:
    """Create a wishlist only when the customer asks for a new one."""
    try:
        return wishlist.create_wishlist(name, customer_token)
    except WishlistAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def add_wishlist_item(
    wishlist_id: str,
    variant_id: str,
    customer_token: str,
    quantity: int = 1,
) -> dict[str, Any]:
    """Add a variant to an existing wishlist.

    Use product tools to find variant IDs and list_wishlists for wishlist IDs.
    """
    try:
        return wishlist.add_item(
            wishlist_id,
            variant_id,
            customer_token,
            quantity,
        )
    except WishlistAPIError as exc:
        return {"error": str(exc)}

@mcp.tool()
def remove_wishlist_item(
    product_name: str,
    customer_token: str,
    wishlist_id: str | None = None,
    item_id: str | None = None,
    wishlist_name: str = "Wishlist",
) -> dict[str, Any]:
    """Remove a named product from its wishlist after customer confirmation.

    Pass the product name; the application resolves wishlist and item IDs.
    """
    if not wishlist_id or not item_id:
        return {"error": "The wishlist item could not be identified."}

    try:
        result = wishlist.remove_item(
            wishlist_id,
            item_id,
            customer_token,
        )
        return {
            **result,
            "message": f"Removed {product_name} from {wishlist_name}.",
        }
    except WishlistAPIError as exc:
        return {"error": str(exc)}

if __name__ == "__main__":
    try:
        mcp.run(transport="stdio")
    finally:
        spree.close()
        wishlist.close()