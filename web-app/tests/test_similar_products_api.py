"""Tests for the similar products API."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

from bson import ObjectId
from flask import Flask

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# pylint: disable=wrong-import-position
from similar_products_api import similar_products_bp


def make_client():
    """Create a Flask test client."""
    app = Flask(__name__)
    app.register_blueprint(similar_products_bp)
    return app.test_client()


def test_invalid_scan_id():
    """Reject an invalid MongoDB scan ID."""
    response = make_client().get("/api/scans/not-valid/similar-products")
    assert response.status_code == 400


def test_scan_not_found():
    """Return 404 for a missing scan."""
    scan_id = ObjectId()

    with patch("similar_products_api.connect_database") as connect:
        database = MagicMock()
        connect.return_value = database
        database.__getitem__.return_value.find_one.return_value = None

        response = make_client().get(f"/api/scans/{scan_id}/similar-products")

    assert response.status_code == 404


def test_incomplete_scan():
    """Reject a scan that has not finished processing."""
    scan_id = ObjectId()

    with patch("similar_products_api.connect_database") as connect:
        database = MagicMock()
        connect.return_value = database
        database["scans"].find_one.return_value = {"status": "pending"}

        response = make_client().get(f"/api/scans/{scan_id}/similar-products")

    assert response.status_code == 409


def test_returns_similar_products():
    """Return matching products, excluding the scanned item."""
    scan_id = ObjectId()

    with patch("similar_products_api.connect_database") as connect:
        database = MagicMock()
        connect.return_value = database

        database["scans"].find_one.return_value = {
            "status": "completed",
            "product": {"barcode": "111", "category": "Dairy"},
        }

        database["products"].find.return_value = [
            {"barcode": "111", "category": "Dairy", "name": "Original"},
            {"barcode": "222", "category": "Dairy", "name": "Other Milk"},
        ]

        response = make_client().get(f"/api/scans/{scan_id}/similar-products")

    assert response.status_code == 200
    assert len(response.json["recommendations"]) == 1
    assert response.json["recommendations"][0]["name"] == "Other Milk"


def test_missing_product_category():
    """Return no recommendations when category is unavailable."""
    scan_id = ObjectId()

    with patch("similar_products_api.connect_database") as connect:
        database = MagicMock()
        connect.return_value = database
        database["scans"].find_one.return_value = {
            "status": "completed",
            "product": {"barcode": "111"},
        }

        response = make_client().get(f"/api/scans/{scan_id}/similar-products")

    assert response.status_code == 200
    assert response.json == {"recommendations": []}
