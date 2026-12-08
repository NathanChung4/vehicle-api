"""Request/response shapes for a Vehicle, and the validation rules they enforce."""

import re
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# A real VIN is 17 characters: letters and digits, never I, O or Q
# (they look too much like 1 and 0).
VIN_PATTERN = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
FIRST_MODEL_YEAR = 1886  # the first production car


def normalize_vin(vin: str) -> str:
    """VINs are case-insensitive, so we store and compare them in upper case."""
    return vin.strip().upper()


class Vehicle(BaseModel):
    # Reject unknown fields, so a typo like "horsepower" is a 422, not silently ignored.
    model_config = ConfigDict(extra="forbid")

    vin: str
    manufacturer_name: str = Field(min_length=1, max_length=100)
    description: str = Field(max_length=1000)
    # strict=True: "240" (a string) or true (a bool) is rejected instead of coerced.
    horse_power: int = Field(gt=0, strict=True)
    model_name: str = Field(min_length=1, max_length=100)
    model_year: int = Field(strict=True)
    # Decimal, not float: money must be exact (0.1 + 0.2 != 0.3 in floats).
    purchase_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    fuel_type: str = Field(min_length=1, max_length=50)

    @field_validator("vin")
    @classmethod
    def check_vin(cls, value: str) -> str:
        vin = normalize_vin(value)
        if not VIN_PATTERN.fullmatch(vin):
            raise ValueError("VIN must be 17 letters or digits, without I, O or Q")
        return vin

    @field_validator("purchase_price")
    @classmethod
    def two_decimal_places(cls, value: Decimal) -> Decimal:
        # Always cents: 12500.1 and 12500 come back as "12500.10" and "12500.00".
        return value.quantize(Decimal("0.01"))

    @field_validator("model_year")
    @classmethod
    def check_model_year(cls, value: int) -> int:
        latest = date.today().year + 1  # next year's models go on sale early
        if not FIRST_MODEL_YEAR <= value <= latest:
            raise ValueError(f"model_year must be between {FIRST_MODEL_YEAR} and {latest}")
        return value
