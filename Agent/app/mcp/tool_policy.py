
# Tools that can execute immediately.
IMMEDIATE_TOOLS = {
    "list_products",
    "get_product",
    "get_active_cart",
    "list_wishlists",
    "get_wishlist",
    "find_wishlist_item",
}

# Reversible actions requiring explicit customer approval.
APPROVAL_REQUIRED_TOOLS = {
    "create_wishlist",
    "add_wishlist_item",
    "remove_wishlist_item",
    "add_to_cart",
    "remove_from_cart",
    "update_cart_quantity",
}

# Sensitive actions that Sushi must never execute.
FORBIDDEN_TOOLS = {
    "select_payment_method",
    "make_payment",
    "submit_return_request",
    "submit_replacement_request",
}

ALL_ALLOWED_TOOLS = IMMEDIATE_TOOLS | APPROVAL_REQUIRED_TOOLS

# Tools that require an authenticated customer.
AUTHENTICATED_TOOLS = (
    IMMEDIATE_TOOLS - {"list_products", "get_product"}
) | APPROVAL_REQUIRED_TOOLS