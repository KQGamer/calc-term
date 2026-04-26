# ui_menu.py
# ----------
# UI for Mode 6 — N-TH ROOT.

from modes.basic_ui import run_binary_mode
from modes.mode6.nth_root import nth_root


def nth_root_mode():
    """Entry point for Mode 6. Called by menu.py."""
    run_binary_mode(
        title   = "N-TH ROOT",
        func    = nth_root,
        label_a = "Enter a",
        label_b = "Enter n (root degree)",
    )
