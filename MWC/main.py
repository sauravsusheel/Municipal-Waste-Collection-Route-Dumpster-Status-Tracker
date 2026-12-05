"""Main application for Municipal Waste Collection Route & Dumpster Status Tracker.

Domain: Civic & Municipal Services
Provides a modern dark/civic-slate dashboard built with tkinter/ttk and SQLite.
"""

from __future__ import annotations

import re
import sqlite3
import tkinter as tk
from datetime import date, datetime
from tkinter import messagebox, ttk
from typing import Any

import database as db
from ui_components import (
    COLORS,
    FONT_FAMILY,
    FillLevelControl,
    KPICard,
    SortableTreeview,
    apply_civic_theme,
    get_roster_row_tag,
)


class MunicipalWasteTrackerApp:
    """Primary desktop application controller and civic dashboard UI."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Municipal Waste Collection Route & Dumpster Status Tracker")
        self.root.geometry("1380x840")
        self.root.minsize(1160, 720)

        apply_civic_theme(self.root)
        db.init_db()

        # In-memory lookup lists for Combobox mapping
        self._dumpsters_cache: list[dict[str, Any]] = []
        self._trucks_cache: list[dict[str, Any]] = []
        self._selected_trip_id: int | None = None
        self._selected_dumpster_id: int | None = None
        self._selected_truck_id: int | None = None

        self._build_ui()
        self.refresh_all_data()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.root.rowconfigure(2, weight=1)
        self.root.columnconfigure(0, weight=1)

        self._build_header()
        self._build_kpi_strip()
        self._build_main_workspace()

    def _build_header(self) -> None:
        header = ttk.Frame(self.root, style="Header.TFrame", padding=(18, 12))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        left = ttk.Frame(header, style="Header.TFrame")
        left.grid(row=0, column=0, sticky="w")

        ttk.Label(
            left,
            text="Municipal Waste Collection Route & Dumpster Status Tracker",
            style="HeaderTitle.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            left,
            text="Domain: Civic & Municipal Services  •  Bengaluru & Devanahalli Solid Waste Operations",
            style="HeaderSub.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        right = ttk.Frame(header, style="Header.TFrame")
        right.grid(row=0, column=1, sticky="e")

        ttk.Button(
            right,
            text="Refresh Data",
            style="Secondary.TButton",
            command=self.refresh_all_data,
        ).pack(side="left")

    def _build_kpi_strip(self) -> None:
        strip = ttk.Frame(self.root, style="TFrame", padding=(16, 12, 16, 6))
        strip.grid(row=1, column=0, sticky="ew")
        for col in range(4):
            strip.columnconfigure(col, weight=1, uniform="kpi")

        self.kpi_total_dumpsters = KPICard(
            strip,
            title="Total Dumpsters",
            subtitle="Monitored civic bins",
            accent_color=COLORS["accent_blue"],
        )
        self.kpi_total_dumpsters.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.kpi_critical_dumpsters = KPICard(
            strip,
            title="Critical Dumpsters (≥80%)",
            subtitle="High-fill alert queue",
            accent_color=COLORS["accent_red"],
        )
        self.kpi_critical_dumpsters.grid(row=0, column=1, sticky="ew", padx=8)

        self.kpi_active_trucks = KPICard(
            strip,
            title="Active Trucks",
            subtitle="Assigned fleet & drivers",
            accent_color=COLORS["accent_amber"],
        )
        self.kpi_active_trucks.grid(row=0, column=2, sticky="ew", padx=8)

        self.kpi_total_waste = KPICard(
            strip,
            title="Total Waste Collected",
            subtitle="Cumulative logged tonnage",
            accent_color=COLORS["accent_green"],
        )
        self.kpi_total_waste.grid(row=0, column=3, sticky="ew", padx=(8, 0))

    def _build_main_workspace(self) -> None:
        container = ttk.Frame(self.root, style="TFrame", padding=(16, 6, 16, 14))
        container.grid(row=2, column=0, sticky="nsew")
        container.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)

        paned = ttk.PanedWindow(container, orient="horizontal")
        paned.grid(row=0, column=0, sticky="nsew")

        # Left Control Panel
        left_shell = tk.Frame(
            paned,
            bg=COLORS["bg_surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            width=430,
        )
        left_shell.pack_propagate(False)
        paned.add(left_shell, weight=0)

        self.left_notebook = ttk.Notebook(left_shell)
        self.left_notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self._build_dispatch_tab()
        self._build_dumpster_tab()
        self._build_truck_tab()

        # Right Roster & Analytics Panel
        right_shell = tk.Frame(
            paned,
            bg=COLORS["bg_surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        paned.add(right_shell, weight=1)

        self.right_notebook = ttk.Notebook(right_shell)
        self.right_notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self._build_roster_tab()
        self._build_dumpsters_table_tab()
        self._build_fleet_table_tab()
        self._build_analytics_tab()

    # ------------------------------------------------------------------
    # Left Tabs: Dispatch, Dumpsters, Trucks
    # ------------------------------------------------------------------

    def _build_dispatch_tab(self) -> None:
        tab = ttk.Frame(self.left_notebook, style="Surface.TFrame", padding=10)
        self.left_notebook.add(tab, text="Route Dispatch")
        tab.columnconfigure(1, weight=1)

        self.dispatch_mode_lbl = tk.Label(
            tab,
            text="MODE: NEW COLLECTION TRIP",
            bg="#1E3A8A",
            fg="#DBEAFE",
            font=(FONT_FAMILY, 8, "bold"),
            padx=8,
            pady=4,
            anchor="w",
        )
        self.dispatch_mode_lbl.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        # Dumpster Selector
        ttk.Label(tab, text="Dumpster Selector:").grid(row=1, column=0, sticky="w", pady=4, padx=(0, 8))
        self.trip_dumpster_var = tk.StringVar()
        self.trip_dumpster_cb = ttk.Combobox(tab, textvariable=self.trip_dumpster_var, state="readonly")
        self.trip_dumpster_cb.grid(row=1, column=1, sticky="ew", pady=4)
        self.trip_dumpster_cb.bind("<<ComboboxSelected>>", self._on_trip_dumpster_selected)

        # Zone / Ward Selector
        ttk.Label(tab, text="Zone / Ward:").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 8))
        self.trip_ward_var = tk.StringVar()
        self.trip_ward_cb = ttk.Combobox(tab, textvariable=self.trip_ward_var, state="readonly")
        self.trip_ward_cb.grid(row=2, column=1, sticky="ew", pady=4)

        # Driver Name Selector (synced with trucks table)
        ttk.Label(tab, text="Driver Name:").grid(row=3, column=0, sticky="w", pady=4, padx=(0, 8))
        self.trip_driver_var = tk.StringVar()
        self.trip_driver_cb = ttk.Combobox(tab, textvariable=self.trip_driver_var, state="readonly")
        self.trip_driver_cb.grid(row=3, column=1, sticky="ew", pady=4)
        self.trip_driver_cb.bind("<<ComboboxSelected>>", self._on_trip_driver_selected)

        # Truck Plate & Driver Phone (auto-filled Entry widgets)
        ttk.Label(tab, text="Truck Plate No:").grid(row=4, column=0, sticky="w", pady=4, padx=(0, 8))
        self.trip_plate_var = tk.StringVar()
        self.trip_plate_entry = ttk.Entry(tab, textvariable=self.trip_plate_var, state="readonly")
        self.trip_plate_entry.grid(row=4, column=1, sticky="ew", pady=4)

        ttk.Label(tab, text="Driver Phone:").grid(row=5, column=0, sticky="w", pady=4, padx=(0, 8))
        self.trip_phone_var = tk.StringVar()
        self.trip_phone_entry = ttk.Entry(tab, textvariable=self.trip_phone_var, state="readonly")
        self.trip_phone_entry.grid(row=5, column=1, sticky="ew", pady=4)

        # Trip Date & Weight Collected
        ttk.Label(tab, text="Trip Date (YYYY-MM-DD):").grid(row=6, column=0, sticky="w", pady=4, padx=(0, 8))
        self.trip_date_var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(tab, textvariable=self.trip_date_var).grid(row=6, column=1, sticky="ew", pady=4)

        ttk.Label(tab, text="Weight Collected (kg):").grid(row=7, column=0, sticky="w", pady=4, padx=(0, 8))
        self.trip_weight_var = tk.StringVar(value="0.0")
        ttk.Entry(tab, textvariable=self.trip_weight_var).grid(row=7, column=1, sticky="ew", pady=4)

        # Trip Status Selector
        ttk.Label(tab, text="Trip Status:").grid(row=8, column=0, sticky="w", pady=4, padx=(0, 8))
        self.trip_status_var = tk.StringVar(value=db.TRIP_STATUSES[0])
        self.trip_status_cb = ttk.Combobox(
            tab,
            textvariable=self.trip_status_var,
            values=list(db.TRIP_STATUSES),
            state="readonly",
        )
        self.trip_status_cb.grid(row=8, column=1, sticky="ew", pady=4)

        # Synchronized Scale + Spinbox for Dumpster Fill Level (0-100%)
        fill_box = ttk.LabelFrame(tab, text="Selected Dumpster Fill Level (0% – 100%)", style="Card.TLabelframe", padding=8)
        fill_box.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(10, 8))
        fill_box.columnconfigure(0, weight=1)

        self.dispatch_fill_ctrl = FillLevelControl(fill_box, initial_value=0)
        self.dispatch_fill_ctrl.grid(row=0, column=0, sticky="ew")

        ttk.Button(
            fill_box,
            text="Save Fill % Update",
            style="Secondary.TButton",
            command=self._handle_quick_fill_update,
        ).grid(row=1, column=0, sticky="ew", pady=(8, 0))

        # Primary Trip Actions
        btn_grid = ttk.Frame(tab, style="Surface.TFrame")
        btn_grid.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        btn_grid.columnconfigure(0, weight=1)
        btn_grid.columnconfigure(1, weight=1)

        ttk.Button(btn_grid, text="Schedule / Add Trip", style="Primary.TButton", command=self._handle_add_trip).grid(
            row=0, column=0, sticky="ew", padx=(0, 4), pady=3
        )
        ttk.Button(btn_grid, text="Update Selected Trip", style="Secondary.TButton", command=self._handle_update_trip).grid(
            row=0, column=1, sticky="ew", padx=(4, 0), pady=3
        )
        ttk.Button(
            btn_grid,
            text="✓ Mark Dumpster Cleared",
            style="Success.TButton",
            command=self._handle_mark_cleared_from_dispatch,
        ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=4)
        ttk.Button(btn_grid, text="Delete Trip", style="Danger.TButton", command=self._handle_delete_trip).grid(
            row=2, column=0, sticky="ew", padx=(0, 4), pady=3
        )
        ttk.Button(btn_grid, text="Clear Form", style="Secondary.TButton", command=self._reset_dispatch_form).grid(
            row=2, column=1, sticky="ew", padx=(4, 0), pady=3
        )

    def _build_dumpster_tab(self) -> None:
        tab = ttk.Frame(self.left_notebook, style="Surface.TFrame", padding=10)
        self.left_notebook.add(tab, text="Dumpsters")
        tab.columnconfigure(1, weight=1)

        self.dumpster_mode_lbl = tk.Label(
            tab,
            text="MODE: ADD NEW DUMPSTER",
            bg="#065F46",
            fg="#D1FAE5",
            font=(FONT_FAMILY, 8, "bold"),
            padx=8,
            pady=4,
            anchor="w",
        )
        self.dumpster_mode_lbl.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        ttk.Label(tab, text="Dumpster Location:").grid(row=1, column=0, sticky="w", pady=5, padx=(0, 8))
        self.d_location_var = tk.StringVar()
        ttk.Entry(tab, textvariable=self.d_location_var).grid(row=1, column=1, sticky="ew", pady=5)

        ttk.Label(tab, text="Zone / Ward:").grid(row=2, column=0, sticky="w", pady=5, padx=(0, 8))
        self.d_ward_var = tk.StringVar(value=db.PRESET_WARDS[0])
        self.d_ward_cb = ttk.Combobox(tab, textvariable=self.d_ward_var, state="normal")
        self.d_ward_cb.grid(row=2, column=1, sticky="ew", pady=5)

        ttk.Label(tab, text="Capacity (kg):").grid(row=3, column=0, sticky="w", pady=5, padx=(0, 8))
        self.d_capacity_var = tk.StringVar(value="500.0")
        ttk.Entry(tab, textvariable=self.d_capacity_var).grid(row=3, column=1, sticky="ew", pady=5)

        ttk.Label(tab, text="Last Cleared Date:").grid(row=4, column=0, sticky="w", pady=5, padx=(0, 8))
        self.d_last_cleared_var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(tab, textvariable=self.d_last_cleared_var).grid(row=4, column=1, sticky="ew", pady=5)

        fill_frame = ttk.LabelFrame(tab, text="Dumpster Fill Level (0% – 100%)", style="Card.TLabelframe", padding=8)
        fill_frame.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(10, 10))
        fill_frame.columnconfigure(0, weight=1)

        self.dumpster_fill_ctrl = FillLevelControl(fill_frame, initial_value=0)
        self.dumpster_fill_ctrl.grid(row=0, column=0, sticky="ew")

        btns = ttk.Frame(tab, style="Surface.TFrame")
        btns.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        btns.columnconfigure(0, weight=1)
        btns.columnconfigure(1, weight=1)

        ttk.Button(btns, text="Add Dumpster", style="Primary.TButton", command=self._handle_add_dumpster).grid(
            row=0, column=0, sticky="ew", padx=(0, 4), pady=3
        )
        ttk.Button(btns, text="Update Dumpster", style="Secondary.TButton", command=self._handle_update_dumpster).grid(
            row=0, column=1, sticky="ew", padx=(4, 0), pady=3
        )
        ttk.Button(
            btns,
            text="✓ Mark Selected Cleared",
            style="Success.TButton",
            command=self._handle_mark_cleared_from_dumpster_tab,
        ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=4)
        ttk.Button(btns, text="Delete Dumpster", style="Danger.TButton", command=self._handle_delete_dumpster).grid(
            row=2, column=0, sticky="ew", padx=(0, 4), pady=3
        )
        ttk.Button(btns, text="Clear Form", style="Secondary.TButton", command=self._reset_dumpster_form).grid(
            row=2, column=1, sticky="ew", padx=(4, 0), pady=3
        )

    def _build_truck_tab(self) -> None:
        tab = ttk.Frame(self.left_notebook, style="Surface.TFrame", padding=10)
        self.left_notebook.add(tab, text="Trucks & Fleet")
        tab.columnconfigure(1, weight=1)

        self.truck_mode_lbl = tk.Label(
            tab,
            text="MODE: REGISTER NEW TRUCK / DRIVER",
            bg="#78350F",
            fg="#FEF3C7",
            font=(FONT_FAMILY, 8, "bold"),
            padx=8,
            pady=4,
            anchor="w",
        )
        self.truck_mode_lbl.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        ttk.Label(tab, text="Truck Plate No:").grid(row=1, column=0, sticky="w", pady=6, padx=(0, 8))
        self.t_plate_var = tk.StringVar()
        ttk.Entry(tab, textvariable=self.t_plate_var).grid(row=1, column=1, sticky="ew", pady=6)

        ttk.Label(tab, text="Driver Name:").grid(row=2, column=0, sticky="w", pady=6, padx=(0, 8))
        self.t_driver_var = tk.StringVar()
        ttk.Entry(tab, textvariable=self.t_driver_var).grid(row=2, column=1, sticky="ew", pady=6)

        ttk.Label(tab, text="Driver Phone:").grid(row=3, column=0, sticky="w", pady=6, padx=(0, 8))
        self.t_phone_var = tk.StringVar()
        ttk.Entry(tab, textvariable=self.t_phone_var).grid(row=3, column=1, sticky="ew", pady=6)

        ttk.Label(
            tab,
            text="Tip: Plate numbers must be unique (e.g., KA-01-G-4821).\nPhone must be a 10-digit Indian mobile number.",
            style="Muted.TLabel",
            justify="left",
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 12))

        btns = ttk.Frame(tab, style="Surface.TFrame")
        btns.grid(row=5, column=0, columnspan=2, sticky="ew")
        btns.columnconfigure(0, weight=1)
        btns.columnconfigure(1, weight=1)

        ttk.Button(btns, text="Register Truck", style="Primary.TButton", command=self._handle_add_truck).grid(
            row=0, column=0, sticky="ew", padx=(0, 4), pady=3
        )
        ttk.Button(btns, text="Update Truck", style="Secondary.TButton", command=self._handle_update_truck).grid(
            row=0, column=1, sticky="ew", padx=(4, 0), pady=3
        )
        ttk.Button(btns, text="Delete Truck", style="Danger.TButton", command=self._handle_delete_truck).grid(
            row=1, column=0, sticky="ew", padx=(0, 4), pady=3
        )
        ttk.Button(btns, text="Clear Form", style="Secondary.TButton", command=self._reset_truck_form).grid(
            row=1, column=1, sticky="ew", padx=(4, 0), pady=3
        )

    # ------------------------------------------------------------------
    # Right Tabs: Roster, Dumpsters Table, Fleet Table, Ward Analytics
    # ------------------------------------------------------------------

    def _build_roster_tab(self) -> None:
        tab = ttk.Frame(self.right_notebook, style="Surface.TFrame", padding=10)
        self.right_notebook.add(tab, text="Municipal Collection Roster")
        tab.rowconfigure(1, weight=1)
        tab.columnconfigure(0, weight=1)

        # Search & Filter Bar
        filter_bar = ttk.Frame(tab, style="Surface.TFrame")
        filter_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        filter_bar.columnconfigure(1, weight=1)

        ttk.Label(filter_bar, text="Search:").grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(filter_bar, textvariable=self.search_var)
        search_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10))
        search_entry.bind("<KeyRelease>", lambda _e: self.refresh_roster_table())

        ttk.Label(filter_bar, text="Ward:").grid(row=0, column=2, sticky="w", padx=(0, 4))
        self.filter_ward_var = tk.StringVar(value="All Wards")
        self.filter_ward_cb = ttk.Combobox(filter_bar, textvariable=self.filter_ward_var, state="readonly", width=22)
        self.filter_ward_cb.grid(row=0, column=3, padx=(0, 10))
        self.filter_ward_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_roster_table())

        ttk.Label(filter_bar, text="Driver:").grid(row=0, column=4, sticky="w", padx=(0, 4))
        self.filter_driver_var = tk.StringVar(value="All Drivers")
        self.filter_driver_cb = ttk.Combobox(filter_bar, textvariable=self.filter_driver_var, state="readonly", width=16)
        self.filter_driver_cb.grid(row=0, column=5, padx=(0, 10))
        self.filter_driver_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_roster_table())

        ttk.Label(filter_bar, text="Status:").grid(row=0, column=6, sticky="w", padx=(0, 4))
        self.filter_status_var = tk.StringVar(value="All Statuses")
        self.filter_status_cb = ttk.Combobox(
            filter_bar,
            textvariable=self.filter_status_var,
            values=["All Statuses", *db.TRIP_STATUSES],
            state="readonly",
            width=12,
        )
        self.filter_status_cb.grid(row=0, column=7, padx=(0, 8))
        self.filter_status_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_roster_table())

        ttk.Button(filter_bar, text="Reset", style="Secondary.TButton", command=self._reset_filters).grid(
            row=0, column=8
        )

        # Roster Treeview
        roster_cols = [
            ("trip_id", "Trip ID", 62, "center", True),
            ("ward_no", "Ward / Zone", 175, "w", False),
            ("location", "Dumpster Location", 195, "w", False),
            ("fill_pct", "Fill %", 65, "center", True),
            ("capacity_kg", "Capacity (kg)", 95, "e", True),
            ("plate_no", "Truck Plate", 110, "center", False),
            ("driver_name", "Driver Name", 130, "w", False),
            ("trip_date", "Trip Date", 92, "center", False),
            ("weight_collected", "Weight Collected (kg)", 135, "e", True),
            ("status", "Status", 95, "center", False),
            ("last_cleared", "Last Cleared", 95, "center", False),
        ]
        self.roster_tv = SortableTreeview(tab, roster_cols)
        self.roster_tv.grid(row=1, column=0, sticky="nsew")
        self.roster_tv.tree.bind("<<TreeviewSelect>>", self._on_roster_row_select)

        # Footer legend & row count
        footer = ttk.Frame(tab, style="Surface.TFrame", padding=(0, 8, 0, 0))
        footer.grid(row=2, column=0, sticky="ew")
        footer.columnconfigure(3, weight=1)

        tk.Label(
            footer,
            text="  Critical Dumpster (≥80%)  ",
            bg=COLORS["row_critical_bg"],
            fg=COLORS["row_critical_fg"],
            font=(FONT_FAMILY, 8, "bold"),
            padx=6,
            pady=2,
        ).grid(row=0, column=0, padx=(0, 8))

        tk.Label(
            footer,
            text="  Completed Trip  ",
            bg=COLORS["row_completed_bg"],
            fg=COLORS["row_completed_fg"],
            font=(FONT_FAMILY, 8, "bold"),
            padx=6,
            pady=2,
        ).grid(row=0, column=1, padx=(0, 8))

        tk.Label(
            footer,
            text="  Scheduled / Active  ",
            bg=COLORS["row_odd"],
            fg=COLORS["text_primary"],
            font=(FONT_FAMILY, 8),
            padx=6,
            pady=2,
        ).grid(row=0, column=2)

        self.roster_count_lbl = ttk.Label(footer, text="Showing 0 trips", style="Muted.TLabel", anchor="e")
        self.roster_count_lbl.grid(row=0, column=3, sticky="e")

    def _build_dumpsters_table_tab(self) -> None:
        tab = ttk.Frame(self.right_notebook, style="Surface.TFrame", padding=10)
        self.right_notebook.add(tab, text="Dumpsters Inventory")
        tab.rowconfigure(1, weight=1)
        tab.columnconfigure(0, weight=1)

        ttk.Label(
            tab,
            text="Click any dumpster row to load it into the Dumpsters editor on the left panel.",
            style="Muted.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        cols = [
            ("dumpster_id", "ID", 55, "center", True),
            ("ward_no", "Ward / Zone", 195, "w", False),
            ("location", "Location", 230, "w", False),
            ("capacity_kg", "Capacity (kg)", 105, "e", True),
            ("current_fill_pct", "Fill %", 80, "center", True),
            ("last_cleared", "Last Cleared", 110, "center", False),
            ("alert_state", "Condition", 130, "center", False),
        ]
        self.dumpsters_tv = SortableTreeview(tab, cols)
        self.dumpsters_tv.grid(row=1, column=0, sticky="nsew")
        self.dumpsters_tv.tree.bind("<<TreeviewSelect>>", self._on_dumpster_row_select)

    def _build_fleet_table_tab(self) -> None:
        tab = ttk.Frame(self.right_notebook, style="Surface.TFrame", padding=10)
        self.right_notebook.add(tab, text="Fleet & Drivers")
        tab.rowconfigure(1, weight=1)
        tab.columnconfigure(0, weight=1)

        ttk.Label(
            tab,
            text="Click any truck row to edit registration or driver contact details on the Trucks & Fleet tab.",
            style="Muted.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        cols = [
            ("truck_id", "Truck ID", 75, "center", True),
            ("plate_no", "Truck Plate No", 140, "center", False),
            ("driver_name", "Driver Name", 190, "w", False),
            ("phone", "Contact Phone", 130, "center", False),
            ("trip_count", "Assigned Trips", 115, "center", True),
            ("total_hauled_kg", "Total Hauled (kg)", 140, "e", True),
        ]
        self.fleet_tv = SortableTreeview(tab, cols)
        self.fleet_tv.grid(row=1, column=0, sticky="nsew")
        self.fleet_tv.tree.bind("<<TreeviewSelect>>", self._on_fleet_row_select)

    def _build_analytics_tab(self) -> None:
        tab = ttk.Frame(self.right_notebook, style="Surface.TFrame", padding=10)
        self.right_notebook.add(tab, text="Ward Analytics")
        tab.rowconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)
        tab.columnconfigure(0, weight=1)

        cols = [
            ("ward_no", "Ward / Zone", 210, "w", False),
            ("dumpster_count", "Dumpsters", 90, "center", True),
            ("critical_count", "Critical (≥80%)", 105, "center", True),
            ("avg_fill_pct", "Avg Fill %", 90, "center", True),
            ("total_capacity_kg", "Total Capacity (kg)", 130, "e", True),
            ("trip_count", "Trips", 70, "center", True),
            ("total_collected_kg", "Collected (kg)", 120, "e", True),
        ]
        self.analytics_tv = SortableTreeview(tab, cols)
        self.analytics_tv.grid(row=0, column=0, sticky="nsew", pady=(0, 10))

        chart_frame = ttk.LabelFrame(tab, text="Average Fill Level by Ward / Zone", style="Card.TLabelframe", padding=8)
        chart_frame.grid(row=1, column=0, sticky="nsew")
        chart_frame.rowconfigure(0, weight=1)
        chart_frame.columnconfigure(0, weight=1)

        self.analytics_canvas = tk.Canvas(
            chart_frame,
            bg=COLORS["bg_surface"],
            highlightthickness=0,
            height=220,
        )
        self.analytics_canvas.grid(row=0, column=0, sticky="nsew")
        self.analytics_canvas.bind("<Configure>", lambda _e: self._draw_analytics_chart())
        self._analytics_cache: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Data Refresh & Combobox Synchronization
    # ------------------------------------------------------------------

    def refresh_all_data(self) -> None:
        """Reload all lookup comboboxes, KPIs, tables, and analytics from SQLite."""
        self._refresh_combobox_sources()
        self._refresh_kpis()
        self.refresh_roster_table()
        self._refresh_dumpsters_table()
        self._refresh_fleet_table()
        self._refresh_analytics_tab()

    def _refresh_combobox_sources(self) -> None:
        self._dumpsters_cache = db.get_all_dumpsters()
        self._trucks_cache = db.get_all_trucks()
        wards = db.get_all_wards()

        # Dumpster Combobox ("ID - Location (Ward)")
        dumpster_labels = [
            f"{d['dumpster_id']} - {d['location']} ({d['ward_no']})" for d in self._dumpsters_cache
        ]
        current_d = self.trip_dumpster_var.get()
        self.trip_dumpster_cb["values"] = dumpster_labels
        if current_d in dumpster_labels:
            self.trip_dumpster_var.set(current_d)
        elif dumpster_labels:
            self.trip_dumpster_cb.current(0)
            self._on_trip_dumpster_selected()
        else:
            self.trip_dumpster_var.set("")

        # Ward Comboboxes
        self.trip_ward_cb["values"] = wards
        self.d_ward_cb["values"] = wards
        if self.trip_ward_var.get() not in wards and wards:
            self.trip_ward_var.set(wards[0])

        # Driver Name Combobox (Dispatch)
        driver_labels = [t["driver_name"] for t in self._trucks_cache]
        prev_idx = self.trip_driver_cb.current()
        self.trip_driver_cb["values"] = driver_labels
        if 0 <= prev_idx < len(driver_labels):
            self.trip_driver_cb.current(prev_idx)
            self._sync_driver_fields(prev_idx)
        elif driver_labels:
            self.trip_driver_cb.current(0)
            self._sync_driver_fields(0)
        else:
            self.trip_driver_var.set("")
            self.trip_plate_var.set("")
            self.trip_phone_var.set("")

        # Filter Comboboxes
        ward_filter_opts = ["All Wards", *wards]
        self.filter_ward_cb["values"] = ward_filter_opts
        if self.filter_ward_var.get() not in ward_filter_opts:
            self.filter_ward_var.set("All Wards")

        unique_drivers = sorted({t["driver_name"] for t in self._trucks_cache})
        driver_filter_opts = ["All Drivers", *unique_drivers]
        self.filter_driver_cb["values"] = driver_filter_opts
        if self.filter_driver_var.get() not in driver_filter_opts:
            self.filter_driver_var.set("All Drivers")

    def _refresh_kpis(self) -> None:
        stats = db.get_kpi_summary()
        total_d = int(stats["total_dumpsters"])
        crit_d = int(stats["critical_dumpsters"])
        active_t = int(stats["active_trucks"])
        total_kg = float(stats["total_waste_collected"])

        self.kpi_total_dumpsters.set_value(str(total_d), "Monitored civic bins", COLORS["accent_blue"])

        if crit_d > 0:
            self.kpi_critical_dumpsters.set_value(
                str(crit_d),
                f"{crit_d} bin(s) require immediate clearance",
                COLORS["accent_red"],
            )
        else:
            self.kpi_critical_dumpsters.set_value("0", "All bins below 80% threshold", COLORS["accent_green"])

        self.kpi_active_trucks.set_value(str(active_t), "Registered municipal vehicles", COLORS["accent_amber"])
        self.kpi_total_waste.set_value(f"{total_kg:,.1f} kg", "Logged collection weight", COLORS["accent_green"])

    def refresh_roster_table(self) -> None:
        self.roster_tv.clear()
        rows = db.get_collection_roster(
            search_text=self.search_var.get(),
            ward_filter=self.filter_ward_var.get(),
            driver_filter=self.filter_driver_var.get(),
            status_filter=self.filter_status_var.get(),
        )
        for idx, row in enumerate(rows):
            fill_pct = int(row["current_fill_pct"])
            tag = get_roster_row_tag(fill_pct, row["status"], idx)
            self.roster_tv.insert_row(
                values=(
                    row["trip_id"],
                    row["ward_no"],
                    row["location"],
                    f"{fill_pct}%",
                    f"{float(row['capacity_kg']):.1f}",
                    row["plate_no"],
                    row["driver_name"],
                    row["trip_date"],
                    f"{float(row['waste_weight_collected']):.1f}",
                    row["status"],
                    row["last_cleared"],
                ),
                tag=tag,
                iid=f"trip_{row['trip_id']}",
            )
        self.roster_count_lbl.configure(text=f"Showing {len(rows)} collection trip(s)")

    def _refresh_dumpsters_table(self) -> None:
        self.dumpsters_tv.clear()
        for idx, d in enumerate(self._dumpsters_cache):
            fill = int(d["current_fill_pct"])
            if fill >= 80:
                cond = "CRITICAL (≥80%)"
                tag = "critical"
            elif fill == 0:
                cond = "CLEARED (0%)"
                tag = "completed"
            elif fill >= 50:
                cond = "MODERATE"
                tag = "even" if idx % 2 == 0 else "odd"
            else:
                cond = "NORMAL"
                tag = "even" if idx % 2 == 0 else "odd"

            self.dumpsters_tv.insert_row(
                values=(
                    d["dumpster_id"],
                    d["ward_no"],
                    d["location"],
                    f"{float(d['capacity_kg']):.1f}",
                    f"{fill}%",
                    d["last_cleared"],
                    cond,
                ),
                tag=tag,
                iid=f"dump_{d['dumpster_id']}",
            )

    def _refresh_fleet_table(self) -> None:
        self.fleet_tv.clear()
        for idx, t in enumerate(self._trucks_cache):
            tag = "even" if idx % 2 == 0 else "odd"
            self.fleet_tv.insert_row(
                values=(
                    t["truck_id"],
                    t["plate_no"],
                    t["driver_name"],
                    t["phone"],
                    t["trip_count"],
                    f"{float(t['total_hauled_kg']):.1f}",
                ),
                tag=tag,
                iid=f"truck_{t['truck_id']}",
            )

    def _refresh_analytics_tab(self) -> None:
        self._analytics_cache = db.get_ward_analytics()
        self.analytics_tv.clear()
        for idx, item in enumerate(self._analytics_cache):
            avg_fill = float(item["avg_fill_pct"] or 0.0)
            crit = int(item["critical_count"] or 0)
            tag = "critical" if crit > 0 else ("completed" if avg_fill < 40 else ("even" if idx % 2 == 0 else "odd"))
            self.analytics_tv.insert_row(
                values=(
                    item["ward_no"],
                    item["dumpster_count"],
                    crit,
                    f"{avg_fill:.1f}%",
                    f"{float(item['total_capacity_kg'] or 0.0):.1f}",
                    item["trip_count"],
                    f"{float(item['total_collected_kg'] or 0.0):.1f}",
                ),
                tag=tag,
            )
        self._draw_analytics_chart()

    def _draw_analytics_chart(self) -> None:
        canvas = self.analytics_canvas
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 100 or height < 80 or not self._analytics_cache:
            return

        pad_left = 190
        pad_right = 55
        pad_top = 18
        pad_bottom = 18
        usable_w = max(60, width - pad_left - pad_right)
        usable_h = max(40, height - pad_top - pad_bottom)
        row_h = usable_h / len(self._analytics_cache)
        bar_h = min(22, max(10, row_h * 0.58))

        for i, item in enumerate(self._analytics_cache):
            avg_fill = float(item["avg_fill_pct"] or 0.0)
            cy = pad_top + i * row_h + row_h / 2
            y0 = cy - bar_h / 2
            y1 = cy + bar_h / 2

            # Ward label
            canvas.create_text(
                pad_left - 10,
                cy,
                text=item["ward_no"],
                anchor="e",
                fill=COLORS["text_secondary"],
                font=(FONT_FAMILY, 8, "bold"),
            )

            # Background track
            canvas.create_rectangle(
                pad_left,
                y0,
                pad_left + usable_w,
                y1,
                fill=COLORS["bg_elevated"],
                outline=COLORS["border"],
            )

            # Value bar
            fill_color = (
                COLORS["accent_red"]
                if avg_fill >= 80
                else (COLORS["accent_amber"] if avg_fill >= 50 else COLORS["accent_green"])
            )
            bar_w = usable_w * max(0.0, min(100.0, avg_fill)) / 100.0
            if bar_w > 0:
                canvas.create_rectangle(pad_left, y0, pad_left + bar_w, y1, fill=fill_color, outline="")

            # Percentage text
            canvas.create_text(
                pad_left + usable_w + 8,
                cy,
                text=f"{avg_fill:.1f}%",
                anchor="w",
                fill=COLORS["text_primary"],
                font=(FONT_FAMILY, 8, "bold"),
            )

    # ------------------------------------------------------------------
    # Selection & Sync Event Handlers
    # ------------------------------------------------------------------

    def _get_selected_dispatch_dumpster(self) -> dict[str, Any] | None:
        idx = self.trip_dumpster_cb.current()
        if 0 <= idx < len(self._dumpsters_cache):
            return self._dumpsters_cache[idx]
        return None

    def _get_selected_dispatch_truck(self) -> dict[str, Any] | None:
        idx = self.trip_driver_cb.current()
        if 0 <= idx < len(self._trucks_cache):
            return self._trucks_cache[idx]
        return None

    def _on_trip_dumpster_selected(self, _event: tk.Event[Any] | None = None) -> None:
        dumpster = self._get_selected_dispatch_dumpster()
        if not dumpster:
            return
        self.trip_ward_var.set(dumpster["ward_no"])
        self.dispatch_fill_ctrl.set_value(int(dumpster["current_fill_pct"]))

    def _on_trip_driver_selected(self, _event: tk.Event[Any] | None = None) -> None:
        idx = self.trip_driver_cb.current()
        self._sync_driver_fields(idx)

    def _sync_driver_fields(self, index: int) -> None:
        if 0 <= index < len(self._trucks_cache):
            truck = self._trucks_cache[index]
            self.trip_plate_var.set(truck["plate_no"])
            self.trip_phone_var.set(truck["phone"])

    def _on_roster_row_select(self, _event: tk.Event[Any]) -> None:
        values = self.roster_tv.get_selected_values()
        if not values:
            return
        trip_id = int(values[0])
        trip = db.get_trip_by_id(trip_id)
        if not trip:
            return

        self._selected_trip_id = trip_id
        self.dispatch_mode_lbl.configure(text=f"MODE: EDITING TRIP #{trip_id}", bg="#1D4ED8", fg="#FFFFFF")

        # Select matching dumpster in Combobox
        for i, d in enumerate(self._dumpsters_cache):
            if d["dumpster_id"] == trip["dumpster_id"]:
                self.trip_dumpster_cb.current(i)
                self._load_dumpster_into_form(d)
                break

        # Select matching driver/truck in Combobox
        for i, t in enumerate(self._trucks_cache):
            if t["truck_id"] == trip["truck_id"]:
                self.trip_driver_cb.current(i)
                self._sync_driver_fields(i)
                break

        self.trip_ward_var.set(trip["ward_no"])
        self.trip_date_var.set(trip["trip_date"])
        self.trip_weight_var.set(f"{float(trip['waste_weight_collected']):.1f}")
        self.trip_status_var.set(trip["status"])
        self.dispatch_fill_ctrl.set_value(int(trip["current_fill_pct"]))

    def _on_dumpster_row_select(self, _event: tk.Event[Any]) -> None:
        values = self.dumpsters_tv.get_selected_values()
        if not values:
            return
        dumpster_id = int(values[0])
        dumpster = db.get_dumpster_by_id(dumpster_id)
        if dumpster:
            self._load_dumpster_into_form(dumpster)
            self.left_notebook.select(1)

    def _load_dumpster_into_form(self, dumpster: dict[str, Any]) -> None:
        self._selected_dumpster_id = int(dumpster["dumpster_id"])
        self.dumpster_mode_lbl.configure(
            text=f"MODE: EDITING DUMPSTER #{self._selected_dumpster_id}",
            bg="#047857",
            fg="#FFFFFF",
        )
        self.d_location_var.set(dumpster["location"])
        self.d_ward_var.set(dumpster["ward_no"])
        self.d_capacity_var.set(f"{float(dumpster['capacity_kg']):.1f}")
        self.d_last_cleared_var.set(dumpster["last_cleared"])
        self.dumpster_fill_ctrl.set_value(int(dumpster["current_fill_pct"]))

    def _on_fleet_row_select(self, _event: tk.Event[Any]) -> None:
        values = self.fleet_tv.get_selected_values()
        if not values:
            return
        truck_id = int(values[0])
        truck = db.get_truck_by_id(truck_id)
        if not truck:
            return
        self._selected_truck_id = truck_id
        self.truck_mode_lbl.configure(
            text=f"MODE: EDITING TRUCK #{truck_id}",
            bg="#B45309",
            fg="#FFFFFF",
        )
        self.t_plate_var.set(truck["plate_no"])
        self.t_driver_var.set(truck["driver_name"])
        self.t_phone_var.set(truck["phone"])
        self.left_notebook.select(2)

    def _reset_filters(self) -> None:
        self.search_var.set("")
        self.filter_ward_var.set("All Wards")
        self.filter_driver_var.set("All Drivers")
        self.filter_status_var.set("All Statuses")
        self.refresh_roster_table()

    def _reset_dispatch_form(self) -> None:
        self._selected_trip_id = None
        self.dispatch_mode_lbl.configure(text="MODE: NEW COLLECTION TRIP", bg="#1E3A8A", fg="#DBEAFE")
        self.trip_date_var.set(date.today().isoformat())
        self.trip_weight_var.set("0.0")
        self.trip_status_var.set(db.TRIP_STATUSES[0])
        if self.roster_tv.tree.selection():
            self.roster_tv.tree.selection_remove(self.roster_tv.tree.selection())
        self._on_trip_dumpster_selected()

    def _reset_dumpster_form(self) -> None:
        self._selected_dumpster_id = None
        self.dumpster_mode_lbl.configure(text="MODE: ADD NEW DUMPSTER", bg="#065F46", fg="#D1FAE5")
        self.d_location_var.set("")
        self.d_ward_var.set(db.PRESET_WARDS[0])
        self.d_capacity_var.set("500.0")
        self.d_last_cleared_var.set(date.today().isoformat())
        self.dumpster_fill_ctrl.set_value(0)
        if self.dumpsters_tv.tree.selection():
            self.dumpsters_tv.tree.selection_remove(self.dumpsters_tv.tree.selection())

    def _reset_truck_form(self) -> None:
        self._selected_truck_id = None
        self.truck_mode_lbl.configure(text="MODE: REGISTER NEW TRUCK / DRIVER", bg="#78350F", fg="#FEF3C7")
        self.t_plate_var.set("")
        self.t_driver_var.set("")
        self.t_phone_var.set("")
        if self.fleet_tv.tree.selection():
            self.fleet_tv.tree.selection_remove(self.fleet_tv.tree.selection())

    # ------------------------------------------------------------------
    # Input Validation Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_non_empty(raw: str, label: str) -> str:
        cleaned = raw.strip()
        if not cleaned:
            raise ValueError(f"{label} cannot be empty.")
        return cleaned

    @staticmethod
    def _validate_iso_date(raw: str, label: str) -> str:
        cleaned = raw.strip()
        if not cleaned:
            raise ValueError(f"{label} cannot be empty.")
        try:
            datetime.strptime(cleaned, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(f"{label} must follow YYYY-MM-DD format (e.g., 2026-12-05).") from exc
        return cleaned

    @staticmethod
    def _validate_float(raw: str, label: str, allow_zero: bool = True) -> float:
        cleaned = raw.strip()
        if not cleaned:
            raise ValueError(f"{label} cannot be empty.")
        try:
            val = float(cleaned)
        except ValueError as exc:
            raise ValueError(f"{label} must be a valid number.") from exc
        if allow_zero and val < 0:
            raise ValueError(f"{label} cannot be negative.")
        if not allow_zero and val <= 0:
            raise ValueError(f"{label} must be greater than zero.")
        return round(val, 2)

    @staticmethod
    def _validate_phone(raw: str) -> str:
        digits = re.sub(r"[\s\-\(\)]", "", raw.strip())
        if digits.startswith("+91"):
            digits = digits[3:]
        if not re.fullmatch(r"[6-9]\d{9}", digits):
            raise ValueError("Driver Phone must be a valid 10-digit Indian mobile number (starting with 6–9).")
        return digits

    def _warn_if_critical_fill(self, location: str, ward: str, fill_pct: int) -> None:
        if fill_pct >= 80:
            messagebox.showwarning(
                "High-Fill Critical Alert",
                f"Dumpster '{location}' ({ward}) is at {fill_pct}% capacity!\n\n"
                "Please schedule or dispatch a collection truck immediately.",
            )

    # ------------------------------------------------------------------
    # CRUD & Action Handlers
    # ------------------------------------------------------------------

    def _handle_quick_fill_update(self) -> None:
        dumpster = self._get_selected_dispatch_dumpster()
        if not dumpster:
            messagebox.showwarning("No Dumpster Selected", "Please select a dumpster from the dropdown first.")
            return
        try:
            fill_pct = self.dispatch_fill_ctrl.get_value()
        except ValueError as exc:
            messagebox.showerror("Invalid Fill Level", str(exc))
            return

        db.update_dumpster_fill(dumpster["dumpster_id"], fill_pct)
        self.refresh_all_data()
        messagebox.showinfo(
            "Fill Level Updated",
            f"Updated '{dumpster['location']}' fill level to {fill_pct}%.",
        )
        self._warn_if_critical_fill(dumpster["location"], dumpster["ward_no"], fill_pct)

    def _validate_trip_inputs(self) -> tuple[int, int, str, float, str]:
        dumpster = self._get_selected_dispatch_dumpster()
        truck = self._get_selected_dispatch_truck()
        if not dumpster:
            raise ValueError("Please select or register a dumpster before scheduling a trip.")
        if not truck:
            raise ValueError("Please select or register a truck/driver before scheduling a trip.")

        trip_date = self._validate_iso_date(self.trip_date_var.get(), "Trip Date")
        weight = self._validate_float(self.trip_weight_var.get(), "Waste Weight Collected (kg)", allow_zero=True)
        status = self._validate_non_empty(self.trip_status_var.get(), "Trip Status")
        return int(truck["truck_id"]), int(dumpster["dumpster_id"]), trip_date, weight, status

    def _handle_add_trip(self) -> None:
        try:
            truck_id, dumpster_id, trip_date, weight, status = self._validate_trip_inputs()
            new_id = db.add_trip(truck_id, dumpster_id, trip_date, weight, status)
        except ValueError as exc:
            messagebox.showerror("Validation Error", str(exc))
            return
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", f"Could not schedule trip:\n{exc}")
            return

        self.refresh_all_data()
        self._reset_dispatch_form()
        messagebox.showinfo("Trip Scheduled", f"Collection Trip #{new_id} has been added to the roster.")

    def _handle_update_trip(self) -> None:
        if self._selected_trip_id is None:
            messagebox.showwarning("No Trip Selected", "Click a trip row in the Municipal Collection Roster to edit it.")
            return
        try:
            truck_id, dumpster_id, trip_date, weight, status = self._validate_trip_inputs()
            db.update_trip(self._selected_trip_id, truck_id, dumpster_id, trip_date, weight, status)
        except ValueError as exc:
            messagebox.showerror("Validation Error", str(exc))
            return
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", f"Could not update trip:\n{exc}")
            return

        updated_id = self._selected_trip_id
        self.refresh_all_data()
        messagebox.showinfo("Trip Updated", f"Collection Trip #{updated_id} updated successfully.")

    def _handle_delete_trip(self) -> None:
        if self._selected_trip_id is None:
            messagebox.showwarning("No Trip Selected", "Select a trip row in the Municipal Collection Roster to delete.")
            return
        trip_id = self._selected_trip_id
        if not messagebox.askyesno(
            "Confirm Delete Trip",
            f"Are you sure you want to permanently delete Collection Trip #{trip_id}?",
        ):
            return
        try:
            db.delete_trip(trip_id)
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", f"Failed to delete trip:\n{exc}")
            return

        self._reset_dispatch_form()
        self.refresh_all_data()
        messagebox.showinfo("Trip Deleted", f"Collection Trip #{trip_id} has been removed.")

    def _handle_mark_cleared_from_dispatch(self) -> None:
        dumpster = self._get_selected_dispatch_dumpster()
        if not dumpster:
            messagebox.showwarning("No Dumpster Selected", "Select a dumpster or roster row first.")
            return
        truck = self._get_selected_dispatch_truck()
        truck_id = int(truck["truck_id"]) if truck else None

        try:
            entered_weight = self._validate_float(self.trip_weight_var.get(), "Waste Weight Collected (kg)", allow_zero=True)
        except ValueError as exc:
            messagebox.showerror("Validation Error", str(exc))
            return

        self._execute_mark_cleared(
            dumpster=dumpster,
            trip_id=self._selected_trip_id,
            truck_id=truck_id,
            collected_weight=entered_weight if entered_weight > 0 else None,
        )

    def _handle_mark_cleared_from_dumpster_tab(self) -> None:
        if self._selected_dumpster_id is None:
            messagebox.showwarning("No Dumpster Selected", "Select a dumpster from Dumpsters Inventory first.")
            return
        dumpster = db.get_dumpster_by_id(self._selected_dumpster_id)
        if not dumpster:
            messagebox.showerror("Not Found", "Selected dumpster no longer exists.")
            return
        truck = self._get_selected_dispatch_truck()
        truck_id = int(truck["truck_id"]) if truck else None
        self._execute_mark_cleared(dumpster=dumpster, trip_id=None, truck_id=truck_id, collected_weight=None)

    def _execute_mark_cleared(
        self,
        dumpster: dict[str, Any],
        trip_id: int | None,
        truck_id: int | None,
        collected_weight: float | None,
    ) -> None:
        today_str = date.today().isoformat()
        est_kg = round(float(dumpster["capacity_kg"]) * (int(dumpster["current_fill_pct"]) / 100.0), 1)
        weight_preview = collected_weight if (collected_weight and collected_weight > 0) else est_kg

        confirm = messagebox.askyesno(
            "Confirm Dumpster Clearance",
            f"Mark '{dumpster['location']}' ({dumpster['ward_no']}) as CLEARED?\n\n"
            f"• Fill level will reset from {dumpster['current_fill_pct']}% → 0%\n"
            f"• Last cleared date will update to {today_str}\n"
            f"• Logged waste weight: {weight_preview:.1f} kg (Trip Status → Completed)",
        )
        if not confirm:
            return

        try:
            result = db.mark_dumpster_cleared(
                dumpster_id=int(dumpster["dumpster_id"]),
                trip_id=trip_id,
                truck_id=truck_id,
                collected_weight=collected_weight,
                cleared_date=today_str,
            )
        except (ValueError, sqlite3.Error) as exc:
            messagebox.showerror("Clearance Error", str(exc))
            return

        self.refresh_all_data()
        self.dispatch_fill_ctrl.set_value(0)
        if self._selected_dumpster_id == int(dumpster["dumpster_id"]):
            self.dumpster_fill_ctrl.set_value(0)
            self.d_last_cleared_var.set(today_str)

        messagebox.showinfo(
            "Dumpster Cleared",
            f"Dumpster '{dumpster['location']}' cleared successfully!\n"
            f"Logged {result['weight_logged']:.1f} kg on Trip #{result['trip_id'] or 'N/A'}.",
        )

    # ------------------------------------------------------------------
    # Dumpster CRUD Handlers
    # ------------------------------------------------------------------

    def _validate_dumpster_inputs(self) -> tuple[str, str, float, int, str]:
        location = self._validate_non_empty(self.d_location_var.get(), "Dumpster Location")
        ward_no = self._validate_non_empty(self.d_ward_var.get(), "Zone / Ward")
        capacity = self._validate_float(self.d_capacity_var.get(), "Capacity (kg)", allow_zero=False)
        fill_pct = self.dumpster_fill_ctrl.get_value()
        last_cleared = self._validate_iso_date(self.d_last_cleared_var.get(), "Last Cleared Date")
        return location, ward_no, capacity, fill_pct, last_cleared

    def _handle_add_dumpster(self) -> None:
        try:
            location, ward_no, capacity, fill_pct, last_cleared = self._validate_dumpster_inputs()
            new_id = db.add_dumpster(location, ward_no, capacity, fill_pct, last_cleared)
        except ValueError as exc:
            messagebox.showerror("Validation Error", str(exc))
            return
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", f"Could not add dumpster:\n{exc}")
            return

        self.refresh_all_data()
        self._reset_dumpster_form()
        messagebox.showinfo("Dumpster Added", f"Dumpster #{new_id} ({location}) registered.")
        self._warn_if_critical_fill(location, ward_no, fill_pct)

    def _handle_update_dumpster(self) -> None:
        if self._selected_dumpster_id is None:
            messagebox.showwarning("No Dumpster Selected", "Select a dumpster from Dumpsters Inventory or Roster first.")
            return
        try:
            location, ward_no, capacity, fill_pct, last_cleared = self._validate_dumpster_inputs()
            db.update_dumpster(self._selected_dumpster_id, location, ward_no, capacity, fill_pct, last_cleared)
        except ValueError as exc:
            messagebox.showerror("Validation Error", str(exc))
            return
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", f"Could not update dumpster:\n{exc}")
            return

        updated_id = self._selected_dumpster_id
        self.refresh_all_data()
        messagebox.showinfo("Dumpster Updated", f"Dumpster #{updated_id} updated successfully.")
        self._warn_if_critical_fill(location, ward_no, fill_pct)

    def _handle_delete_dumpster(self) -> None:
        if self._selected_dumpster_id is None:
            messagebox.showwarning("No Dumpster Selected", "Select a dumpster from Dumpsters Inventory first.")
            return
        dumpster_id = self._selected_dumpster_id
        linked_trips = db.count_trips_for_dumpster(dumpster_id)
        if linked_trips > 0:
            confirm = messagebox.askyesno(
                "Confirm Delete Dumpster & Linked Trips",
                f"Dumpster #{dumpster_id} has {linked_trips} linked collection trip(s).\n\n"
                "Deleting it will also delete those linked trip records. Continue?",
            )
            cascade = True
        else:
            confirm = messagebox.askyesno(
                "Confirm Delete Dumpster",
                f"Are you sure you want to delete Dumpster #{dumpster_id}?",
            )
            cascade = False

        if not confirm:
            return

        try:
            db.delete_dumpster(dumpster_id, cascade_trips=cascade)
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", f"Could not delete dumpster:\n{exc}")
            return

        self._reset_dumpster_form()
        self.refresh_all_data()
        messagebox.showinfo("Dumpster Deleted", f"Dumpster #{dumpster_id} deleted.")

    # ------------------------------------------------------------------
    # Truck CRUD Handlers
    # ------------------------------------------------------------------

    def _validate_truck_inputs(self) -> tuple[str, str, str]:
        plate_no = self._validate_non_empty(self.t_plate_var.get(), "Truck Plate No").upper()
        if len(plate_no) < 4:
            raise ValueError("Truck Plate No looks too short (e.g., KA-01-G-4821).")
        driver_name = self._validate_non_empty(self.t_driver_var.get(), "Driver Name")
        phone = self._validate_phone(self.t_phone_var.get())
        return plate_no, driver_name, phone

    def _handle_add_truck(self) -> None:
        try:
            plate_no, driver_name, phone = self._validate_truck_inputs()
            new_id = db.add_truck(plate_no, driver_name, phone)
        except ValueError as exc:
            messagebox.showerror("Validation Error", str(exc))
            return
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate Plate", "A truck with this Plate No is already registered.")
            return
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", f"Could not register truck:\n{exc}")
            return

        self.refresh_all_data()
        self._reset_truck_form()
        messagebox.showinfo("Truck Registered", f"Truck #{new_id} ({plate_no} • {driver_name}) added to fleet.")

    def _handle_update_truck(self) -> None:
        if self._selected_truck_id is None:
            messagebox.showwarning("No Truck Selected", "Select a truck row from the Fleet & Drivers tab first.")
            return
        try:
            plate_no, driver_name, phone = self._validate_truck_inputs()
            db.update_truck(self._selected_truck_id, plate_no, driver_name, phone)
        except ValueError as exc:
            messagebox.showerror("Validation Error", str(exc))
            return
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate Plate", "Another truck already uses this Plate No.")
            return
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", f"Could not update truck:\n{exc}")
            return

        updated_id = self._selected_truck_id
        self.refresh_all_data()
        messagebox.showinfo("Truck Updated", f"Truck #{updated_id} updated successfully.")

    def _handle_delete_truck(self) -> None:
        if self._selected_truck_id is None:
            messagebox.showwarning("No Truck Selected", "Select a truck row from the Fleet & Drivers tab first.")
            return
        truck_id = self._selected_truck_id
        linked_trips = db.count_trips_for_truck(truck_id)
        if linked_trips > 0:
            confirm = messagebox.askyesno(
                "Confirm Delete Truck & Linked Trips",
                f"Truck #{truck_id} has {linked_trips} assigned collection trip(s).\n\n"
                "Deleting this truck will also delete its linked trips. Continue?",
            )
            cascade = True
        else:
            confirm = messagebox.askyesno(
                "Confirm Delete Truck",
                f"Are you sure you want to remove Truck #{truck_id} from the fleet?",
            )
            cascade = False

        if not confirm:
            return

        try:
            db.delete_truck(truck_id, cascade_trips=cascade)
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", f"Could not remove truck:\n{exc}")
            return

        self._reset_truck_form()
        self.refresh_all_data()
        messagebox.showinfo("Truck Removed", f"Truck #{truck_id} removed from fleet.")


def main() -> None:
    """Application entry point."""
    root = tk.Tk()
    MunicipalWasteTrackerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
