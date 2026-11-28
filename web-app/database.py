"""MongoDB connection utilities for the grocery web app."""

import os

from pymongo import MongoClient
from pymongo.errors import PyMongoError


class DatabaseConnectionError(Exception):
    """Raised when the grocery database is unavailable."""


def connect_database():
    """Connect to MongoDB and return the grocery database."""
    mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
    database_name = os.getenv("MONGO_DB_NAME", "boolean_barcode")

    client = MongoClient(
        mongo_uri,
        serverSelectionTimeoutMS=3000,
    )

    try:
        client.admin.command("ping")
    except PyMongoError as error:
        client.close()
        raise DatabaseConnectionError(
            "Unable to connect to the grocery database."
        ) from error

    return client[database_name]
