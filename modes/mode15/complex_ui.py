# ui_menu.py
# ----------
# UI for Mode 15 — Complex mode.
# Extracted from main.py into a standalone module.

import os
from enum import Enum, auto

from prompt_toolkit             import PromptSession
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.application import run_in_terminal

import msvcrt

from .complex_calc   import evaluate, CalcState
from .complex_format import format_result

# Shared state — angle mode DEG by default (same as Casio)
calc_state = CalcState()


# ================================================================
# PART 1 — OPTN MENU
# ================================================================

class ComplexOpt(Enum):
    ARGUMENT      = auto()
    CONJUGATE     = auto()
    REAL_PART     = auto()
    IMAGINARY_PART= auto()
    TO_POLAR      = auto()
    TO_RECTANGULAR= auto()


OPTN_SYMBOL_MAP = {
    ComplexOpt.ARGUMENT      : "Arg(",
    ComplexOpt.CONJUGATE     : "Conjg(",
    ComplexOpt.REAL_PART     : "ReP(",
    ComplexOpt.IMAGINARY_PART: "ImP(",
    ComplexOpt.TO_POLAR      : " ▶ r ∠ θ",
    ComplexOpt.TO_RECTANGULAR: " ▶ a + bi",
}


def _clear():
    os.system("cls" if os.name == "nt" else "clear")


def _render_optn_ui():
    _clear()
    print("=== COMPLEX OPERATORS ===")
    print("1. Argument")
    print("2. Conjugate")
    print("3. Real Part")
    print("4. Imaginary Part")
    print("5. ▶ r ∠ θ")
    print("6. ▶ a + bi")
    print("0. Cancel")


def _optn_environment():
    _render_optn_ui()

    mapping = {
        b"1": ComplexOpt.ARGUMENT,
        b"2": ComplexOpt.CONJUGATE,
        b"3": ComplexOpt.REAL_PART,
        b"4": ComplexOpt.IMAGINARY_PART,
        b"5": ComplexOpt.TO_POLAR,
        b"6": ComplexOpt.TO_RECTANGULAR,
    }

    while True:
        ch = msvcrt.getch()
        if ch == b"0":
            return None
        if ch in mapping:
            return mapping[ch]


# ================================================================
# PART 2 — KEYBINDINGS
# ================================================================

kb = KeyBindings()

@kb.add("c-o")
def _(event):
    buf = event.app.current_buffer
    def run_optn():
        result = _optn_environment()
        _clear()
        if result is not None:
            buf.insert_text(OPTN_SYMBOL_MAP[result])
    run_in_terminal(run_optn)

@kb.add("_")
def _(event):
    event.app.current_buffer.insert_text("∠")

session = PromptSession(key_bindings=kb)


# ================================================================
# PART 3 — DISPLAY HELPERS
# ================================================================

def show_complex_ui():
    print("--- COMPLEX ---")
    print("Enter ~ to read the instruction")
    print("Enter 0 to exit Complex")
    print("Press Enter to start")


def show_instruction():
    print("--- COMPLEX INSTRUCTION ---")
    print()
    print(" BASICS:")
    print(" • 2+3i,  -1+0.5i,  i,  -i,  3i")
    print(" • i^2=-1,  i^4=1")
    print()
    print(" ARITHMETIC:")
    print(" • (2+3i)+(1-i)   =  3+2i")
    print(" • (2+3i)*(1-i)   =  5+i")
    print(" • (1+i)^2        =  2i")
    print(" • (1+i)/(1-i)    =  i")
    print()
    print(" FUNCTIONS:")
    print(" • abs(3+4i)=5      Arg(3+4i)=53.13")
    print(" • Conjg(3+4i)=3-4i")
    print(" • ReP(3+4i)=3      ImP(3+4i)=4")
    print(" • sqrt(-4)=2i      exp(pi*i)=-1")
    print(" • sin, cos, tan, ln, log, nCr, nPr ...")
    print()
    print(" POLAR FORM:")
    print(" • Press _ to type ∠")
    print(" • 3∠45            enter r∠θ directly")
    print(" • 3+4i ▶ r∠θ      convert to polar")
    print(" • 5∠53.13 ▶ a+bi  convert to rectangular")
    print()
    print(" OPTN MENU (Ctrl+O):")
    print("  1. Arg(    2. Conjg(")
    print("  3. ReP(    4. ImP(")
    print("  5. ▶ r∠θ   6. ▶ a+bi")
    print()
    print(" back  →  return to main menu")
    print(" exit  →  exit expression loop")
    print(" 0     →  close instructions")


# ================================================================
# PART 4 — PUBLIC ENTRY POINT
# ================================================================

def complex_mode():
    """Entry point for Mode 15. Called by main.py as complex_mode()."""
    while True:
        _clear()
        show_complex_ui()

        cmd = input().strip()

        if cmd == "0":
            _clear()
            return

        if cmd == "~":
            while True:
                _clear()
                show_instruction()
                if input().strip() == "0":
                    break
            continue

        if cmd == "":
            _clear()
            print("Complex mode active. Enter an expression.")

            history = []

            def _reprint():
                _clear()
                print("Complex mode active. Enter an expression.")
                for line in history:
                    print(line)

            def _hprint(line):
                print(line)
                history.append(line)

            # Patch Ctrl+O to reprint history after returning
            kb2 = KeyBindings()

            @kb2.add("c-o")
            def _(event):
                buf = event.app.current_buffer
                def run_optn():
                    result = _optn_environment()
                    _reprint()
                    if result is not None:
                        buf.insert_text(OPTN_SYMBOL_MAP[result])
                run_in_terminal(run_optn)

            @kb2.add("_")
            def _(event):
                event.app.current_buffer.insert_text("∠")

            local_session = PromptSession(key_bindings=kb2)

            while True:
                expr = local_session.prompt(">> ").strip()
                cmd_check = expr.lower()

                if "back" in cmd_check:
                    _clear()
                    return

                if expr == "":
                    continue

                history.append(f">> {expr}")

                try:
                    result  = evaluate(expr, calc_state)
                    display = format_result(result, calc_state)
                    _hprint(f"Result: {display}")
                except SyntaxError as e:
                    msg = str(e).replace("Syntax ERROR: ", "")
                    _hprint(f"Syntax ERROR: {msg}")
                except ValueError as e:
                    msg = str(e).replace("Math ERROR: ", "")
                    _hprint(f"Math ERROR: {msg}")
                except Exception as e:
                    _hprint(f"Math ERROR: {e}")
