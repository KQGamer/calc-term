# ui_menu.py
# ----------
# UI for Mode 3 — MULTIPLICATION.

from modes.basic_ui import run_binary_mode
from modes.mode3.multiply import multiply


def multiply_mode():
    """Entry point for Mode 3. Called by menu.py."""
    run_binary_mode(
        title   = "MULTIPLICATION",
        func    = multiply,
        label_a = "Enter a",
        label_b = "Enter b",
    )
