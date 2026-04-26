# ui_menu.py
# ----------
# UI for Mode 5 — POWER.

from modes.basic_ui import run_binary_mode
from modes.mode5.power import power


def power_mode():
    """Entry point for Mode 5. Called by menu.py."""
    run_binary_mode(
        title   = "POWER",
        func    = power,
        label_a = "Enter a (base)",
        label_b = "Enter b (exponent)",
    )
