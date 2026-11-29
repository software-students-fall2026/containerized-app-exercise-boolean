# pylint: disable=duplicate-code
"""API routes for recommending similar grocery products."""

import re

from bson import ObjectId
from flask import Blueprint, jsonify
from pymongo.errors import PyMongoError

from database import connect_database, DatabaseConnectionError
from similar_products import find_similar_products

similar_products_bp = Blueprint("similar_products", __name__)


# pylint: disable=too-many-return-statements
@similar_products_bp.get("/api/scans/<scan_id>/similar-products")
def get_similar_products(scan_id):
    """Return recommendations for a completed barcode scan."""
    if not ObjectId.is_valid(scan_id):
        return jsonify({"error": "Invalid scan ID."}), 400

    database = None

    try:
        database = connect_database()

        scan = database["scans"].find_one(
            {"_id": ObjectId(scan_id)},
            {"barcode_image": 0},
        )

        if scan is None:
            return jsonify({"error": "Scan not found."}), 404

        if scan.get("status") != "completed":
            return jsonify({"error": "Scan is not completed."}), 409

        product = scan.get("product")
        if not isinstance(product, dict):
            return jsonify({"recommendations": []})

        category = product.get("category")
        if not isinstance(category, str) or not category.strip():
            return jsonify({"recommendations": []})

        candidates = list(
            database["products"].find(
                {
                    "category": {
                        "$regex": f"^{re.escape(category.strip())}$",
                        "$options": "i",
                    }
                },
                {"_id": 0},
            )
        )

        recommendations = find_similar_products(product, candidates)

        return jsonify({"recommendations": recommendations})

    except (DatabaseConnectionError, PyMongoError):
        return jsonify({"error": "Could not retrieve recommendations."}), 503

    finally:
        if database is not None:
            database.client.close()
