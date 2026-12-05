"""Local HTTP server hosting the Municipal Waste Tracker web console.

Domain: Civic & Municipal Services
Serves web_dashboard.html and a JSON REST API backed directly by database.py
and municipal_waste.db on http://127.0.0.1:8000.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

import database as db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(BASE_DIR, "web_dashboard.html")
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def _validate_non_empty(value: Any, field_name: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise ValueError(f"{field_name} cannot be empty.")
    return text


def _validate_iso_date(value: Any, field_name: str) -> str:
    text = _validate_non_empty(value, field_name)
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"{field_name} must follow YYYY-MM-DD format.") from exc
    return text


def _validate_float(value: Any, field_name: str, allow_zero: bool = True) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid number.") from exc
    if allow_zero and num < 0:
        raise ValueError(f"{field_name} cannot be negative.")
    if not allow_zero and num <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    return round(num, 2)


def _validate_fill_pct(value: Any) -> int:
    try:
        pct = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Fill percentage must be an integer between 0 and 100.") from exc
    if not (0 <= pct <= 100):
        raise ValueError("Fill percentage must be between 0 and 100.")
    return pct


def _validate_phone(value: Any) -> str:
    digits = re.sub(r"[\s\-\(\)]", "", str(value or "").strip())
    if digits.startswith("+91"):
        digits = digits[3:]
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise ValueError("Driver Phone must be a valid 10-digit Indian mobile number (starting with 6–9).")
    return digits


class MunicipalRequestHandler(BaseHTTPRequestHandler):
    """HTTP handler for static dashboard HTML and JSON CRUD endpoints."""

    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep server output quiet and clean

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self) -> None:
        with open(HTML_PATH, "rb") as fh:
            body = fh.read()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def _parse_entity_id(self, parts: list[str], index: int) -> int:
        try:
            return int(parts[index])
        except (IndexError, ValueError) as exc:
            raise ValueError("Invalid resource ID.") from exc

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        search = qs.get("search", [""])[0]
        ward = qs.get("ward", ["All Wards"])[0]
        driver = qs.get("driver", ["All Drivers"])[0]
        status = qs.get("status", ["All Statuses"])[0]

        try:
            if parsed.path in ("/", "/index.html"):
                self._send_html()
            elif parsed.path == "/api/bootstrap":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "kpis": db.get_kpi_summary(),
                        "wards": db.get_all_wards(),
                        "dumpsters": db.get_all_dumpsters(),
                        "trucks": db.get_all_trucks(),
                        "roster": db.get_collection_roster(search, ward, driver, status),
                        "analytics": db.get_ward_analytics(),
                    },
                )
            elif parsed.path == "/api/roster":
                self._send_json(
                    HTTPStatus.OK,
                    {"roster": db.get_collection_roster(search, ward, driver, status)},
                )
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        try:
            data = self._read_json_body()
            if parsed.path == "/api/trips":
                trip_id = db.add_trip(
                    truck_id=int(data["truck_id"]),
                    dumpster_id=int(data["dumpster_id"]),
                    trip_date=_validate_iso_date(data.get("trip_date"), "Trip Date"),
                    waste_weight_collected=_validate_float(data.get("waste_weight_collected", 0.0), "Weight Collected (kg)"),
                    status=_validate_non_empty(data.get("status"), "Trip Status"),
                )
                self._send_json(HTTPStatus.CREATED, {"trip_id": trip_id})
            elif parsed.path == "/api/dumpsters":
                dumpster_id = db.add_dumpster(
                    location=_validate_non_empty(data.get("location"), "Dumpster Location"),
                    ward_no=_validate_non_empty(data.get("ward_no"), "Zone / Ward"),
                    capacity_kg=_validate_float(data.get("capacity_kg"), "Capacity (kg)", allow_zero=False),
                    current_fill_pct=_validate_fill_pct(data.get("current_fill_pct", 0)),
                    last_cleared=_validate_iso_date(data.get("last_cleared"), "Last Cleared Date"),
                )
                self._send_json(HTTPStatus.CREATED, {"dumpster_id": dumpster_id})
            elif len(parts) == 4 and parts[0] == "api" and parts[1] == "dumpsters" and parts[3] == "clear":
                dumpster_id = self._parse_entity_id(parts, 2)
                raw_weight = data.get("collected_weight")
                weight = _validate_float(raw_weight, "Weight Collected (kg)") if raw_weight is not None else None
                result = db.mark_dumpster_cleared(
                    dumpster_id=dumpster_id,
                    trip_id=int(data["trip_id"]) if data.get("trip_id") else None,
                    truck_id=int(data["truck_id"]) if data.get("truck_id") else None,
                    collected_weight=weight,
                )
                self._send_json(HTTPStatus.OK, result)
            elif parsed.path == "/api/trucks":
                plate = _validate_non_empty(data.get("plate_no"), "Truck Plate No").upper()
                if len(plate) < 4:
                    raise ValueError("Truck Plate No looks too short.")
                truck_id = db.add_truck(
                    plate_no=plate,
                    driver_name=_validate_non_empty(data.get("driver_name"), "Driver Name"),
                    phone=_validate_phone(data.get("phone")),
                )
                self._send_json(HTTPStatus.CREATED, {"truck_id": truck_id})
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})
        except sqlite3.IntegrityError:
            self._send_json(HTTPStatus.CONFLICT, {"error": "Database constraint error (duplicate plate or invalid reference)."})
        except (ValueError, KeyError, TypeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except sqlite3.Error as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        try:
            data = self._read_json_body()
            if len(parts) == 3 and parts[0] == "api" and parts[1] == "trips":
                trip_id = self._parse_entity_id(parts, 2)
                db.update_trip(
                    trip_id=trip_id,
                    truck_id=int(data["truck_id"]),
                    dumpster_id=int(data["dumpster_id"]),
                    trip_date=_validate_iso_date(data.get("trip_date"), "Trip Date"),
                    waste_weight_collected=_validate_float(data.get("waste_weight_collected", 0.0), "Weight Collected (kg)"),
                    status=_validate_non_empty(data.get("status"), "Trip Status"),
                )
                self._send_json(HTTPStatus.OK, {"updated": trip_id})
            elif len(parts) == 3 and parts[0] == "api" and parts[1] == "dumpsters":
                dumpster_id = self._parse_entity_id(parts, 2)
                db.update_dumpster(
                    dumpster_id=dumpster_id,
                    location=_validate_non_empty(data.get("location"), "Dumpster Location"),
                    ward_no=_validate_non_empty(data.get("ward_no"), "Zone / Ward"),
                    capacity_kg=_validate_float(data.get("capacity_kg"), "Capacity (kg)", allow_zero=False),
                    current_fill_pct=_validate_fill_pct(data.get("current_fill_pct", 0)),
                    last_cleared=_validate_iso_date(data.get("last_cleared"), "Last Cleared Date"),
                )
                self._send_json(HTTPStatus.OK, {"updated": dumpster_id})
            elif len(parts) == 3 and parts[0] == "api" and parts[1] == "trucks":
                truck_id = self._parse_entity_id(parts, 2)
                plate = _validate_non_empty(data.get("plate_no"), "Truck Plate No").upper()
                if len(plate) < 4:
                    raise ValueError("Truck Plate No looks too short.")
                db.update_truck(
                    truck_id=truck_id,
                    plate_no=plate,
                    driver_name=_validate_non_empty(data.get("driver_name"), "Driver Name"),
                    phone=_validate_phone(data.get("phone")),
                )
                self._send_json(HTTPStatus.OK, {"updated": truck_id})
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})
        except sqlite3.IntegrityError:
            self._send_json(HTTPStatus.CONFLICT, {"error": "Database constraint error (duplicate plate or invalid reference)."})
        except (ValueError, KeyError, TypeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except sqlite3.Error as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        try:
            data = self._read_json_body()
            if len(parts) == 4 and parts[0] == "api" and parts[1] == "dumpsters" and parts[3] == "fill":
                dumpster_id = self._parse_entity_id(parts, 2)
                fill_pct = _validate_fill_pct(data.get("current_fill_pct"))
                db.update_dumpster_fill(dumpster_id, fill_pct)
                self._send_json(HTTPStatus.OK, {"dumpster_id": dumpster_id, "current_fill_pct": fill_pct})
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})
        except (ValueError, KeyError, TypeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except sqlite3.Error as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        qs = parse_qs(parsed.query)
        cascade = qs.get("cascade", ["0"])[0] == "1"
        try:
            if len(parts) == 3 and parts[0] == "api" and parts[1] == "trips":
                trip_id = self._parse_entity_id(parts, 2)
                db.delete_trip(trip_id)
                self._send_json(HTTPStatus.OK, {"deleted": trip_id})
            elif len(parts) == 3 and parts[0] == "api" and parts[1] == "dumpsters":
                dumpster_id = self._parse_entity_id(parts, 2)
                db.delete_dumpster(dumpster_id, cascade_trips=cascade)
                self._send_json(HTTPStatus.OK, {"deleted": dumpster_id})
            elif len(parts) == 3 and parts[0] == "api" and parts[1] == "trucks":
                truck_id = self._parse_entity_id(parts, 2)
                db.delete_truck(truck_id, cascade_trips=cascade)
                self._send_json(HTTPStatus.OK, {"deleted": truck_id})
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})
        except sqlite3.IntegrityError:
            self._send_json(HTTPStatus.CONFLICT, {"error": "Cannot delete record with active trip references."})
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except sqlite3.Error as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})


def run_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> None:
    """Initialize SQLite DB and serve the local web console indefinitely."""
    db.init_db()
    server = ThreadingHTTPServer((host, port), MunicipalRequestHandler)
    print(f"Municipal Waste Tracker hosted at http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
