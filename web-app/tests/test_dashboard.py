"""Tests for grocery dashboard routes."""

import sys
from pathlib import Path
import io
from unittest.mock import patch
import pytest
from bson import ObjectId

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# pylint: disable=wrong-import-position
from app import app as flask_app


@pytest.fixture
def app():
    """Give pytest-flask our app."""
    return flask_app


def test_dashboard_loads():
    """Verify that the dashboard loads successfully."""
    client = flask_app.test_client()
    response = client.get("/dashboard")

    assert response.status_code == 200
    assert b"Grocery Price Finder" in response.data


def test_home_redirects_to_dashboard():
    """Verify that the homepage redirects correctly."""
    client = flask_app.test_client()
    response = client.get("/")

    assert response.status_code == 302
    assert response.location.endswith("/dashboard")


def test_dashboard_has_required_sections():
    """Verify that the dashboard displays its main sections."""
    client = flask_app.test_client()
    response = client.get("/dashboard")

    assert b"Product Details" in response.data
    assert b"Price Comparisons" in response.data
    assert b"Recent Scans" in response.data


def test_dashboard_shows_recent_scan(client):
    """Show a recently scanned product."""
    with patch("dashboard.connect_database") as fake:
        collection = fake.return_value["scans"]
        collection.find.return_value.sort.return_value.limit.return_value = [
            {"status": "completed", "product": {"name": "Milk"}, "barcode": "123"}
        ]

        response = client.get("/dashboard")

        fake.return_value.client.close.assert_called_once()

    assert response.status_code == 200
    assert b"Milk" in response.data


def test_upload_photo(client):
    """Save a photo as a pending scan."""
    scan_id = ObjectId()

    with patch("dashboard.connect_database") as fake:
        collection = fake.return_value["scans"]
        collection.insert_one.return_value.inserted_id = scan_id

        response = client.post(
            "/scan",
            data={"barcode_image": (io.BytesIO(b"photo bytes"), "barcode.png")},
        )

        collection.insert_one.assert_called_once_with(
            {"barcode_image": b"photo bytes", "status": "pending"}
        )
        fake.return_value.client.close.assert_called_once()

    assert response.status_code == 202
    assert response.json["scan_id"] == str(scan_id)


def test_upload_without_photo(client):
    """Ask for a photo if none was uploaded."""
    response = client.post("/scan")

    assert response.status_code == 400
    assert response.json["error"] == "Please select an image."


def test_pending_scan(client):
    """Tell the browser when a scan is still processing."""
    scan_id = ObjectId()

    with patch("dashboard.connect_database") as fake:
        fake.return_value["scans"].find_one.return_value = {"status": "pending"}
        response = client.get(f"/api/scans/{scan_id}")

        fake.return_value.client.close.assert_called_once()

    assert response.status_code == 200
    assert response.json == {"status": "pending"}


def test_completed_scan(client):
    """Return the product and prices after scanning."""
    scan_id = ObjectId()

    with patch("dashboard.connect_database") as fake:
        fake.return_value["scans"].find_one.return_value = {
            "status": "completed",
            "barcode": "123",
            "product": {"name": "Milk"},
            "offers": [{"store": "Shop", "price": 3.50, "link": "https://example.com"}],
        }

        response = client.get(f"/api/scans/{scan_id}")

    assert response.status_code == 200
    assert response.json["product"]["name"] == "Milk"
    assert response.json["offers"][0]["price"] == 3.50


def test_failed_scan(client):
    """Return the error when a barcode cannot be read."""
    scan_id = ObjectId()

    with patch("dashboard.connect_database") as fake:
        fake.return_value["scans"].find_one.return_value = {
            "status": "failed",
            "error": "No barcode was found.",
        }

        response = client.get(f"/api/scans/{scan_id}")

    assert response.status_code == 200
    assert response.json["error"] == "No barcode was found."


def test_invalid_scan_id(client):
    """Reject a scan ID that is not valid."""
    response = client.get("/api/scans/not-an-id")

    assert response.status_code == 400


def test_scan_not_found(client):
    """Return 404 when a scan does not exist."""
    scan_id = ObjectId()

    with patch("dashboard.connect_database") as fake:
        fake.return_value["scans"].find_one.return_value = None
        response = client.get(f"/api/scans/{scan_id}")

    assert response.status_code == 404


def test_dashboard_shows_pending_scan(client):
    """Display pending scans in the recent scans section."""
    with patch("dashboard.connect_database") as fake:
        fake.return_value[
            "scans"
        ].find.return_value.sort.return_value.limit.return_value = [
            {"status": "pending"}
        ]

        response = client.get("/dashboard")

    assert response.status_code == 200
    assert b"Scan pending" in response.data


def test_dashboard_shows_failed_scan(client):
    """Display failed scans and their error messages."""
    with patch("dashboard.connect_database") as fake:
        fake.return_value[
            "scans"
        ].find.return_value.sort.return_value.limit.return_value = [
            {"status": "failed", "error": "Barcode not found"}
        ]

        response = client.get("/dashboard")

    assert response.status_code == 200
    assert b"Scan failed" in response.data
    assert b"Barcode not found" in response.data


def test_dashboard_shows_empty_recent_scans(client):
    """Display an empty-state message when no scans exist."""
    with patch("dashboard.connect_database") as fake:
        fake.return_value[
            "scans"
        ].find.return_value.sort.return_value.limit.return_value = []

        response = client.get("/dashboard")

    assert response.status_code == 200
    assert b"Your recently scanned products will appear here." in response.data
