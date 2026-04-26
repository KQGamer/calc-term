# ui_menu.py
# ----------
# UI for Mode 16 — Base-N Calculator.
# Supports: Dec, Hex, Bin, Oct with 32-bit word size.

import os
import re

from prompt_toolkit             import PromptSession
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.application import run_in_terminal

from .base_eval import evaluate


# ================================================================
# PART 1 — HELPERS
# ================================================================

def _clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


_VALID_BASES = ("DEC", "HEX", "BIN", "OCT")

_BASE_SWITCH = {
    "dec": "DEC",
    "hex": "HEX",
    "bin": "BIN",
    "oct": "OCT",
}

# Valid hex digits A-F (only accepted in HEX base)
_HEX_DIGITS = set("ABCDEF")

# Quick base conversion labels for result view loop
_VIEW_SWITCH = {
    "d": "DEC",
    "h": "HEX",
    "b": "BIN",
    "o": "OCT",
}


def _format_in_base(value: int, base: str) -> str:
    """Format an integer in the given base for display."""
    if base == "DEC":
        return str(value)
    if base == "HEX":
        if value < 0:
            # 32-bit 2's complement
            return format(value & 0xFFFFFFFF, 'X')
        return format(value, 'X')
    if base == "BIN":
        if value < 0:
            return format(value & 0xFFFFFFFF, 'b')
        return format(value, 'b')
    if base == "OCT":
        if value < 0:
            return format(value & 0xFFFFFFFF, 'o')
        return format(value, 'o')
    return str(value)


# ================================================================
# PART 2 — OPTN MENU (Ctrl+O)
# ================================================================

_OPTN_ITEMS = [
    ("1", "neg",  "neg "),
    ("2", "xnor", " xnor "),
    ("3", "and",  " and "),
    ("4", "or",   " or "),
    ("5", "not",  "not "),
    ("6", "xor",  " xor "),
    ("7", "d",    "d"),
    ("8", "h",    "h"),
    ("9", "b",    "b"),
    ("A", "o",    "o"),
]


def _optn_environment() -> str | None:
    """
    Display Ctrl+O operator menu.
    Returns the string to insert into buffer, or None if cancelled.
    """
    _clear()
    print("=== BASE-N OPERATORS ===")
    for key, label, _ in _OPTN_ITEMS:
        print(f"  {key}. {label}")
    print("  0. Cancel")

    while True:
        raw = input("Select: ").strip().upper()
        if raw == "0":
            return None
        for key, _, insert in _OPTN_ITEMS:
            if raw == key:
                return insert
        # Invalid — re-prompt silently


# ================================================================
# PART 3 — DISPLAY HELPERS
# ================================================================

def _show_main_menu(base: str) -> None:
    print("--- BASE-N ---")
    print(f" Base: {base}")
    print(" Press Enter to start")
    print(" Enter ~ for instructions")
    print(" Enter 0 to exit")


def _show_instruction() -> None:
    print("--- INSTRUCTIONS ---")
    print(" SWITCH BASE (type in expression loop):")
    print("  • dec  →  switch to Decimal")
    print("  • hex  →  switch to Hexadecimal")
    print("  • bin  →  switch to Binary")
    print("  • oct  →  switch to Octal")
    print()
    print(" OPERATORS:")
    print("  • +, -, *, /    →  arithmetic (integer division)")
    print("  • and           →  bitwise AND")
    print("  • or            →  bitwise OR")
    print("  • not           →  bitwise NOT (32-bit)")
    print("  • xor           →  bitwise XOR")
    print("  • xnor          →  bitwise XNOR")
    print("  • neg           →  2's complement negation")
    print()
    print(" HEX DIGITS (only valid in HEX mode):")
    print("  • A, B, C, D, E, F")
    print()
    print(" BASE PREFIXES (mixed-base expressions):")
    print("  • d10           →  decimal 10")
    print("  • hFF           →  hex FF")
    print("  • b1010         →  binary 1010")
    print("  • o17           →  octal 17")
    print()
    print(" MEMORY:")
    print("  • Ans           →  previous result")
    print()
    print(" SUBSYSTEM")
    print("  • Ctrl+O        →  operator menu")
    print()
    print(" Enter 0 to close instructions.")


# ================================================================
# PART 4 — EXPRESSION LOOP
# ================================================================

def _expression_loop(base: str) -> str:
    """
    Main input loop for Base-N mode.
    Returns the final base when the user exits.
    """
    ans     = 0
    history = []

    def _reprint():
        _clear()
        print(f"Base-N mode active. Type 'back' to exit.")
        for line in history:
            print(line)

    def _hprint(line):
        print(line)
        history.append(line)

    # Keybindings
    kb = KeyBindings()

    @kb.add("c-o")
    def _(event):
        buf = event.app.current_buffer
        def run_optn():
            result = _optn_environment()
            _reprint()
            if result is not None:
                buf.insert_text(result)
        run_in_terminal(run_optn)

    session = PromptSession(key_bindings=kb)

    while True:
        try:
            expr = session.prompt(f"[{base}] >> ").strip()
        except KeyboardInterrupt:
            continue
        except EOFError:
            break

        # --- Exit ---
        if expr.lower() == "back":
            _clear()
            return base

        # --- Blank ---
        if expr == "":
            continue

        # --- Base switching ---
        if expr.lower() in _BASE_SWITCH:
            base = _BASE_SWITCH[expr.lower()]
            _hprint(f"Base: {base}")
            continue

        # --- Record in history ---
        history.append(f"[{base}] >> {expr}")

        # --- Substitute Ans (case-insensitive) ---
        expr_subst = re.sub(r'(?i)\bAns\b', str(ans), expr)

        # --- Evaluate ---
        try:
            result_int = evaluate(expr_subst, base)
        except SyntaxError as e:
            msg = str(e).replace("Syntax ERROR: ", "")
            _hprint(f"Syntax ERROR: {msg}")
            continue
        except ValueError as e:
            msg = str(e).replace("Math ERROR: ", "")
            _hprint(f"Math ERROR: {msg}")
            continue
        except Exception as e:
            _hprint(f"Math ERROR: {e}")
            continue

        # --- Result view loop ---
        display = _format_in_base(result_int, base)
        _hprint(f"Result: {display}")
        ans = result_int

        # Allow d/b/o/h to view result in other bases; Enter to continue
        print("(d/h/b/o to convert | Enter: new expression)")
        while True:
            try:
                view_cmd = session.prompt(">> ").strip().lower()
            except (KeyboardInterrupt, EOFError):
                break
            
            if view_cmd == "":
                print("\033[1A\033[2K", end="")
                break
            
            if view_cmd in _VIEW_SWITCH:
                view_base = _VIEW_SWITCH[view_cmd]
                print(f"→ {_format_in_base(result_int, view_base)}")
            else:
                print("\033[1A\033[2K", end="")

    return base


# ================================================================
# PART 5 — PUBLIC ENTRY POINT
# ================================================================

def base_n_mode() -> None:
    """Entry point for Mode 16. Called by main.py."""
    base = "DEC"   # Always reset to Dec on entry

    while True:
        _clear()
        _show_main_menu(base)
        cmd = input().strip()

        if cmd == "0":
            _clear()
            return

        if cmd == "~":
            while True:
                _clear()
                _show_instruction()
                if input().strip() == "0":
                    break
            continue

        if cmd == "":
            _clear()
            print(f"Base-N mode active. Type 'back' to exit.")
            base = _expression_loop(base)
            return
