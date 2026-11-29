"""Utilities for recommending similar grocery products."""


def find_similar_products(product, products, limit=5):
    """Return other products in the same category."""
    if not isinstance(product, dict):
        return []

    category = product.get("category")
    barcode = product.get("barcode")

    if not isinstance(category, str) or not category.strip():
        return []

    if not isinstance(products, list):
        return []

    matches = []

    for candidate in products:
        if not isinstance(candidate, dict):
            continue

        if candidate.get("category", "").strip().lower() != category.strip().lower():
            continue

        if candidate.get("barcode") == barcode:
            continue

        matches.append(candidate)

    return matches[: max(0, limit)]
