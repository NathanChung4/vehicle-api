# Vehicle API

[![tests](https://github.com/NathanChung4/vehicle-api/actions/workflows/tests.yml/badge.svg)](https://github.com/NathanChung4/vehicle-api/actions/workflows/tests.yml)

A small web service for creating, reading, updating and deleting vehicles, stored in SQLite.
Built with Python, FastAPI and Pydantic; tested with pytest.

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
fastapi dev vehicle_api/main.py
```

The service runs at http://127.0.0.1:8000. Interactive docs, where every endpoint can be tried from the browser, are at http://127.0.0.1:8000/docs.

Data is saved to `vehicles.db` in the current folder. Set `VEHICLE_DB_PATH` to use another file.

## Test it

```bash
pytest
```

Each test gets its own empty database in a temporary folder, so tests never touch `vehicles.db` and can run in any order.

GitHub Actions runs the same suite on every push and pull request, on Python 3.11 and 3.13 (`.github/workflows/tests.yml`).

## API

| Method | Path | Success | Errors |
|---|---|---|---|
| `GET` | `/vehicle` | 200, list of vehicles | |
| `POST` | `/vehicle` | 201, the created vehicle | 400, 409, 422 |
| `GET` | `/vehicle/{vin}` | 200, the vehicle | 404 |
| `PUT` | `/vehicle/{vin}` | 200, the updated vehicle | 400, 404, 422 |
| `DELETE` | `/vehicle/{vin}` | 204, empty body | 404 |

A vehicle:

```json
{
  "vin": "1HGCM82633A004352",
  "manufacturer_name": "Honda",
  "description": "Blue sedan, one owner",
  "horse_power": 240,
  "model_name": "Accord",
  "model_year": 2003,
  "purchase_price": "12500.10",
  "fuel_type": "Gasoline"
}
```

Example:

```bash
curl -X POST http://127.0.0.1:8000/vehicle \
  -H "Content-Type: application/json" \
  -d '{"vin":"1HGCM82633A004352","manufacturer_name":"Honda","description":"Blue sedan","horse_power":240,"model_name":"Accord","model_year":2003,"purchase_price":12500.10,"fuel_type":"Gasoline"}'
```

### Errors

| Status | When | Body |
|---|---|---|
| 400 | The request body is not parseable JSON | `{"error": "Request body is not valid JSON"}` |
| 404 | No vehicle has that VIN | `{"error": "..."}` |
| 409 | A vehicle with that VIN already exists | `{"error": "..."}` |
| 422 | The JSON parses but is not a valid vehicle (null, missing or extra fields, wrong types, out of range) | `{"errors": [{"field": "horse_power", "message": "..."}]}` |

A 422 lists every problem at once, so a client can fix them all in one round trip.

## Validation rules

| Field | Rule |
|---|---|
| `vin` | 17 letters or digits, no I, O or Q (the real VIN format). Case-insensitive. |
| `manufacturer_name`, `model_name` | Text, 1 to 100 characters |
| `description` | Text, up to 1000 characters (may be empty) |
| `horse_power` | Whole number above 0 |
| `model_year` | Whole number from 1886 (the first car) to next year |
| `purchase_price` | 0 or more, at most 2 decimal places and 12 digits. Accepts a number or a string. |
| `fuel_type` | Text, 1 to 50 characters |

Every field is required, and unknown fields are rejected.

## Code layout

```
vehicle_api/
  models.py   the Vehicle shape and its validation rules (Pydantic)
  db.py       all SQL: the table and one function per operation
  main.py     routes, status codes and error handlers
tests/
  conftest.py fixtures: a fresh app per test and a valid vehicle
  test_vehicles.py
```

Each layer only talks to the one below it: routes call `db`, `db` runs SQL. To change storage (say, to PostgreSQL), only `db.py` changes.

## Design decisions

- **VIN is the primary key, stored in upper case.** The spec says VINs are unique and case-insensitive. Upper-casing every VIN on the way in (in the body and in the URL) makes the database's own primary key enforce uniqueness, with no extra index or `LOWER()` calls. The API always returns VINs in upper case.
- **The VIN is the unique identifier.** The spec says a vehicle is uniquely identified by its VIN and that `POST` returns the new vehicle "including its unique identifier", so the response includes the (normalized) VIN rather than a separate generated ID. A surrogate integer ID would add a second identity that the URLs (`/vehicle/{vin}`) never use.
- **Duplicate VIN returns 409 Conflict.** The request is well-formed, but it conflicts with the current state of the data. That is what 409 means; 400 and 422 are for problems in the request itself.
- **400 vs 422.** FastAPI returns 422 for every body problem, including broken JSON. A custom handler checks whether the raw body parses as JSON at all. If not, it returns 400; otherwise the 422 lists the field errors. The check reads the bytes directly, so it also works when a client leaves off the `Content-Type` header.
- **PUT replaces the whole vehicle, and the VIN cannot change.** The body must be a complete, valid vehicle, and its VIN must match the URL (ignoring case), or the response is 422. The VIN is the vehicle's identity; a different VIN means a different vehicle, so it's a delete plus a create.
- **Prices are `Decimal`, not `float`.** Floats can't store most cents exactly (`0.1 + 0.2 != 0.3`). Prices are kept as `Decimal` in Python and as text in SQLite (which has no exact decimal type). They are returned as strings with two decimal places, like `"12500.10"`, so no client turns them back into floats by accident.
- **Strict integers.** `"240"` or `true` for `horse_power` is a 422 rather than being silently converted. A client sending the wrong type is a bug worth surfacing.
- **SQLite.** No server to install, and the database is one file, so `pip install` plus one command runs the project. For many concurrent writers, I'd move to PostgreSQL, and only `db.py` would change.
- **One short connection per operation.** Each call opens a connection, commits (or rolls back on error) and closes it. Simple and safe for a service this size; a larger one would use a connection pool.
- **An app factory (`create_app`).** Tests build the app with their own temporary database, so they are isolated from each other and from real data.

## Possible next steps

- Filtering and sorting on `GET /vehicle` (for example `?manufacturer_name=Honda`)
- Pagination (`?limit=&offset=`) once the list grows
- `PATCH /vehicle/{vin}` for partial updates
- Schema migrations (for example with Alembic) once fields start changing
