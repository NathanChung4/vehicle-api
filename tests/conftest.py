import pytest
from fastapi.testclient import TestClient

from vehicle_api.main import create_app

VALID_VIN = "1HGCM82633A004352"


@pytest.fixture
def client(tmp_path):
    """A fresh app on an empty, throwaway database for every test."""
    return TestClient(create_app(str(tmp_path / "test.db")))


@pytest.fixture
def vehicle():
    """A valid request body. Tests copy it and change one field."""
    return {
        "vin": VALID_VIN,
        "manufacturer_name": "Honda",
        "description": "Blue sedan, one owner",
        "horse_power": 240,
        "model_name": "Accord",
        "model_year": 2003,
        "purchase_price": "12500.10",
        "fuel_type": "Gasoline",
    }
