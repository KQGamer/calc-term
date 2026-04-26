# ui_menu.py
# ----------
# UI for Mode 9 — Calculate (Expression Calculator).
# Handles: main menu, instruction screen, expression loop.
# Integrated with calc_eval.py and calc_format.py.

import os
import re
import json
from pathlib import Path

from prompt_toolkit             import PromptSession
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.application import run_in_terminal

from .calc_eval   import evaluate, CalcState
from .calc_format import format_result
from .subsystem   import const_environment, conv_environment

# ================================================================
# PART 1 — ANGLE STATE (persist across sessions)
# Saved to state.json in the same folder as this file.
# ================================================================

_STATE_FILE = Path(__file__).parent / "state.json"

_VALID_ANGLE_MODES = ("DEG", "RAD", "GRA")


def _load_angle_mode() -> str:
    """Load angle mode from state.json. Default to DEG if not found."""
    try:
        data = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        mode = data.get("angle_mode", "DEG").upper()
        if mode in _VALID_ANGLE_MODES:
            return mode
    except Exception:
        pass
    return "DEG"


def _save_angle_mode(mode: str) -> None:
    """Save angle mode to state.json."""
    try:
        _STATE_FILE.write_text(
            json.dumps({"angle_mode": mode}, indent=2),
            encoding="utf-8"
        )
    except Exception:
        pass


# ================================================================
# PART 2 — DISPLAY HELPERS
# ================================================================

def _clear() -> None:
    """Clear the terminal screen (cross-platform)."""
    os.system("cls" if os.name == "nt" else "clear")


def _show_main_menu(angle_mode: str) -> None:
    """Print the Mode 9 entry screen."""
    print("--- EXPRESSION MODE ---")
    print(f"Angle: {angle_mode}")
    print("Press Enter to start")
    print("Enter ~ for instructions")
    print("Enter 0 to exit")


def _show_instruction() -> None:
    """Print the instruction screen."""
    print("--- INSTRUCTIONS ---")
    print()
    print(" BASICS:")
    print(" • 2+3, 4*5, 2^10, 10/4, -5")
    print(" • (2+3)*4, 2^(3+1)")
    print()
    print(" FUNCTIONS:")
    print(" • sin(30)  cos(60)  tan(45)")
    print(" • asin(1)  acos(0)  atan(1)")
    print(" • sinh(1)  cosh(0)  tanh(0)")
    print(" • sqrt(9)  cbrt(-8)  nrt(3,8)  abs(-5)")
    print(" • ln(2)  log10(100)  log(8,2)  exp(1)")
    print(" • Int(3.7)=3   Intg(-3.7)=-4   Rnd(x)")
    print(" • nCr(5,2)  nPr(5,2)  gcd(12,8)  lcm(4,6)")
    print(" • Ran#  RanInt(1,6)")
    print()
    print(" CONSTANTS:")
    print(" • pi  e")
    print(" • Scientific: NA, c0, mp, me, h, k, gn, t0 ...")
    print(" • (F7 to browse all 47 constants)")
    print()
    print(" ANS MEMORY:")
    print(" • Ans    → last result")
    print(" • Ans+1  → use in expression")
    print()
    print(" SCIENTIFIC NOTATION:")
    print(" • 1.5E3 = 1500;  2E-3 = 0.002")
    print()
    print(" ANGLE MODE (type in loop):")
    print(" • deg / rad / gra")
    print()
    print(" SPECIAL SYNTAX:")
    print(" • nrt(3,8)       → cube root of 8 = 2")
    print(" • 2_1/3          → mixed number = 7/3")
    print(" • 17/R3          → quotient=5, remainder=2")
    print(" • d/dx(x^2,3)    → derivative at x=3 = 6")
    print(" • integ(x^2,0,1) → definite integral = 0.333")
    print(" • sigma(x^2,1,5) → sum x=1 to 5 = 55")
    print(" • prod(x,1,5)    → product x=1 to 5 = 120")
    print(" • eng(5,u)       → 5 * 10^-6 = 5*10^-6")
    print(" • Pol(3,4)       → r=5, θ=53.13°")
    print(" • Rec(5,53.13)   → x=3, y=4")
    print()
    print(" UNIT CONVERSION (F8 to browse):")
    print(" • 10in->cm;  100C->F;  1kg->lb")
    print()
    print(" SUBSYSTEMS:")
    print(" • F7 → CONST — scientific constants")
    print(" • F8 → CONV  — unit conversion")
    print()
    print(" Type '0'  →  close instructions.")


