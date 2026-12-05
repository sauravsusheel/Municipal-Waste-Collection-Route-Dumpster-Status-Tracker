"""Reusable themed UI components, KPI cards, and status helpers.

Provides dark/civic-slate styling built on ttk's 'clam' theme, synchronized
Scale/Spinbox fill-level controls, KPI summary cards, and a sortable Treeview.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

COLORS: dict[str, str] = {
    "bg_app": "#0F172A",
    "bg_header": "#0B1324",
    "bg_surface": "#1E293B",
    "bg_elevated": "#263348",
    "bg_hover": "#334155",
    "border": "#334155",
    "text_primary": "#F1F5F9",
    "text_secondary": "#CBD5E1",
    "text_muted": "#94A3B8",
    "accent_blue": "#38BDF8",
    "accent_primary": "#2563EB",
    "accent_primary_hover": "#1D4ED8",
    "accent_green": "#10B981",
    "accent_green_hover": "#059669",
    "accent_amber": "#F59E0B",
    "accent_red": "#DC2626",
    "accent_red_hover": "#B91C1C",
    "row_even": "#1E293B",
    "row_odd": "#233044",
    "row_critical_bg": "#FADBD8",
    "row_critical_fg": "#7B1E26",
    "row_completed_bg": "#D5F5E3",
    "row_completed_fg": "#14532D",
}

FONT_FAMILY = "Segoe UI"


def get_fill_status_info(fill_pct: int) -> tuple[str, str, str]:
    """Return (status_label, text_hex, badge_bg_hex) for a dumpster fill percentage."""
    if fill_pct >= 80:
        return (f"{fill_pct}%  CRITICAL (≥80%)", "#FCA5A5", "#7F1D1D")
    if fill_pct >= 50:
        return (f"{fill_pct}%  MODERATE (50–79%)", "#FCD34D", "#78350F")
    return (f"{fill_pct}%  NORMAL (<50%)", "#6EE7B7", "#064E3B")


def get_roster_row_tag(fill_pct: int, status: str, index: int) -> str:
    """Determine row tag priority: critical (>=80%), completed trip, or zebra."""
    if fill_pct >= 80:
        return "critical"
    if status == "Completed":
        return "completed"
    return "even" if index % 2 == 0 else "odd"


def apply_civic_theme(root: tk.Tk) -> ttk.Style:
    """Configure dark/civic-slate ttk styles using the 'clam' theme."""
    style = ttk.Style(root)
    style.theme_use("clam")

    root.configure(bg=COLORS["bg_app"])

    # Combobox popup listbox styling
    root.option_add("*TCombobox*Listbox.background", COLORS["bg_elevated"])
    root.option_add("*TCombobox*Listbox.foreground", COLORS["text_primary"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLORS["accent_primary"])
    root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")
    root.option_add("*TCombobox*Listbox.font", (FONT_FAMILY, 9))

    style.configure(".", font=(FONT_FAMILY, 9), background=COLORS["bg_app"], foreground=COLORS["text_primary"])

    style.configure("TFrame", background=COLORS["bg_app"])
    style.configure("Surface.TFrame", background=COLORS["bg_surface"])
    style.configure("Elevated.TFrame", background=COLORS["bg_elevated"])
    style.configure("Header.TFrame", background=COLORS["bg_header"])

    style.configure(
        "Card.TLabelframe",
        background=COLORS["bg_surface"],
        foreground=COLORS["accent_blue"],
        bordercolor=COLORS["border"],
        relief="solid",
        borderwidth=1,
    )
    style.configure(
        "Card.TLabelframe.Label",
        background=COLORS["bg_surface"],
        foreground=COLORS["accent_blue"],
        font=(FONT_FAMILY, 9, "bold"),
    )

    style.configure("TLabel", background=COLORS["bg_surface"], foreground=COLORS["text_primary"], font=(FONT_FAMILY, 9))
    style.configure("App.TLabel", background=COLORS["bg_app"], foreground=COLORS["text_primary"])
    style.configure("Muted.TLabel", background=COLORS["bg_surface"], foreground=COLORS["text_muted"], font=(FONT_FAMILY, 8))
    style.configure("Section.TLabel", background=COLORS["bg_surface"], foreground=COLORS["accent_blue"], font=(FONT_FAMILY, 10, "bold"))
    style.configure("HeaderTitle.TLabel", background=COLORS["bg_header"], foreground=COLORS["text_primary"], font=(FONT_FAMILY, 14, "bold"))
    style.configure("HeaderSub.TLabel", background=COLORS["bg_header"], foreground=COLORS["text_muted"], font=(FONT_FAMILY, 9))

    style.configure(
        "TEntry",
        fieldbackground=COLORS["bg_elevated"],
        foreground=COLORS["text_primary"],
        insertcolor=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
        padding=(6, 4),
    )
    style.map(
        "TEntry",
        fieldbackground=[("readonly", COLORS["bg_surface"])],
        foreground=[("readonly", COLORS["text_secondary"])],
        bordercolor=[("focus", COLORS["accent_blue"])],
    )

    style.configure(
        "TCombobox",
        fieldbackground=COLORS["bg_elevated"],
        background=COLORS["bg_hover"],
        foreground=COLORS["text_primary"],
        arrowcolor=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
        padding=(6, 4),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", COLORS["bg_elevated"]), ("focus", COLORS["bg_elevated"])],
        foreground=[("readonly", COLORS["text_primary"])],
        selectbackground=[("readonly", COLORS["bg_elevated"])],
        selectforeground=[("readonly", COLORS["text_primary"])],
        bordercolor=[("focus", COLORS["accent_blue"])],
    )

    # Notebook tabs
    style.configure(
        "TNotebook",
        background=COLORS["bg_surface"],
        bordercolor=COLORS["border"],
        tabmargins=(2, 4, 2, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=COLORS["bg_elevated"],
        foreground=COLORS["text_muted"],
        padding=(12, 6),
        font=(FONT_FAMILY, 9, "bold"),
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["accent_primary"]), ("active", COLORS["bg_hover"])],
        foreground=[("selected", "#FFFFFF"), ("active", COLORS["text_primary"])],
    )

    # Buttons
    style.configure(
        "Primary.TButton",
        background=COLORS["accent_primary"],
        foreground="#FFFFFF",
        font=(FONT_FAMILY, 9, "bold"),
        padding=(10, 6),
        borderwidth=0,
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLORS["accent_primary_hover"]), ("pressed", COLORS["accent_primary_hover"])],
    )

    style.configure(
        "Success.TButton",
        background=COLORS["accent_green"],
        foreground="#052E16",
        font=(FONT_FAMILY, 9, "bold"),
        padding=(10, 6),
        borderwidth=0,
    )
    style.map(
        "Success.TButton",
        background=[("active", COLORS["accent_green_hover"]), ("pressed", COLORS["accent_green_hover"])],
        foreground=[("active", "#FFFFFF")],
    )

    style.configure(
        "Danger.TButton",
        background=COLORS["accent_red"],
        foreground="#FFFFFF",
        font=(FONT_FAMILY, 9, "bold"),
        padding=(10, 6),
        borderwidth=0,
    )
    style.map(
        "Danger.TButton",
        background=[("active", COLORS["accent_red_hover"]), ("pressed", COLORS["accent_red_hover"])],
    )

    style.configure(
        "Secondary.TButton",
        background=COLORS["bg_hover"],
        foreground=COLORS["text_primary"],
        font=(FONT_FAMILY, 9),
        padding=(10, 6),
        borderwidth=0,
    )
    style.map(
        "Secondary.TButton",
        background=[("active", "#475569"), ("pressed", "#475569")],
    )

    # Treeview
    style.configure(
        "Civic.Treeview",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        fieldbackground=COLORS["bg_surface"],
        bordercolor=COLORS["border"],
        rowheight=28,
        font=(FONT_FAMILY, 9),
    )
    style.configure(
        "Civic.Treeview.Heading",
        background=COLORS["bg_header"],
        foreground=COLORS["accent_blue"],
        relief="flat",
        font=(FONT_FAMILY, 9, "bold"),
        padding=(6, 6),
    )
    style.map(
        "Civic.Treeview.Heading",
        background=[("active", COLORS["bg_hover"])],
        foreground=[("active", "#FFFFFF")],
    )
    style.map(
        "Civic.Treeview",
        background=[("selected", COLORS["accent_primary"])],
        foreground=[("selected", "#FFFFFF")],
    )

    # Scrollbars
    style.configure(
        "TScrollbar",
        background=COLORS["bg_elevated"],
        troughcolor=COLORS["bg_app"],
        bordercolor=COLORS["border"],
        arrowcolor=COLORS["text_secondary"],
    )

    # PanedWindow
    style.configure("TPanedwindow", background=COLORS["bg_app"])
    style.configure("Sash", sashthickness=5, gripcount=0, background=COLORS["border"])

    return style


class KPICard(tk.Frame):
    """Civic dashboard KPI summary card with accent bar, value, and caption."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        initial_value: str = "0",
        subtitle: str = "",
        accent_color: str = COLORS["accent_blue"],
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["bg_surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            bd=0,
        )
        self._accent_bar = tk.Frame(self, bg=accent_color, width=5)
        self._accent_bar.pack(side="left", fill="y")

        body = tk.Frame(self, bg=COLORS["bg_surface"], padx=14, pady=10)
        body.pack(side="left", fill="both", expand=True)

        self._title_lbl = tk.Label(
            body,
            text=title.upper(),
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 8, "bold"),
            anchor="w",
        )
        self._title_lbl.pack(fill="x")

        self._value_lbl = tk.Label(
            body,
            text=initial_value,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=(FONT_FAMILY, 18, "bold"),
            anchor="w",
        )
        self._value_lbl.pack(fill="x", pady=(2, 0))

        self._sub_lbl = tk.Label(
            body,
            text=subtitle,
            bg=COLORS["bg_surface"],
            fg=accent_color,
            font=(FONT_FAMILY, 8),
            anchor="w",
        )
        self._sub_lbl.pack(fill="x")

    def set_value(self, value_text: str, subtitle: str | None = None, accent_color: str | None = None) -> None:
        """Update displayed KPI metric and optional subtitle/accent color."""
        self._value_lbl.configure(text=value_text)
        if subtitle is not None:
            self._sub_lbl.configure(text=subtitle)
        if accent_color is not None:
            self._accent_bar.configure(bg=accent_color)
            self._sub_lbl.configure(fg=accent_color)


