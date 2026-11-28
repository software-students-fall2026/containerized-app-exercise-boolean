"""Tests for reading barcodes and looking up products."""

import io
from unittest.mock import Mock, patch

import pytest
import requests
import zxingcpp
from PIL import Image

import main


class TestMain:
    """Tests for the barcode and product functions."""

    def test_reads_barcode(self):
        """A barcode photo should return the correct number."""
        # Make a barcode image for this test.
        # pylint: disable=no-member
        barcode = zxingcpp.create_barcode("3017620422003", zxingcpp.BarcodeFormat.EAN13)
        # pylint: enable=no-member

        image = Image.fromarray(barcode.to_image(scale=4))
        photo = io.BytesIO()
        image.save(photo, format="PNG")

        actual = main.read_barcode(photo.getvalue())

        assert actual == "3017620422003"

    def test_blank_photo(self):
        """A photo without a barcode should give an error."""
        photo = io.BytesIO()
        Image.new("RGB", (200, 200), "white").save(photo, format="PNG")

        with pytest.raises(ValueError, match="No barcode"):
            main.read_barcode(photo.getvalue())

    def test_invalid_image(self):
        """A file that is not an image should give an error."""
        with pytest.raises(ValueError, match="valid image"):
            main.read_barcode(b"not an image")

    def test_skips_invalid_barcode(self):
        """Ignore invalid barcode text and return the next valid number."""
        photo = io.BytesIO()
        Image.new("RGB", (20, 20), "white").save(photo, format="PNG")

        barcodes = [
            Mock(text="hello"),
            Mock(text="123456789"),
            Mock(text="12345678"),
        ]

        with patch("main.zxingcpp.read_barcodes", return_value=barcodes):
            actual = main.read_barcode(photo.getvalue())

        assert actual == "12345678"

    def test_product_found(self):
        """A listed product should return its details."""
        with patch("main.requests.get") as fake_get:
            fake_get.return_value.json.return_value = {
                "status": 1,
                "product": {
                    "product_name": "Chocolate spread",
                    "brands": "Example Brand",
                    "image_front_url": "https://example.com/image.jpg",
                    "categories_tags": ["en:spreads"],
                },
            }

            actual = main.lookup_product("3017620422003")

        assert actual["barcode"] == "3017620422003"
        assert actual["name"] == "Chocolate spread"
        assert actual["brand"] == "Example Brand"
        assert actual["image_url"] == "https://example.com/image.jpg"
        assert actual["categories"] == ["en:spreads"]

    def test_product_not_found(self):
        """An unknown barcode should give an error."""
        with patch("main.requests.get") as fake_get:
            fake_get.return_value.json.return_value = {"status": 0}

            with pytest.raises(ValueError, match="Product not found"):
                main.lookup_product("12345678")

    def test_product_api_timeout(self):
        """An API timeout should be reported as an error."""
        with patch("main.requests.get", side_effect=requests.Timeout):
            with pytest.raises(requests.Timeout):
                main.lookup_product("3017620422003")

    def test_product_with_missing_details(self):
        """Use default values when product details are missing."""
        with patch("main.requests.get") as fake_get:
            fake_get.return_value.json.return_value = {
                "status": 1,
                "product": {
                    "product_name": None,
                    "brands": None,
                    "image_front_url": None,
                    "categories_tags": None,
                },
            }

            actual = main.lookup_product("12345678")

        assert actual["name"] == "Unnamed product"
        assert actual["brand"] == ""
        assert actual["image_url"] == ""
        assert actual["categories"] == []

    def test_product_api_http_error(self):
        """An HTTP error should be passed on."""
        with patch("main.requests.get") as fake_get:
            fake_get.return_value.raise_for_status.side_effect = requests.HTTPError(
                "Server error"
            )

            with pytest.raises(requests.HTTPError):
                main.lookup_product("12345678")


class TestScanProcessing:
    """Tests for processing uploaded scans."""

    def test_no_pending_scan(self):
        """Return False when there is no scan to process."""
        collection = Mock()
        collection.find_one.return_value = None

        actual = main.process_one_scan(collection)

        assert actual is False
        collection.update_one.assert_not_called()

    def test_missing_photo(self):
        """Save an error when a scan has no photo."""
        collection = Mock()
        collection.find_one.return_value = {
            "_id": 1,
            "status": "pending",
        }

        actual = main.process_one_scan(collection)

        assert actual is True
        collection.update_one.assert_called_once_with(
            {"_id": 1},
            {
                "$set": {
                    "status": "failed",
                    "error": "No barcode photo was uploaded.",
                }
            },
        )

    def test_successful_scan(self):
        """Save the barcode, product, and online offers."""
        collection = Mock()
        collection.find_one.return_value = {
            "_id": 2,
            "status": "pending",
            "barcode_image": b"photo",
        }

        with patch("main.read_barcode", return_value="12345678"):
            with patch(
                "main.lookup_product",
                return_value={"name": "Milk"},
            ):
                with patch("main.lookup_offers", return_value=[]):
                    main.process_one_scan(collection)

        collection.update_one.assert_called_once_with(
            {"_id": 2},
            {
                "$set": {
                    "status": "completed",
                    "barcode": "12345678",
                    "product": {"name": "Milk"},
                    "offers": [],
                }
            },
        )

    def test_barcode_error(self):
        """Save an error when no barcode is found."""
        collection = Mock()
        collection.find_one.return_value = {
            "_id": 3,
            "status": "pending",
            "barcode_image": b"photo",
        }

        with patch(
            "main.read_barcode",
            side_effect=ValueError("No barcode found"),
        ):
            main.process_one_scan(collection)

        collection.update_one.assert_called_once_with(
            {"_id": 3},
            {
                "$set": {
                    "status": "failed",
                    "error": "No barcode found",
                }
            },
        )

    def test_product_api_error_during_scan(self):
        """Save an error when product lookup fails."""
        collection = Mock()
        collection.find_one.return_value = {
            "_id": 4,
            "status": "pending",
            "barcode_image": b"photo",
        }

        with patch("main.read_barcode", return_value="12345678"):
            with patch(
                "main.lookup_product",
                side_effect=requests.ConnectionError("Connection failed"),
            ):
                main.process_one_scan(collection)

        collection.update_one.assert_called_once_with(
            {"_id": 4},
            {
                "$set": {
                    "status": "failed",
                    "error": "Connection failed",
                    "barcode": "12345678",
                }
            },
        )

    def test_process_scans_closes_connection(self):
        """Close MongoDB when the scanning loop stops."""
        with patch("main.MongoClient") as fake_client:
            with patch("main.process_one_scan", return_value=False):
                with patch(
                    "main.time.sleep",
                    side_effect=KeyboardInterrupt,
                ):
                    with pytest.raises(KeyboardInterrupt):
                        main.process_scans()

        fake_client.return_value.close.assert_called_once()
