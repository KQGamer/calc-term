# ui_menu.py
# ----------
# UI for Mode 7 — PERCENT.

from modes.basic_ui import run_binary_mode
from modes.mode7.percent import percent


def percent_mode():
    """Entry point for Mode 7. Called by menu.py."""
    run_binary_mode(
        title   = "PERCENT",
        func    = percent,
        label_a = "Enter a",
        label_b = "Enter b",
    )
