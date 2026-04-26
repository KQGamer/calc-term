# ui_menu.py
# ----------
# UI for Mode 4 — DIVISION.

from modes.basic_ui import run_binary_mode
from modes.mode4.divide import divide


def divide_mode():
    """Entry point for Mode 4. Called by menu.py."""
    run_binary_mode(
        title   = "DIVISION",
        func    = divide,
        label_a = "Enter a",
        label_b = "Enter b",
    )
