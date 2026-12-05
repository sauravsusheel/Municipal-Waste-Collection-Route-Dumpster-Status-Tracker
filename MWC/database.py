"""Database layer for Municipal Waste Collection Route & Dumpster Status Tracker.

Handles SQLite connection management with strict foreign key enforcement,
exact schema creation, realistic Bengaluru/Devanahalli seed data, and
transactional CRUD operations across dumpsters, trucks, and trips.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date
from typing import Any, Iterator

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "municipal_waste.db")

PRESET_WARDS: tuple[str, ...] = (
    "Ward 01 - Devanahalli North",
    "Ward 02 - Bidalapura",
    "Ward 03 - Sarjapur East",
    "Ward 04 - Sadahalli",
    "Ward 05 - Vijayapura",
)

TRIP_STATUSES: tuple[str, ...] = (
    "Scheduled",
    "In Progress",
    "Completed",
    "Overdue",
)


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    """Create a SQLite connection with Row factory and foreign keys enabled."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: str = DB_PATH) -> Iterator[sqlite3.Connection]:
    """Context manager that commits/rolls back and reliably closes connections."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str = DB_PATH) -> None:
    """Initialize required tables and populate realistic seed data if empty."""
    with db_session(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS dumpsters (
                dumpster_id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT NOT NULL,
                ward_no TEXT NOT NULL,
                capacity_kg REAL NOT NULL,
                current_fill_pct INTEGER NOT NULL CHECK(current_fill_pct BETWEEN 0 AND 100),
                last_cleared TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS trucks (
                truck_id INTEGER PRIMARY KEY AUTOINCREMENT,
                plate_no TEXT UNIQUE NOT NULL,
                driver_name TEXT NOT NULL,
                phone TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS trips (
                trip_id INTEGER PRIMARY KEY AUTOINCREMENT,
                truck_id INTEGER NOT NULL,
                dumpster_id INTEGER NOT NULL,
                trip_date TEXT NOT NULL,
                waste_weight_collected REAL NOT NULL,
                status TEXT NOT NULL,
                FOREIGN KEY (truck_id) REFERENCES trucks(truck_id),
                FOREIGN KEY (dumpster_id) REFERENCES dumpsters(dumpster_id)
            );
            """
        )
        _seed_initial_data(conn)


def _seed_initial_data(conn: sqlite3.Connection) -> None:
    """Populate realistic Bengaluru & Devanahalli municipal seed records once."""
    dumpster_count = conn.execute("SELECT COUNT(*) FROM dumpsters").fetchone()[0]
    truck_count = conn.execute("SELECT COUNT(*) FROM trucks").fetchone()[0]
    trip_count = conn.execute("SELECT COUNT(*) FROM trips").fetchone()[0]

    if dumpster_count > 0 or truck_count > 0 or trip_count > 0:
        return

    seed_dumpsters = [
        ("Devanahalli Bus Stand Market", "Ward 01 - Devanahalli North", 500.0, 92, "2026-12-01"),
        ("Bidalapura Circle Junction", "Ward 02 - Bidalapura", 400.0, 68, "2026-12-03"),
        ("Sarjapur Main Vegetable Market", "Ward 03 - Sarjapur East", 600.0, 86, "2026-11-30"),
        ("Sadahalli Toll Plaza Gate", "Ward 04 - Sadahalli", 450.0, 34, "2026-12-04"),
        ("Vijayapura Old Town Bazaar", "Ward 05 - Vijayapura", 550.0, 95, "2026-11-29"),
        ("Devanahalli Fort Civic Center", "Ward 01 - Devanahalli North", 350.0, 18, "2026-12-05"),
        ("Bidalapura Primary School Rd", "Ward 02 - Bidalapura", 300.0, 55, "2026-12-02"),
        ("Sadahalli Airport Link East", "Ward 04 - Sadahalli", 750.0, 81, "2026-12-01"),
    ]
    conn.executemany(
        """
        INSERT INTO dumpsters (location, ward_no, capacity_kg, current_fill_pct, last_cleared)
        VALUES (?, ?, ?, ?, ?)
        """,
        seed_dumpsters,
    )

    seed_trucks = [
        ("KA-43-G-1042", "Ramesh Gowda", "9845011223"),
        ("KA-01-G-4821", "Manjunath Naik", "9900123456"),
        ("KA-50-G-2298", "Suresh Babu", "9880234567"),
        ("KA-05-G-7734", "Prakash Hegde", "9741345678"),
        ("KA-43-G-3190", "Venkatesh Murthy", "9611456789"),
    ]
    conn.executemany(
        """
        INSERT INTO trucks (plate_no, driver_name, phone)
        VALUES (?, ?, ?)
        """,
        seed_trucks,
    )

    seed_trips = [
        (1, 1, "2026-12-05", 0.0, "Overdue"),
        (2, 2, "2026-12-05", 145.0, "In Progress"),
        (3, 3, "2026-12-05", 0.0, "Scheduled"),
        (4, 4, "2026-12-04", 312.5, "Completed"),
        (5, 5, "2026-12-05", 0.0, "Overdue"),
        (1, 6, "2026-12-05", 295.0, "Completed"),
        (2, 7, "2026-12-06", 0.0, "Scheduled"),
        (3, 8, "2026-12-05", 180.0, "In Progress"),
        (4, 3, "2026-11-30", 485.0, "Completed"),
    ]
    conn.executemany(
        """
        INSERT INTO trips (truck_id, dumpster_id, trip_date, waste_weight_collected, status)
        VALUES (?, ?, ?, ?, ?)
        """,
        seed_trips,
    )


