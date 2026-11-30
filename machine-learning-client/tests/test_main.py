"""Tests for reading barcodes and looking up products."""

import io
import time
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

    def test_upc_product_and_stores(self):
        """Get the product picture and store prices from a barcode."""
        now = int(time.time())
        with patch("main.requests.get") as fake:
            fake.return_value.status_code = 200
            fake.return_value.json.return_value = {
                "items": [
                    {
                        "title": "Hershey's Affogato Bars",
                        "brand": "Hershey's",
                        "images": ["https://example.com/hershey.jpg"],
                        "offers": [
                            {
                                "merchant": "Walgreens",
                                "price": 7.99,
                                "link": "https://example.com/walgreens",
                                "updated_t": now,
                            },
                            {
                                "merchant": "Target",
                                "price": 5.99,
                                "link": "https://example.com/target",
                                "updated_t": now,
                            },
                        ],
                    }
                ]
            }

            product, stores = main.lookup_upc_product("0034000468393")

        assert product["name"] == "Hershey's Affogato Bars"
        assert product["image_url"] == "https://example.com/hershey.jpg"
        assert stores[0]["store"] == "Target"
        assert stores[0]["price"] == 5.99
        assert stores[0]["link"] == "https://example.com/target"
        assert stores[1]["store"] == "Walgreens"
        assert stores[0]["link"] == "https://example.com/target"
        assert stores[0]["updated_t"] == now
        assert stores[1]["store"] == "Walgreens"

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

    def test_find_stores_with_serpapi(self):
        """Find a store when UPCitemdb has no prices."""
        shopping = Mock()
        shopping.json.return_value = {
            "shopping_results": [{"title": "Example Milk", "product_id": "123"}]
        }

        product_page = Mock()
        product_page.json.return_value = {
            "product_results": {
                "stores": [
                    {
                        "name": "Grocery Store",
                        "extracted_price": 3.49,
                        "link": "https://example.com/milk",
                    }
                ]
            }
        }

        with patch("main.os.getenv", return_value="test-key"):
            with patch("main.requests.get", side_effect=[shopping, product_page]):
                stores = main.lookup_offers({"name": "Milk", "brand": "Example"})

        assert stores == [
            {
                "store": "Grocery Store",
                "price": 3.49,
                "link": "https://example.com/milk",
            }
        ]

    def test_ignores_old_and_zero_prices(self):
        """Do not show old listings or a price of zero."""
        old = int(time.time()) - (40 * 24 * 60 * 60)

        with patch("main.requests.get") as fake:
            fake.return_value.status_code = 200
            fake.return_value.json.return_value = {
                "items": [
                    {
                        "title": "Pasta Sauce",
                        "offers": [
                            {
                                "merchant": "Old Store",
                                "price": 8.32,
                                "link": "https://example.com/old",
                                "updated_t": old,
                            },
                            {
                                "merchant": "Free Store",
                                "price": 0,
                                "link": "https://example.com/free",
                                "updated_t": int(time.time()),
                            },
                        ],
                    }
                ]
            }

            product, stores = main.lookup_upc_product("123456789012")

        assert product["name"] == "Pasta Sauce"
        assert stores == []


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
                    with patch("main.lookup_upc_product", return_value=None):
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
            with patch("main.lookup_upc_product", return_value=None):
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

    def test_scan_with_upc_stores(self):
        """Save the product and stores found by its barcode."""
        collection = Mock()
        collection.find_one.return_value = {
            "_id": 5,
            "barcode_image": b"photo",
        }

        product = {"name": "Hershey's Affogato Bars"}
        stores = [
            {
                "store": "Target",
                "price": 5.99,
                "link": "https://example.com/target",
            }
        ]

        with patch("main.read_barcode", return_value="0034000468393"):
            with patch("main.lookup_upc_product", return_value=(product, stores)):
                main.process_one_scan(collection)

        collection.update_one.assert_called_once_with(
            {"_id": 5},
            {
                "$set": {
                    "status": "completed",
                    "barcode": "0034000468393",
                    "product": product,
                    "offers": stores,
                }
            },
        )

    def test_upc_product_without_recent_stores(self):
        """Fall back to live prices when the product has no recent stores."""
        collection = Mock()
        collection.find_one.return_value = {
            "_id": 6,
            "status": "pending",
            "barcode_image": b"photo",
        }
        product = {"name": "Pasta Sauce"}

        with patch("main.read_barcode", return_value="123456789012"):
            with patch("main.lookup_upc_product", return_value=(product, [])):
                with patch("main.lookup_offers", return_value=[]) as fake:
                    main.process_one_scan(collection)

        fake.assert_called_once_with(product)
        collection.update_one.assert_called_once_with(
            {"_id": 6},
            {
                "$set": {
                    "status": "completed",
                    "barcode": "123456789012",
                    "product": product,
                    "offers": [],
                }
            },
        )


@pytest.mark.parametrize(
    "link, expected",
    [
        ("/goto?url=abc", "https://www.google.com/goto?url=abc"),
        ("https://shop.example/item", "https://shop.example/item"),
        ("javascript:alert(1)", None),
        ("", None),
    ],
)
def test_store_links(link, expected, monkeypatch):
    """Normalize Google redirects and reject missing or unsafe links."""
    monkeypatch.setenv("SERPAPI_KEY", "test-key")
    monkeypatch.setattr(main, "find_shopping_product", lambda *args: "123")
    response = Mock()
    response.json.return_value = {
        "product_results": {
            "stores": [{"name": "Store", "extracted_price": 3.49, "link": link}]
        }
    }
    monkeypatch.setattr(main.requests, "get", Mock(return_value=response))
    offers = main.lookup_offers({"name": "Milk"})
    assert [offer["link"] for offer in offers] == ([expected] if expected else [])


def test_retry_name_without_brand(monkeypatch):
    """Retry a simpler query while still rejecting unrelated products."""
    monkeypatch.setenv("SERPAPI_KEY", "test-key")
    responses = []
    for data in [
        {"shopping_results": [{"title": "Peanut butter", "product_id": "wrong"}]},
        {"shopping_results": [{"title": "Nutella Spread", "product_id": "correct"}]},
        {
            "product_results": {
                "stores": [
                    {
                        "name": "Store",
                        "extracted_price": 4.99,
                        "link": "https://shop.example",
                    }
                ]
            }
        },
    ]:
        response = Mock()
        response.json.return_value = data
        responses.append(response)
    fake = Mock(side_effect=responses)
    monkeypatch.setattr(main.requests, "get", fake)
    assert (
        main.lookup_offers({"name": "Nutella", "brand": "Ferrero, Nutella"})[0]["price"]
        == 4.99
    )
    assert fake.call_args_list[1].kwargs["params"]["q"] == "Nutella"
    assert fake.call_args_list[2].kwargs["params"]["product_id"] == "correct"


def test_unrelated_products_are_not_offers(monkeypatch):
    """Never compare the scanned product against an unrelated cheap item."""
    monkeypatch.setenv("SERPAPI_KEY", "test-key")
    response = Mock()
    response.json.return_value = {
        "shopping_results": [{"title": "Peanut butter", "product_id": "wrong"}]
    }
    fake = Mock(return_value=response)
    monkeypatch.setattr(main.requests, "get", fake)
    assert not main.lookup_offers({"name": "Nutella", "brand": "Ferrero"})
    assert fake.call_count == 2