# ================================================================
# PART 3 — EXPRESSION LOOP (placeholder — logic not yet built)
# ================================================================

def _expression_loop(angle_mode: str) -> str:
    """
    Main input loop. Accepts expressions, handles angle mode switching.
    Ctrl+7: CONST subsystem. Ctrl+8: CONV subsystem.
    History is reprinted after subsystem exits.
    Returns the final angle_mode when the user exits.
    """
    state   = CalcState(angle_mode)
    history = []   # printed lines — reprinted after subsystem

    def _reprint():
        _clear()
        for line in history:
            print(line)

    def _hprint(line):
        print(line)
        history.append(line)

    # Keybindings
    kb = KeyBindings()

    @kb.add("f7")   # Ctrl+7 -> CONST
    def _f8(event):
        buf = event.app.current_buffer
        def run_const():
            _clear()
            result = const_environment()
            _reprint()
            if result:
                buf.insert_text(result)
        run_in_terminal(run_const)

    @kb.add("f8")  # Ctrl+8 -> CONV
    def _f8(event):
        buf = event.app.current_buffer
        def run_conv():
            _clear()
            input_val = None
            try:
                raw = buf.text.strip()
                if raw:
                    input_val = float(raw)
            except ValueError:
                pass
            result = conv_environment()
            _reprint()
            if result:
                buf.insert_text(result)
        run_in_terminal(run_conv)

    session = PromptSession(key_bindings=kb)

    while True:
        try:
            expr = session.prompt(f"[{state.angle_mode}] >> ").strip()
        except KeyboardInterrupt:
            continue
        except EOFError:
            break

        # --- Exit ---
        if expr.lower() == "back":
            _clear()
            return state.angle_mode

        # --- Blank input: skip ---
        if expr == "":
            continue

        # --- Angle mode switching ---
        if expr.lower() in ("deg", "rad", "gra"):
            state.angle_mode = expr.upper()
            _save_angle_mode(state.angle_mode)
            _hprint(f"Angle mode: {state.angle_mode}")
            continue

        # --- Record input in history ---
        history.append(f"[{state.angle_mode}] >> {expr}")

        # --- Substitute Ans (case-insensitive) ---
        expr_subst = re.sub(r'(?i)\bAns\b', str(state.ans), expr)

        # --- Evaluate ---
        try:
            result  = evaluate(expr_subst, state)
            display = format_result(result, state)
            _hprint(f"Result: {display}")

            # Continuous random loop for Ran# and RanInt
            if re.match(r'(?i)^ran', expr_subst.strip()):
                print("\033[F\033[K", end="")
                _hprint("Press Enter for new number, 0 to stop.")
                while True:
                    cmd = input(">> ").strip()
                    if cmd == "0":
                        break
                    result  = evaluate(expr_subst, state)
                    display = format_result(result, state)
                    _hprint(f"Result: {display}")

        except SyntaxError as e:
            msg = str(e).replace("Syntax ERROR: ", "")
            _hprint(f"Syntax ERROR: {msg}")
        except ValueError as e:
            msg = str(e).replace("Math ERROR: ", "")
            _hprint(f"Math ERROR: {msg}")
        except Exception as e:
            _hprint(f"Math ERROR: {e}")


# ================================================================
# PART 4 — PUBLIC ENTRY POINT
# Called by main.py as expression_calculator()
# ================================================================

def expression_calculator() -> None:
    """
    Entry point for Mode 9 — Expression mode
    Mirrors the structure of complex_mode() in main.py.
    """
    angle_mode = _load_angle_mode()

    while True:
        _clear()
        _show_main_menu(angle_mode)

        cmd = input().strip()

        # --- Exit to main menu ---
        if cmd == "0":
            _clear()
            return

        # --- Instruction screen ---
        if cmd == "~":
            while True:
                _clear()
                _show_instruction()
                if input().strip() == "0":
                    break
            continue

        # --- Enter expression loop ---
        if cmd == "":
            _clear()
            print(f"Expression mode active. Type 'back' to exit.")
            angle_mode = _expression_loop(angle_mode)
            return
