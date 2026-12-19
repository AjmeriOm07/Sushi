PRODUCT_FIELDS = (
    "id",
    "name",
    "slug",
    "description",
    "variant_count",
    "default_variant_id",
    "buy_box_variant_id",
    "available",
    "purchasable",
    "in_stock",
    "backorderable",
    "preorder",
    "price",
    "original_price",
    "variants",
    "default_variant",
)

PRICE_FIELDS = (
    "currency",
    "amount",
    "display_amount",
    "compare_at_amount",
    "display_compare_at_amount",
)

VARIANT_FIELDS = (
    "id",
    "product_id",
    "options_text",
    "purchasable",
    "in_stock",
    "backorderable",
    "preorder",
    "price",
)

PRODUCT_DESCRIPTION_LIMIT = 240


def _pick_fields(value, fields):
    if not isinstance(value, dict):
        return value

    return {
        field: value[field]
        for field in fields
        if field in value
    }


def _compact_price(price):
    return _pick_fields(price, PRICE_FIELDS)


def _compact_variant(variant):
    if not isinstance(variant, dict):
        return variant

    result = _pick_fields(variant, VARIANT_FIELDS)
    if "price" in result:
        result["price"] = _compact_price(result["price"])
    return result


def _compact_product(product):
    if not isinstance(product, dict):
        return product

    result = _pick_fields(product, PRODUCT_FIELDS)
    description = result.get("description")
    if (
        isinstance(description, str)
        and len(description) > PRODUCT_DESCRIPTION_LIMIT
    ):
        result["description"] = (
            description[:PRODUCT_DESCRIPTION_LIMIT] + "... [truncated]"
        )

    for field in ("price", "original_price"):
        if field in result:
            result[field] = _compact_price(result[field])

    if isinstance(result.get("variants"), list):
        result["variants"] = [
            _compact_variant(variant)
            for variant in result["variants"]
        ]

    if "default_variant" in result:
        result["default_variant"] = _compact_variant(
            result["default_variant"]
        )

    return result


def compact_product_response(response):
    """Keep factual product details while removing unrelated API fields."""

    if not isinstance(response, dict) or "data" not in response:
        return response

    data = response["data"]
    if isinstance(data, list):
        compacted_data = [_compact_product(product) for product in data]
    else:
        compacted_data = _compact_product(data)

    compacted_response = {"data": compacted_data}
    meta = response.get("meta")
    if isinstance(meta, dict):
        compacted_response["meta"] = _pick_fields(
            meta,
            ("page", "limit", "count", "pages", "next"),
        )

    return compacted_response
