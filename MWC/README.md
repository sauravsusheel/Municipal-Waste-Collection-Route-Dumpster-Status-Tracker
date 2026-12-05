# Municipal Waste Collection Route & Dumpster Status Tracker

Desktop and locally hosted civic dashboard built with Python (`tkinter` / `ttk`), `sqlite3`, and a built-in HTTP web console.

## Features
- **SQLite Relational Schema** (`municipal_waste.db` auto-created & seeded on first run):
  - `dumpsters`, `trucks`, and `trips` with `PRAGMA foreign_keys = ON;`
- **Desktop GUI (`main.py`)**:
  - Live KPI summary cards (Total Dumpsters, Critical Dumpsters `>= 80%`, Active Trucks, Total Waste Collected)
  - Synchronized `0–100%` `Scale` + `Spinbox` fill-level controls with live Green/Amber/Red indicators
  - Multi-column sortable `ttk.Treeview` ("Municipal Collection Roster") with critical (`>= 80%`) and completed row highlighting
  - Full CRUD for Trips, Dumpsters, and Trucks/Drivers + one-click **Mark Dumpster Cleared** + Ward Analytics chart
- **Hosted Web Console (`server.py` + `web_dashboard.html`)**:
  - Standard-library `ThreadingHTTPServer` on `http://127.0.0.1:8000` backed by the same SQLite database

## Running Locally
- **Desktop GUI**:
  ```bash
  python main.py
  ```
- **Local Web Console**:
  ```bash
  python server.py
  ```
  Then open `http://127.0.0.1:8000`.
