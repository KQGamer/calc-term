# subsystem.py
# ------------
# CONST (Ctrl+7) and CONV (Ctrl+8) subsystems for Mode 9.
#
# Design:
#   - Each subsystem runs in a separate terminal environment
#     via prompt_toolkit's run_in_terminal().
#   - The expression loop is FROZEN while the subsystem is active.
#   - After the subsystem exits, the full history is REPRINTED
#     and the prompt is restored with the buffer unchanged.
#   - Pressing 0 at any menu level exits back to expression loop.

import os
from .const_table import CONST_GROUPS, CONST_VALUES
from .conv_table  import CONV_GROUPS
from .calc_eval   import CalcState


# ================================================================
# HELPERS
# ================================================================

def _clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _pick(prompt_text: str, options: list[str]) -> int:
    """
    Display a numbered menu and return the chosen 1-based index.
    Returns 0 if the user presses 0 (cancel).
    Returns -1 on invalid input (caller should re-prompt or ignore).
    """
    for i, opt in enumerate(options, 1):
        print(f"  {i}. {opt}")
    print("  0. Cancel")
    raw = input(f"{prompt_text}: ").strip()
    if raw == "0":
        return 0
    try:
        n = int(raw)
        if 1 <= n <= len(options):
            return n
    except ValueError:
        pass
    return -1   # invalid


# ================================================================
# CONST SUBSYSTEM (Ctrl+7)
# ================================================================

def const_environment() -> str | None:
    """
    Run the CONST menu in a frozen terminal environment.

    Returns:
        The numeric value string to insert into the buffer,
        or None if the user cancelled.
    """
    while True:
        _clear()
        print("=== CONST — Scientific Constants ===")

        # Level 1: choose group
        group_names = [g[0] for g in CONST_GROUPS]
        choice = _pick("Select group", group_names)

        if choice == 0:
            return None
        if choice == -1:
            continue

        group_name, entries = CONST_GROUPS[choice - 1]

        while True:
            _clear()
            print(f"=== CONST -> {group_name} ===")

            # Level 2: choose constant
            labels = [f"{sym:8}  {desc}" for sym, desc, _ in entries]
            pick2 = _pick("Select constant", labels)

            if pick2 == 0:
                break       # back to group menu
            if pick2 == -1:
                continue

            sym, desc, value = entries[pick2 - 1]

            # Format value for insertion into buffer
            # Use Python repr to preserve full precision

            _clear()
            print(f"  {sym} = {repr(value)}")
            print(f"  ({desc})")
            print()
            return sym


# ================================================================
# CONV SUBSYSTEM (Ctrl+8)
# ================================================================

def conv_environment() -> str | None:
    """
    Run the CONV menu.
    Inserts the func_name (e.g. "in->cm") into the expression buffer.
    The user writes: 10in->cm  which evaluates as  10 * 2.54

    Returns:
        func_name string to insert into buffer,
        or None if the user cancelled.
    """
    while True:
        _clear()
        print("=== CONV — Unit Conversion ===")
        print("  Select a conversion to insert into expression.")

        # Level 1: choose group
        group_names = [g[0] for g in CONV_GROUPS]
        choice = _pick("Select category", group_names)

        if choice == 0:
            return None
        if choice == -1:
            continue

        group_name, entries = CONV_GROUPS[choice - 1]

        while True:
            _clear()
            print(f"=== CONV -> {group_name} ===")

            # Level 2: choose conversion — show func_name
            labels = [f"{e[0]:16}  ({e[1]})" for e in entries]
            pick2 = _pick("Select conversion", labels)

            if pick2 == 0:
                break       # back to group menu
            if pick2 == -1:
                continue

            # Return func_name to insert into buffer
            func_name = entries[pick2 - 1][1]
            return func_name
