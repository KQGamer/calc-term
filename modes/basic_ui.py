# basic_ui.py
# -----------
# Shared UI loop for basic binary operation modes (1-7).
# Each mode calls run_binary_mode() with its own function and labels.

import os

def _clear():
    os.system("cls" if os.name == "nt" else "clear")


def run_binary_mode(
    title   : str,
    func,
    label_a : str = "a",
    label_b : str = "b",
):
    """
    Generic loop for binary operation modes.

    Args:
        title:   Mode title shown at top, e.g. "ADDITION"
        func:    The operation function: (a, b) -> float
        label_a: Prompt label for first operand
        label_b: Prompt label for second operand

    Behavior:
        - Keeps history of all inputs and results
        - 'back' on any input → return to main menu
        - '0' on any input   → print Goodbye and exit program
        - Invalid number     → print error, re-prompt
    """
    _clear()
    print(f"--- {title} ---")
    print("Type 'back' to return to main menu.\n")

    history = []

    def _hprint(line):
        print(line)
        history.append(line)

    while True:
        # ── Input a ───────────────────────────────────────────
        a_raw = input(f"{label_a}: ").strip()

        if a_raw.lower() == "back":
            _clear()
            return

        try:
            a = float(a_raw)
        except ValueError:
            _hprint("Error: Invalid number")
            continue

        # ── Input b ───────────────────────────────────────────
        b_raw = input(f"{label_b}: ").strip()

        if b_raw.lower() == "back":
            _clear()
            return

        try:
            b = float(b_raw)
        except ValueError:
            _hprint("Error: Invalid number")
            continue

        # ── Calculate ─────────────────────────────────────────
        try:
            result = func(a, b)
        except Exception as e:
            history.append(f"{label_a}: {a_raw}")
            history.append(f"{label_b}: {b_raw}")
            _hprint(f"Error: {e}")
            print()
            continue

        history.append(f"{label_a}: {a_raw}")
        history.append(f"{label_b}: {b_raw}")
        _hprint(f"Result: {result}")
        print()
