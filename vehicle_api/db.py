"""All SQL lives here. Routes call these functions and never touch SQL directly."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal

from .models import Vehicle

COLUMNS = (
    "vin", "manufacturer_name", "description", "horse_power",
    "model_name", "model_year", "purchase_price", "fuel_type",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS vehicles (
    vin               TEXT PRIMARY KEY,   -- stored upper case, so unique ignoring case
    manufacturer_name TEXT NOT NULL,
    description       TEXT NOT NULL,
    horse_power       INTEGER NOT NULL,
    model_name        TEXT NOT NULL,
    model_year        INTEGER NOT NULL,
    purchase_price    TEXT NOT NULL,      -- Decimal as text: SQLite has no exact decimal type
    fuel_type         TEXT NOT NULL
)
"""


class DuplicateVin(Exception):
    pass


class Database:
    def __init__(self, path: str):
        self.path = path
        with self._connect() as conn:
            conn.execute(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """One short connection per call: commits on success, rolls back on error, always closes."""
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row  # rows behave like dicts
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def _to_vehicle(row: sqlite3.Row) -> Vehicle:
        data = dict(row)
        data["purchase_price"] = Decimal(data["purchase_price"])
        return Vehicle.model_validate(data)

    @staticmethod
    def _to_params(vehicle: Vehicle) -> dict:
        params = vehicle.model_dump()
        params["purchase_price"] = str(vehicle.purchase_price)
        return params

    def list_all(self) -> list[Vehicle]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM vehicles ORDER BY vin").fetchall()
        return [self._to_vehicle(r) for r in rows]

    def get(self, vin: str) -> Vehicle | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM vehicles WHERE vin = ?", (vin,)).fetchone()
        return self._to_vehicle(row) if row else None

    def create(self, vehicle: Vehicle) -> Vehicle:
        placeholders = ", ".join(f":{c}" for c in COLUMNS)
        sql = f"INSERT INTO vehicles ({', '.join(COLUMNS)}) VALUES ({placeholders})"
        try:
            with self._connect() as conn:
                conn.execute(sql, self._to_params(vehicle))
        except sqlite3.IntegrityError as exc:  # primary key already taken
            raise DuplicateVin(vehicle.vin) from exc
        return vehicle

    def update(self, vin: str, vehicle: Vehicle) -> Vehicle | None:
        assignments = ", ".join(f"{c} = :{c}" for c in COLUMNS if c != "vin")
        sql = f"UPDATE vehicles SET {assignments} WHERE vin = :vin"
        with self._connect() as conn:
            cursor = conn.execute(sql, self._to_params(vehicle))
        return vehicle if cursor.rowcount else None

    def delete(self, vin: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM vehicles WHERE vin = ?", (vin,))
        return cursor.rowcount > 0
