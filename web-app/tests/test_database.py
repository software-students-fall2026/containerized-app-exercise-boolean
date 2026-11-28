"""Tests for the grocery MongoDB connection."""

import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from pymongo.errors import ServerSelectionTimeoutError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# pylint: disable=wrong-import-position
from database import DatabaseConnectionError, connect_database


def test_database_connection():
    """Verify successful database connection."""
    with patch("database.MongoClient") as mock_client:
        database = connect_database()

        mock_client.return_value.admin.command.assert_called_once_with("ping")
        mock_client.return_value.__getitem__.assert_called_once_with("boolean_barcode")
        assert database is not None


def test_database_environment_variables(monkeypatch):
    """Verify MongoDB environment settings are used."""
    monkeypatch.setenv("MONGO_URI", "mongodb://testhost:27017/")
    monkeypatch.setenv("MONGO_DB_NAME", "test_grocery")

    with patch("database.MongoClient") as mock_client:
        connect_database()

        mock_client.assert_called_once_with(
            "mongodb://testhost:27017/",
            serverSelectionTimeoutMS=3000,
        )
        mock_client.return_value.__getitem__.assert_called_once_with("test_grocery")


def test_database_connection_failure():
    """Verify database failures produce a clear exception."""
    with patch("database.MongoClient") as mock_client:
        mock_client.return_value.admin.command.side_effect = (
            ServerSelectionTimeoutError("Connection failed")
        )

        with pytest.raises(DatabaseConnectionError):
            connect_database()

        mock_client.return_value.close.assert_called_once()