class FillLevelControl(ttk.Frame):
    """Two-way synchronized tk.Scale + tk.Spinbox (0-100%) with live status badge."""

    def __init__(
        self,
        parent: tk.Misc,
        initial_value: int = 0,
        on_change: Callable[[int], None] | None = None,
    ) -> None:
        super().__init__(parent, style="Surface.TFrame")
        self._syncing = False
        self._on_change = on_change
        self._spin_var = tk.StringVar(value=str(initial_value))

        top_row = ttk.Frame(self, style="Surface.TFrame")
        top_row.pack(fill="x")

        self.scale = tk.Scale(
            top_row,
            from_=0,
            to=100,
            orient="horizontal",
            resolution=1,
            showvalue=False,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            troughcolor=COLORS["bg_elevated"],
            activebackground=COLORS["accent_blue"],
            highlightthickness=0,
            bd=0,
            sliderrelief="flat",
            command=self._from_scale,
        )
        self.scale.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.spinbox = tk.Spinbox(
            top_row,
            from_=0,
            to=100,
            width=5,
            textvariable=self._spin_var,
            command=self._from_spinbox,
            bg=COLORS["bg_elevated"],
            fg=COLORS["text_primary"],
            buttonbackground=COLORS["bg_hover"],
            insertbackground=COLORS["text_primary"],
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent_blue"],
            highlightthickness=1,
            relief="flat",
            font=(FONT_FAMILY, 10, "bold"),
            justify="center",
        )
        self.spinbox.pack(side="right")

        self.spinbox.bind("<KeyRelease>", self._on_spin_key)
        self.spinbox.bind("<FocusOut>", self._on_spin_focus_out)

        self.indicator_lbl = tk.Label(
            self,
            text="",
            font=(FONT_FAMILY, 8, "bold"),
            padx=8,
            pady=3,
            anchor="w",
        )
        self.indicator_lbl.pack(fill="x", pady=(4, 0))

        self.set_value(initial_value)

    def _update_indicator(self, value: int) -> None:
        label_text, fg_hex, bg_hex = get_fill_status_info(value)
        self.indicator_lbl.configure(text=label_text, fg=fg_hex, bg=bg_hex)
        self.scale.configure(activebackground=fg_hex)

    def _from_scale(self, raw_val: str) -> None:
        if self._syncing:
            return
        self._syncing = True
        try:
            val = max(0, min(100, int(float(raw_val))))
            self._spin_var.set(str(val))
            self._update_indicator(val)
            if self._on_change:
                self._on_change(val)
        finally:
            self._syncing = False

    def _from_spinbox(self) -> None:
        if self._syncing:
            return
        raw = self._spin_var.get().strip()
        try:
            val = max(0, min(100, int(raw)))
        except ValueError:
            return
        self._syncing = True
        try:
            self.scale.set(val)
            self._spin_var.set(str(val))
            self._update_indicator(val)
            if self._on_change:
                self._on_change(val)
        finally:
            self._syncing = False

    def _on_spin_key(self, _event: tk.Event[Any]) -> None:
        if self._syncing:
            return
        raw = self._spin_var.get().strip()
        if not raw:
            return
        try:
            val = int(raw)
        except ValueError:
            return
        if 0 <= val <= 100:
            self._syncing = True
            try:
                self.scale.set(val)
                self._update_indicator(val)
                if self._on_change:
                    self._on_change(val)
            finally:
                self._syncing = False

    def _on_spin_focus_out(self, _event: tk.Event[Any]) -> None:
        raw = self._spin_var.get().strip()
        try:
            val = int(raw)
        except ValueError:
            val = int(self.scale.get())
            self.set_value(val)
            return
        if 0 <= val <= 100:
            self.set_value(val)

    def set_value(self, value: int) -> None:
        """Programmatically set both Scale and Spinbox to a value in 0..100."""
        clamped = max(0, min(100, int(value)))
        self._syncing = True
        try:
            self.scale.set(clamped)
            self._spin_var.set(str(clamped))
            self._update_indicator(clamped)
        finally:
            self._syncing = False

    def get_value(self) -> int:
        """Validate and return integer fill percentage in [0, 100]."""
        raw = self._spin_var.get().strip()
        if not raw:
            raise ValueError("Fill percentage cannot be empty.")
        try:
            val = int(raw)
        except ValueError as exc:
            raise ValueError("Fill percentage must be a whole number between 0 and 100.") from exc
        if not (0 <= val <= 100):
            raise ValueError("Fill percentage must be between 0 and 100.")
        return val


