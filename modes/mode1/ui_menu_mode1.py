# ui_menu.py
# ----------
# UI for Mode 1 — ADDITION.

from modes.basic_ui import run_binary_mode
from modes.mode1.add import add


def add_mode():
    """Entry point for Mode 1. Called by menu.py."""
    run_binary_mode(
        title   = "ADDITION",
        func    = add,
        label_a = "Enter a",
        label_b = "Enter b",
    )