def get_kpi_summary(db_path: str = DB_PATH) -> dict[str, Any]:
    """Return live dashboard KPI counters."""
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM dumpsters) AS total_dumpsters,
                (SELECT COUNT(*) FROM dumpsters WHERE current_fill_pct >= 80) AS critical_dumpsters,
                (SELECT COUNT(*) FROM trucks) AS active_trucks,
                (SELECT COALESCE(SUM(waste_weight_collected), 0.0) FROM trips) AS total_waste_collected
            """
        ).fetchone()
    return dict(row)


def get_all_wards(db_path: str = DB_PATH) -> list[str]:
    """Return sorted unique list of preset and database wards."""
    with db_session(db_path) as conn:
        rows = conn.execute("SELECT DISTINCT ward_no FROM dumpsters ORDER BY ward_no").fetchall()
    wards = list(PRESET_WARDS)
    seen = set(wards)
    for row in rows:
        ward = row["ward_no"]
        if ward and ward not in seen:
            wards.append(ward)
            seen.add(ward)
    return sorted(wards)


def get_ward_analytics(db_path: str = DB_PATH) -> list[dict[str, Any]]:
    """Aggregate dumpster fill and waste collection statistics grouped by ward."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                d.ward_no AS ward_no,
                COUNT(DISTINCT d.dumpster_id) AS dumpster_count,
                ROUND(AVG(d.current_fill_pct), 1) AS avg_fill_pct,
                SUM(CASE WHEN d.current_fill_pct >= 80 THEN 1 ELSE 0 END) AS critical_count,
                ROUND(SUM(d.capacity_kg), 1) AS total_capacity_kg,
                COALESCE(
                    (
                        SELECT COUNT(*)
                        FROM trips t2
                        JOIN dumpsters d2 ON d2.dumpster_id = t2.dumpster_id
                        WHERE d2.ward_no = d.ward_no
                    ),
                    0
                ) AS trip_count,
                COALESCE(
                    (
                        SELECT ROUND(SUM(t3.waste_weight_collected), 1)
                        FROM trips t3
                        JOIN dumpsters d3 ON d3.dumpster_id = t3.dumpster_id
                        WHERE d3.ward_no = d.ward_no
                    ),
                    0.0
                ) AS total_collected_kg
            FROM dumpsters d
            GROUP BY d.ward_no
            ORDER BY d.ward_no
            """
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Dumpsters CRUD
# ---------------------------------------------------------------------------

def get_all_dumpsters(db_path: str = DB_PATH) -> list[dict[str, Any]]:
    """Fetch all dumpsters ordered by ID."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT dumpster_id, location, ward_no, capacity_kg, current_fill_pct, last_cleared
            FROM dumpsters
            ORDER BY dumpster_id ASC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def get_dumpster_by_id(dumpster_id: int, db_path: str = DB_PATH) -> dict[str, Any] | None:
    """Fetch a single dumpster record by primary key."""
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT dumpster_id, location, ward_no, capacity_kg, current_fill_pct, last_cleared
            FROM dumpsters
            WHERE dumpster_id = ?
            """,
            (dumpster_id,),
        ).fetchone()
    return dict(row) if row else None


def add_dumpster(
    location: str,
    ward_no: str,
    capacity_kg: float,
    current_fill_pct: int,
    last_cleared: str,
    db_path: str = DB_PATH,
) -> int:
    """Insert a new dumpster and return its generated dumpster_id."""
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO dumpsters (location, ward_no, capacity_kg, current_fill_pct, last_cleared)
            VALUES (?, ?, ?, ?, ?)
            """,
            (location.strip(), ward_no.strip(), float(capacity_kg), int(current_fill_pct), last_cleared.strip()),
        )
        return int(cur.lastrowid)


