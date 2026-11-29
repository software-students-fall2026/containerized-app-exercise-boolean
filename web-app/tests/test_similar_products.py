"""Tests for similar grocery product recommendations."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# pylint: disable=wrong-import-position
from similar_products import find_similar_products


def test_finds_products_in_same_category():
    """Recommend products from the same category."""
    product = {"barcode": "111", "category": "Dairy"}

    products = [
        {"barcode": "222", "category": "Dairy", "name": "Milk B"},
        {"barcode": "333", "category": "Snacks", "name": "Chips"},
    ]

    result = find_similar_products(product, products)

    assert len(result) == 1
    assert result[0]["name"] == "Milk B"


def test_excludes_scanned_product():
    """Do not recommend the original product."""
    product = {"barcode": "111", "category": "Dairy"}

    products = [
        {"barcode": "111", "category": "Dairy"},
        {"barcode": "222", "category": "Dairy"},
    ]

    result = find_similar_products(product, products)

    assert len(result) == 1
    assert result[0]["barcode"] == "222"


def test_missing_category():
    """Return no recommendations without a category."""
    product = {"barcode": "111"}

    assert not find_similar_products(product, [])


def test_no_matching_products():
    """Return an empty list when no products match."""
    product = {"barcode": "111", "category": "Dairy"}

    products = [{"barcode": "222", "category": "Snacks"}]

    assert not find_similar_products(product, products)


def test_recommendation_limit():
    """Respect the maximum number of recommendations."""
    product = {"barcode": "111", "category": "Dairy"}

    products = [{"barcode": str(number), "category": "Dairy"} for number in range(10)]

    result = find_similar_products(product, products, limit=3)

    assert len(result) == 3