class SortableTreeview(ttk.Frame):
    """Multi-column sortable ttk.Treeview with vertical & horizontal scrollbars."""

    def __init__(
        self,
        parent: tk.Misc,
        columns: list[tuple[str, str, int, str, bool]],
    ) -> None:
        """Create a sortable table.

        columns: list of (col_id, heading_text, width, anchor, is_numeric)
        """
        super().__init__(parent, style="Surface.TFrame")
        self._columns_meta = {c[0]: {"heading": c[1], "numeric": c[4]} for c in columns}
        self._sort_state: dict[str, bool] = {}

        col_ids = [c[0] for c in columns]
        self.tree = ttk.Treeview(
            self,
            columns=col_ids,
            show="headings",
            style="Civic.Treeview",
            selectmode="browse",
        )

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        for col_id, heading, width, anchor, _is_num in columns:
            self.tree.heading(
                col_id,
                text=heading,
                command=lambda c=col_id: self.sort_by_column(c),
            )
            self.tree.column(col_id, width=width, minwidth=max(55, width // 2), anchor=anchor)

        self.tree.tag_configure("even", background=COLORS["row_even"], foreground=COLORS["text_primary"])
        self.tree.tag_configure("odd", background=COLORS["row_odd"], foreground=COLORS["text_primary"])
        self.tree.tag_configure("critical", background=COLORS["row_critical_bg"], foreground=COLORS["row_critical_fg"])
        self.tree.tag_configure("completed", background=COLORS["row_completed_bg"], foreground=COLORS["row_completed_fg"])

    def clear(self) -> None:
        """Remove all rows from the Treeview."""
        for iid in self.tree.get_children():
            self.tree.delete(iid)

    def insert_row(self, values: tuple[Any, ...], tag: str = "even", iid: str | None = None) -> str:
        """Insert a single row with the specified tag."""
        return self.tree.insert("", "end", iid=iid, values=values, tags=(tag,))

    def get_selected_values(self) -> tuple[Any, ...] | None:
        """Return the tuple of values for the currently selected row, or None."""
        selection = self.tree.selection()
        if not selection:
            return None
        return tuple(self.tree.item(selection[0], "values"))

    def sort_by_column(self, col_id: str) -> None:
        """Sort rows ascending/descending by column, handling numeric strings cleanly."""
        reverse = self._sort_state.get(col_id, False)
        is_numeric = self._columns_meta[col_id]["numeric"]

        items = [(self.tree.set(iid, col_id), iid) for iid in self.tree.get_children("")]

        def sort_key(pair: tuple[str, str]) -> Any:
            raw = str(pair[0]).strip().rstrip("%").replace(",", "")
            if is_numeric:
                try:
                    return (0, float(raw))
                except ValueError:
                    return (1, raw.lower())
            return raw.lower()

        items.sort(key=sort_key, reverse=reverse)
        for index, (_val, iid) in enumerate(items):
            self.tree.move(iid, "", index)

        self._sort_state[col_id] = not reverse

        # Update heading arrows
        arrow = " ▼" if reverse else " ▲"
        for cid, meta in self._columns_meta.items():
            title = meta["heading"] + (arrow if cid == col_id else "")
            self.tree.heading(cid, text=title)