def update_dumpster(
    dumpster_id: int,
    location: str,
    ward_no: str,
    capacity_kg: float,
    current_fill_pct: int,
    last_cleared: str,
    db_path: str = DB_PATH,
) -> None:
    """Update all editable attributes of an existing dumpster."""
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE dumpsters
            SET location = ?, ward_no = ?, capacity_kg = ?, current_fill_pct = ?, last_cleared = ?
            WHERE dumpster_id = ?
            """,
            (
                location.strip(),
                ward_no.strip(),
                float(capacity_kg),
                int(current_fill_pct),
                last_cleared.strip(),
                int(dumpster_id),
            ),
        )


def update_dumpster_fill(dumpster_id: int, current_fill_pct: int, db_path: str = DB_PATH) -> None:
    """Update only the fill percentage for a dumpster."""
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE dumpsters SET current_fill_pct = ? WHERE dumpster_id = ?",
            (int(current_fill_pct), int(dumpster_id)),
        )


def count_trips_for_dumpster(dumpster_id: int, db_path: str = DB_PATH) -> int:
    """Return number of trips referencing the given dumpster."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM trips WHERE dumpster_id = ?",
            (int(dumpster_id),),
        ).fetchone()
    return int(row["cnt"])


def delete_dumpster(dumpster_id: int, cascade_trips: bool = False, db_path: str = DB_PATH) -> None:
    """Delete a dumpster; optionally delete linked trips first inside one transaction."""
    with db_session(db_path) as conn:
        if cascade_trips:
            conn.execute("DELETE FROM trips WHERE dumpster_id = ?", (int(dumpster_id),))
        conn.execute("DELETE FROM dumpsters WHERE dumpster_id = ?", (int(dumpster_id),))


# ---------------------------------------------------------------------------
# Trucks CRUD
# ---------------------------------------------------------------------------

def get_all_trucks(db_path: str = DB_PATH) -> list[dict[str, Any]]:
    """Fetch all trucks with trip counts and total waste hauled."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                tr.truck_id,
                tr.plate_no,
                tr.driver_name,
                tr.phone,
                COUNT(tp.trip_id) AS trip_count,
                COALESCE(ROUND(SUM(tp.waste_weight_collected), 1), 0.0) AS total_hauled_kg
            FROM trucks tr
            LEFT JOIN trips tp ON tp.truck_id = tr.truck_id
            GROUP BY tr.truck_id
            ORDER BY tr.truck_id ASC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def get_truck_by_id(truck_id: int, db_path: str = DB_PATH) -> dict[str, Any] | None:
    """Fetch a single truck record by primary key."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT truck_id, plate_no, driver_name, phone FROM trucks WHERE truck_id = ?",
            (int(truck_id),),
        ).fetchone()
    return dict(row) if row else None


