import pytest

from conftest import VALID_VIN

OTHER_VIN = "2T1BURHE0JC123456"


# ---- Happy paths ------------------------------------------------------------

def test_list_starts_empty(client):
    response = client.get("/vehicle")
    assert response.status_code == 200
    assert response.json() == []


def test_create_returns_201_and_the_record(client, vehicle):
    response = client.post("/vehicle", json=vehicle)
    assert response.status_code == 201
    assert response.json() == vehicle


def test_get_one(client, vehicle):
    client.post("/vehicle", json=vehicle)
    response = client.get(f"/vehicle/{VALID_VIN}")
    assert response.status_code == 200
    assert response.json() == vehicle


def test_list_returns_all(client, vehicle):
    client.post("/vehicle", json=vehicle)
    client.post("/vehicle", json={**vehicle, "vin": OTHER_VIN})
    vins = [v["vin"] for v in client.get("/vehicle").json()]
    assert vins == [VALID_VIN, OTHER_VIN]


def test_update(client, vehicle):
    client.post("/vehicle", json=vehicle)
    changed = {**vehicle, "horse_power": 300, "description": "Repainted red"}
    response = client.put(f"/vehicle/{VALID_VIN}", json=changed)
    assert response.status_code == 200
    assert response.json() == changed
    assert client.get(f"/vehicle/{VALID_VIN}").json() == changed


def test_delete(client, vehicle):
    client.post("/vehicle", json=vehicle)
    response = client.delete(f"/vehicle/{VALID_VIN}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/vehicle/{VALID_VIN}").status_code == 404


# ---- VIN rules ----------------------------------------------------------------

def test_vin_is_case_insensitive(client, vehicle):
    client.post("/vehicle", json={**vehicle, "vin": VALID_VIN.lower()})
    response = client.get(f"/vehicle/{VALID_VIN.lower()}")
    assert response.status_code == 200
    assert response.json()["vin"] == VALID_VIN  # stored in upper case


def test_duplicate_vin_is_409_even_in_other_case(client, vehicle):
    client.post("/vehicle", json=vehicle)
    response = client.post("/vehicle", json={**vehicle, "vin": VALID_VIN.lower()})
    assert response.status_code == 409
    assert "error" in response.json()


@pytest.mark.parametrize("method", ["get", "delete"])
def test_unknown_vin_is_404(client, method):
    response = getattr(client, method)(f"/vehicle/{OTHER_VIN}")
    assert response.status_code == 404
    assert "error" in response.json()


def test_update_unknown_vin_is_404(client, vehicle):
    response = client.put(f"/vehicle/{VALID_VIN}", json=vehicle)
    assert response.status_code == 404


def test_update_with_different_vin_in_body_is_422(client, vehicle):
    client.post("/vehicle", json=vehicle)
    response = client.put(f"/vehicle/{VALID_VIN}", json={**vehicle, "vin": OTHER_VIN})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "vin"


def test_update_vin_in_body_may_differ_only_by_case(client, vehicle):
    client.post("/vehicle", json=vehicle)
    response = client.put(f"/vehicle/{VALID_VIN.lower()}", json=vehicle)
    assert response.status_code == 200


# ---- 400: the body is not JSON at all ----------------------------------------

@pytest.mark.parametrize("body", ['{"vin": ', "not json", "", "{'vin': 'single quotes'}"])
def test_unparseable_body_is_400(client, body):
    response = client.post("/vehicle", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    assert response.json() == {"error": "Request body is not valid JSON"}


def test_unparseable_body_is_400_without_json_header(client):
    response = client.post("/vehicle", content='{"vin": ')
    assert response.status_code == 400


def test_unparseable_body_on_put_is_400(client):
    response = client.put(f"/vehicle/{VALID_VIN}", content="{", headers={"Content-Type": "application/json"})
    assert response.status_code == 400


# ---- 422: valid JSON, invalid vehicle -----------------------------------------

@pytest.mark.parametrize("body", ["null", "[]", "42", '"a string"'])
def test_json_that_is_not_an_object_is_422(client, body):
    response = client.post("/vehicle", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422


@pytest.mark.parametrize("field, value", [
    ("vin", "TOO-SHORT"),
    ("vin", "1HGCM82633A00435O"),      # letter O is never used in a VIN
    ("vin", None),
    ("manufacturer_name", ""),
    ("horse_power", -5),
    ("horse_power", 0),
    ("horse_power", "240"),            # a string, not an int
    ("horse_power", 240.5),
    ("horse_power", True),
    ("model_year", 1800),
    ("model_year", 3000),
    ("purchase_price", "-1.00"),
    ("purchase_price", "12.345"),      # more than 2 decimal places
    ("purchase_price", "free"),
    ("fuel_type", None),
])
def test_invalid_field_is_422_and_names_the_field(client, vehicle, field, value):
    response = client.post("/vehicle", json={**vehicle, field: value})
    assert response.status_code == 422
    assert field in [e["field"] for e in response.json()["errors"]]


def test_missing_fields_are_all_listed(client):
    response = client.post("/vehicle", json={"vin": VALID_VIN})
    assert response.status_code == 422
    fields = {e["field"] for e in response.json()["errors"]}
    assert fields == {"manufacturer_name", "description", "horse_power",
                      "model_name", "model_year", "purchase_price", "fuel_type"}


def test_unknown_field_is_422(client, vehicle):
    response = client.post("/vehicle", json={**vehicle, "horsepower": 240})
    assert response.status_code == 422


def test_invalid_put_body_is_422(client, vehicle):
    client.post("/vehicle", json=vehicle)
    response = client.put(f"/vehicle/{VALID_VIN}", json={**vehicle, "horse_power": -1})
    assert response.status_code == 422


# ---- Price stays exact ----------------------------------------------------------

def test_price_is_exact(client, vehicle):
    client.post("/vehicle", json={**vehicle, "purchase_price": "0.30"})
    assert client.get(f"/vehicle/{VALID_VIN}").json()["purchase_price"] == "0.30"


def test_price_accepts_a_json_number(client, vehicle):
    response = client.post("/vehicle", json={**vehicle, "purchase_price": 19999.99})
    assert response.status_code == 201
    assert response.json()["purchase_price"] == "19999.99"


@pytest.mark.parametrize("sent, stored", [(12500.1, "12500.10"), (12500, "12500.00"), ("7", "7.00")])
def test_price_is_always_shown_in_cents(client, vehicle, sent, stored):
    response = client.post("/vehicle", json={**vehicle, "purchase_price": sent})
    assert response.json()["purchase_price"] == stored


def test_data_survives_a_restart(tmp_path, vehicle):
    from fastapi.testclient import TestClient
    from vehicle_api.main import create_app

    db_path = str(tmp_path / "persist.db")
    TestClient(create_app(db_path)).post("/vehicle", json=vehicle)
    assert TestClient(create_app(db_path)).get(f"/vehicle/{VALID_VIN}").status_code == 200
