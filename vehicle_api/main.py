"""The HTTP layer: routes, status codes and error responses."""

import json
import os

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .db import Database, DuplicateVin
from .models import Vehicle, normalize_vin


def create_app(db_path: str | None = None) -> FastAPI:
    """Build the app. Tests pass their own throwaway database path."""
    app = FastAPI(title="Vehicle API")
    db = Database(db_path or os.environ.get("VEHICLE_DB_PATH", "vehicles.db"))

    # ---- Errors -------------------------------------------------------------

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # FastAPI reports unparseable JSON as a 422 like any other validation
        # error. The spec wants it split: body isn't JSON at all -> 400;
        # JSON that parses but is wrong (null, missing or bad fields) -> 422.
        # We check the raw bytes ourselves, so this holds even when the client
        # forgot the "Content-Type: application/json" header.
        if request.method in ("POST", "PUT"):
            try:
                json.loads(await request.body())
            except ValueError:  # includes json.JSONDecodeError and bad UTF-8
                return JSONResponse(status_code=400, content={"error": "Request body is not valid JSON"})
        errors = exc.errors()
        return JSONResponse(
            status_code=422,
            content={"errors": [
                {"field": ".".join(str(p) for p in e["loc"] if p != "body") or "body",
                 "message": e["msg"]}
                for e in errors
            ]},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        # Same {"error": ...} shape as the 400 above, for 404, 409 and so on.
        return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})

    # ---- Routes -------------------------------------------------------------

    @app.get("/vehicle", response_model=list[Vehicle])
    def list_vehicles():
        return db.list_all()

    @app.post("/vehicle", response_model=Vehicle, status_code=201)
    def create_vehicle(vehicle: Vehicle):
        try:
            return db.create(vehicle)
        except DuplicateVin:
            raise HTTPException(409, f"Vehicle with VIN {vehicle.vin} already exists")

    @app.get("/vehicle/{vin}", response_model=Vehicle)
    def get_vehicle(vin: str):
        vehicle = db.get(normalize_vin(vin))
        if vehicle is None:
            raise HTTPException(404, f"No vehicle with VIN {vin}")
        return vehicle

    @app.put("/vehicle/{vin}", response_model=Vehicle)
    def update_vehicle(vin: str, vehicle: Vehicle):
        vin = normalize_vin(vin)
        # The VIN is the identity; changing it would be a different vehicle.
        if vehicle.vin != vin:
            return JSONResponse(
                status_code=422,
                content={"errors": [{"field": "vin", "message": "VIN in the body must match the VIN in the URL"}]},
            )
        updated = db.update(vin, vehicle)
        if updated is None:
            raise HTTPException(404, f"No vehicle with VIN {vin}")
        return updated

    @app.delete("/vehicle/{vin}", status_code=204)
    def delete_vehicle(vin: str):
        if not db.delete(normalize_vin(vin)):
            raise HTTPException(404, f"No vehicle with VIN {vin}")
        return Response(status_code=204)

    return app


app = create_app()