def add_truck(plate_no: str, driver_name: str, phone: str, db_path: str = DB_PATH) -> int:
    """Register a new municipal truck and return its truck_id."""
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO trucks (plate_no, driver_name, phone) VALUES (?, ?, ?)",
            (plate_no.strip().upper(), driver_name.strip(), phone.strip()),
        )
        return int(cur.lastrowid)


def update_truck(truck_id: int, plate_no: str, driver_name: str, phone: str, db_path: str = DB_PATH) -> None:
    """Update truck registration and driver contact details."""
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE trucks
            SET plate_no = ?, driver_name = ?, phone = ?
            WHERE truck_id = ?
            """,
            (plate_no.strip().upper(), driver_name.strip(), phone.strip(), int(truck_id)),
        )


def count_trips_for_truck(truck_id: int, db_path: str = DB_PATH) -> int:
    """Return number of trips assigned to the given truck."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM trips WHERE truck_id = ?",
            (int(truck_id),),
        ).fetchone()
    return int(row["cnt"])


def delete_truck(truck_id: int, cascade_trips: bool = False, db_path: str = DB_PATH) -> None:
    """Delete a truck; optionally delete linked trips first inside one transaction."""
    with db_session(db_path) as conn:
        if cascade_trips:
            conn.execute("DELETE FROM trips WHERE truck_id = ?", (int(truck_id),))
        conn.execute("DELETE FROM trucks WHERE truck_id = ?", (int(truck_id),))


# ---------------------------------------------------------------------------
# Trips & Roster Queries
# ---------------------------------------------------------------------------

def get_collection_roster(
    search_text: str = "",
    ward_filter: str = "All Wards",
    driver_filter: str = "All Drivers",
    status_filter: str = "All Statuses",
    db_path: str = DB_PATH,
) -> list[dict[str, Any]]:
    """Return joined trip + dumpster + truck rows matching optional filters."""
    query = """
        SELECT
            tp.trip_id,
            tp.truck_id,
            tp.dumpster_id,
            d.ward_no,
            d.location,
            d.current_fill_pct,
            d.capacity_kg,
            tr.plate_no,
            tr.driver_name,
            tr.phone,
            tp.trip_date,
            tp.waste_weight_collected,
            tp.status,
            d.last_cleared
        FROM trips tp
        JOIN dumpsters d ON d.dumpster_id = tp.dumpster_id
        JOIN trucks tr ON tr.truck_id = tp.truck_id
        WHERE 1 = 1
    """
    params: list[Any] = []

    if ward_filter and ward_filter != "All Wards":
        query += " AND d.ward_no = ?"
        params.append(ward_filter)

    if driver_filter and driver_filter != "All Drivers":
        query += " AND tr.driver_name = ?"
        params.append(driver_filter)

    if status_filter and status_filter != "All Statuses":
        query += " AND tp.status = ?"
        params.append(status_filter)

    if search_text.strip():
        like = f"%{search_text.strip()}%"
        query += """
            AND (
                CAST(tp.trip_id AS TEXT) LIKE ?
                OR d.ward_no LIKE ?
                OR d.location LIKE ?
                OR tr.plate_no LIKE ?
                OR tr.driver_name LIKE ?
                OR tp.status LIKE ?
                OR tp.trip_date LIKE ?
            )
        """
        params.extend([like] * 7)

    query += " ORDER BY tp.trip_id DESC"

    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_trip_by_id(trip_id: int, db_path: str = DB_PATH) -> dict[str, Any] | None:
    """Fetch a single trip joined with dumpster and truck metadata."""
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                tp.trip_id,
                tp.truck_id,
                tp.dumpster_id,
                tp.trip_date,
                tp.waste_weight_collected,
                tp.status,
                d.location,
                d.ward_no,
                d.capacity_kg,
                d.current_fill_pct,
                d.last_cleared,
                tr.plate_no,
                tr.driver_name,
                tr.phone
            FROM trips tp
            JOIN dumpsters d ON d.dumpster_id = tp.dumpster_id
            JOIN trucks tr ON tr.truck_id = tp.truck_id
            WHERE tp.trip_id = ?
            """,
            (int(trip_id),),
        ).fetchone()
    return dict(row) if row else None


def add_trip(
    truck_id: int,
    dumpster_id: int,
    trip_date: str,
    waste_weight_collected: float,
    status: str,
    db_path: str = DB_PATH,
) -> int:
    """Create a new collection trip and return its generated trip_id."""
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO trips (truck_id, dumpster_id, trip_date, waste_weight_collected, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (int(truck_id), int(dumpster_id), trip_date.strip(), float(waste_weight_collected), status.strip()),
        )
        return int(cur.lastrowid)


def update_trip(
    trip_id: int,
    truck_id: int,
    dumpster_id: int,
    trip_date: str,
    waste_weight_collected: float,
    status: str,
    db_path: str = DB_PATH,
) -> None:
    """Update an existing collection trip."""
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE trips
            SET truck_id = ?, dumpster_id = ?, trip_date = ?, waste_weight_collected = ?, status = ?
            WHERE trip_id = ?
            """,
            (
                int(truck_id),
                int(dumpster_id),
                trip_date.strip(),
                float(waste_weight_collected),
                status.strip(),
                int(trip_id),
            ),
        )


