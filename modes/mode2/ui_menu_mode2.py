# ui_menu.py
# ----------
# UI for Mode 2 — SUBTRACTION.

from modes.basic_ui import run_binary_mode
from modes.mode2.subtract import subtract


def subtract_mode():
    """Entry point for Mode 2. Called by menu.py."""
    run_binary_mode(
        title   = "SUBTRACTION",
        func    = subtract,
        label_a = "Enter a",
        label_b = "Enter b",
    )
