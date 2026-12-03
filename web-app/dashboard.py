"""Flask routes for the grocery price comparison dashboard"""

from bson import ObjectId
from flask import Blueprint, jsonify, render_template, request
from pymongo.errors import PyMongoError

from database import connect_database, DatabaseConnectionError

from price_comparison import parse_price_cents, compare_prices

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/dashboard")
def dashboard():
    """Display the grocery dashboard and recent scans."""
    database = None
    try:
        database = connect_database()
        scans_collection = database["scans"]

        # Show only completed scans in the product history.
        recent_scans = list(
            scans_collection.find(
                {"status": "completed"},
                {"barcode_image": 0},
            )
            .sort("_id", -1)
            .limit(5)
        )

    except (DatabaseConnectionError, PyMongoError):
        recent_scans = []
    finally:
        if database is not None:
            database.client.close()

    return render_template(
        "dashboard.html",
        recent_scans=recent_scans,
    )


@dashboard_bp.post("/scan")
def upload_scan():
    """Receive a barcode image and save it for processing."""

    # Get the uploaded image from the form.
    photo = request.files.get("barcode_image")

    # Make sure the user selected a file.
    if photo is None or photo.filename == "":
        return jsonify({"error": "Please select an image."}), 400

    # Read the uploaded image as bytes.
    image_bytes = photo.read()

    if not image_bytes:
        return jsonify({"error": "The uploaded image is empty."}), 400

    try:
        in_store_price_cents = parse_price_cents(request.form.get("in_store_price"))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    database = None
    try:
        # Connect to our grocery database.
        database = connect_database()
        scans_collection = database["scans"]

        # Save the image as a pending scan.
        scan = {
            "barcode_image": image_bytes,
            "status": "pending",
        }

        if in_store_price_cents is not None:
            scan["in_store_price_cents"] = in_store_price_cents

        result = scans_collection.insert_one(scan)

        # Send the new scan ID back to the browser.
        return (
            jsonify(
                {
                    "scan_id": str(result.inserted_id),
                    "status": "pending",
                }
            ),
            202,
        )

    except (DatabaseConnectionError, PyMongoError):
        return jsonify({"error": "Could not save the image. Please try again."}), 503

    finally:
        if database is not None:
            database.client.close()


@dashboard_bp.get("/api/scans/<scan_id>")
def get_scan(scan_id):
    """Return the status and results of a barcode scan."""

    # Check whether the scan ID is valid.
    if not ObjectId.is_valid(scan_id):
        return jsonify({"error": "Invalid scan ID."}), 400

    database = None
    try:
        database = connect_database()
        scans_collection = database["scans"]

        # Find the scan without returning the image bytes.
        scan = scans_collection.find_one(
            {"_id": ObjectId(scan_id)},
            {"barcode_image": 0},
        )

        if scan is None:
            return jsonify({"error": "Scan not found."}), 404

        # Start with the current scan status.
        result = {"status": scan.get("status", "pending")}

        # Include product information when the scan succeeds.
        if scan.get("status") == "completed":
            result["barcode"] = scan.get("barcode")
            result["product"] = scan.get("product")
            result["offers"] = scan.get("offers", [])
            result["offers_error"] = scan.get("offers_error")
            result["in_store_price_cents"] = scan.get("in_store_price_cents")
            result["price_comparison"] = compare_prices(
                result["in_store_price_cents"], result["offers"]
            )

        # Return the error if barcode processing fails.
        elif scan.get("status") == "failed":
            result["error"] = scan.get("error", "Barcode scanning failed.")

        return jsonify(result)

    except (DatabaseConnectionError, PyMongoError):
        return jsonify({"error": "Could not retrieve scan results."}), 503

    finally:
        if database is not None:
            database.client.close()