def delete_trip(trip_id: int, db_path: str = DB_PATH) -> None:
    """Delete a trip record by trip_id."""
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM trips WHERE trip_id = ?", (int(trip_id),))


def mark_dumpster_cleared(
    dumpster_id: int,
    trip_id: int | None = None,
    truck_id: int | None = None,
    collected_weight: float | None = None,
    cleared_date: str | None = None,
    db_path: str = DB_PATH,
) -> dict[str, Any]:
    """Atomically reset dumpster fill to 0%, update last_cleared, and complete/log trip."""
    effective_date = cleared_date or date.today().isoformat()

    with db_session(db_path) as conn:
        dumpster = conn.execute(
            "SELECT dumpster_id, capacity_kg, current_fill_pct FROM dumpsters WHERE dumpster_id = ?",
            (int(dumpster_id),),
        ).fetchone()
        if dumpster is None:
            raise ValueError(f"Dumpster ID {dumpster_id} does not exist.")

        estimated_weight = round(float(dumpster["capacity_kg"]) * (int(dumpster["current_fill_pct"]) / 100.0), 1)
        weight_to_log = (
            round(float(collected_weight), 1)
            if collected_weight is not None and float(collected_weight) > 0
            else estimated_weight
        )

        conn.execute(
            """
            UPDATE dumpsters
            SET current_fill_pct = 0, last_cleared = ?
            WHERE dumpster_id = ?
            """,
            (effective_date, int(dumpster_id)),
        )

        resolved_trip_id = trip_id
        if trip_id is not None:
            existing_trip = conn.execute(
                "SELECT trip_id, waste_weight_collected FROM trips WHERE trip_id = ?",
                (int(trip_id),),
            ).fetchone()
            if existing_trip is not None:
                final_weight = (
                    weight_to_log
                    if weight_to_log > 0
                    else float(existing_trip["waste_weight_collected"])
                )
                conn.execute(
                    """
                    UPDATE trips
                    SET status = 'Completed',
                        trip_date = ?,
                        waste_weight_collected = ?
                    WHERE trip_id = ?
                    """,
                    (effective_date, final_weight, int(trip_id)),
                )
                weight_to_log = final_weight
            else:
                resolved_trip_id = None

        if resolved_trip_id is None and truck_id is not None:
            cur = conn.execute(
                """
                INSERT INTO trips (truck_id, dumpster_id, trip_date, waste_weight_collected, status)
                VALUES (?, ?, ?, ?, 'Completed')
                """,
                (int(truck_id), int(dumpster_id), effective_date, weight_to_log),
            )
            resolved_trip_id = int(cur.lastrowid)

    return {
        "dumpster_id": int(dumpster_id),
        "trip_id": resolved_trip_id,
        "cleared_date": effective_date,
        "weight_logged": weight_to_log,
    }
