"""Price validation, exact money calculations, and scan integration tests."""

import io
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from bson import ObjectId

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# pylint: disable=wrong-import-position
from app import app
from price_comparison import compare_prices, parse_price_cents


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, None),
        ("", None),
        ("  ", None),
        (" 6.99 ", 699),
        ("2", 200),
        ("0.01", 1),
        ("1.2", 120),
        ("9999999.99", 999999999),
    ],
)
def test_valid_prices(value, expected):
    """Optional prices are stored as exact integer cents."""
    assert parse_price_cents(value) == expected


@pytest.mark.parametrize(
    "value", ["0", "-1", "1.001", "NaN", "Infinity", "1e2", "abc", "10000000", "$2.00"]
)
def test_invalid_prices(value):
    """Reject nonpositive, malformed, nonfinite and excessive prices."""
    with pytest.raises(ValueError):
        parse_price_cents(value)


@pytest.mark.parametrize("entered,difference", [(699, 200), (499, 0), (399, -100)])
def test_comparison(entered, difference):
    """Compare the cheapest offer with higher, equal, and lower store prices."""
    assert compare_prices(entered, [{"price": 8.99}, {"price": 4.99}]) == {
        "lowest_price_cents": 499,
        "difference_cents": difference,
    }


def test_decimal_precision():
    """Avoid floating point rounding errors in subtraction."""
    assert compare_prices(30, [{"price": 0.10}])["difference_cents"] == 20


@pytest.mark.parametrize(
    "offers",
    [
        None,
        [],
        [
            None,
            {},
            {"price": "bad"},
            {"price": "NaN"},
            {"price": "Infinity"},
            {"price": -1},
            {"price": 0},
            {"price": 1.234},
            {"price": 10000000},
        ],
    ],
)
def test_no_valid_offers(offers):
    """Do not invent savings when offers are unavailable or invalid."""
    assert compare_prices(699, offers) is None


def test_no_entered_price():
    """Legacy scans and omitted prices do not produce a comparison."""
    assert compare_prices(None, [{"price": 4.99}]) is None


def test_upload_and_read_price():
    """Persist the entered price and compute savings from the saved scan."""
    client = app.test_client()
    scan_id = ObjectId()
    with patch("dashboard.connect_database") as fake:
        collection = fake.return_value["scans"]
        collection.insert_one.return_value.inserted_id = scan_id
        response = client.post(
            "/scan",
            data={
                "barcode_image": (io.BytesIO(b"photo"), "barcode.png"),
                "in_store_price": "6.99",
            },
        )
        assert response.status_code == 202
        saved = collection.insert_one.call_args.args[0]
        assert saved["in_store_price_cents"] == 699
        collection.find_one.return_value = {
            **saved,
            "status": "completed",
            "offers": [{"price": 4.99}],
        }
        result = client.get(f"/api/scans/{scan_id}").json
        assert result["in_store_price_cents"] == 699
        assert result["price_comparison"]["difference_cents"] == 200


def test_invalid_upload_price():
    """Invalid prices fail before opening a database connection."""
    with patch("dashboard.connect_database") as fake:
        response = app.test_client().post(
            "/scan",
            data={
                "barcode_image": (io.BytesIO(b"photo"), "barcode.png"),
                "in_store_price": "NaN",
            },
        )
        assert response.status_code == 400
        assert "error" in response.json
        fake.assert_not_called()


def test_blank_upload_price():
    """Leaving the optional browser field blank preserves the old scan format."""
    with patch("dashboard.connect_database") as fake:
        collection = fake.return_value["scans"]
        collection.insert_one.return_value.inserted_id = ObjectId()
        response = app.test_client().post(
            "/scan",
            data={
                "barcode_image": (io.BytesIO(b"photo"), "barcode.png"),
                "in_store_price": "",
            },
        )
        assert response.status_code == 202
        assert "in_store_price_cents" not in collection.insert_one.call_args.args[0]


def test_completed_legacy_scan():
    """Existing stored scans still load without a comparison."""
    with patch("dashboard.connect_database") as fake:
        fake.return_value["scans"].find_one.return_value = {
            "status": "completed",
            "offers": [{"price": 4.99}],
        }
        response = app.test_client().get(f"/api/scans/{ObjectId()}")
        assert response.status_code == 200
        assert response.json["price_comparison"] is None
