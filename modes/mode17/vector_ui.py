# vector_ui.py
# -------------
# Mode 17 — Vector (Casio fx-580VN X simulator)
#
# ARCHITECTURE REVOLUTION:
# The run_vertical_vector_editor() has been completely rebuilt using
# prompt_toolkit.Application with real-time feedback and free navigation.
# This is a STANDALONE function that can be called from run_in_terminal()
# by wrapping it properly (see usage notes below).

import os
import json
from pathlib import Path
from enum import Enum
from typing import Optional

from prompt_toolkit             import PromptSession
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.application import run_in_terminal

# ================================================================
# PATHS & CONSTANTS
# ================================================================

_STATE_FILE  = Path(__file__).parent / "state.json"
_VECTOR_FILE = Path(__file__).parent / "vector_value.json"

_VALID_ANGLE_MODES = ("DEG", "RAD", "GRA")
_VECTOR_NAMES      = ("VctA", "VctB", "VctC", "VctD")
_DIM_LABELS        = ["x", "y", "z"]


# ================================================================
# ENUMS
# ================================================================

class VectorID(Enum):
    VCTA   = "VctA"
    VCTB   = "VctB"
    VCTC   = "VctC"
    VCTD   = "VctD"
    VCTANS = "VctAns"


class VectorOp(Enum):
    DOT   = "•"
    CROSS = "×"
    ANGLE = "Angle("
    UNIT  = "UnitV("
    ABS   = "Abs("


# ================================================================
# STATE I/O
# ================================================================

def load_angle_mode() -> str:
    try:
        data = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        mode = data.get("angle_mode", "DEG").upper()
        if mode in _VALID_ANGLE_MODES:
            return mode
    except Exception:
        pass
    return "DEG"


def save_angle_mode(mode: str) -> None:
    try:
        data = {}
        if _STATE_FILE.exists():
            data = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        data["angle_mode"] = mode
        _STATE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


def load_vectors() -> dict:
    try:
        data = json.loads(_VECTOR_FILE.read_text(encoding="utf-8"))
        return {name: data.get(name) for name in _VECTOR_NAMES}
    except Exception:
        return {name: None for name in _VECTOR_NAMES}


def save_vector_data(vct_name: str, values: list) -> None:
    data = {}
    if _VECTOR_FILE.exists():
        try:
            data = json.loads(_VECTOR_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    data[vct_name] = values
    _VECTOR_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


# ================================================================
# UTILITIES
# ================================================================

def clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _fmt_scalar(v: float) -> str:
    c = round(v, 10)
    i = int(c)
    return str(i) if c == i else str(c)


def _fmt_vector(vec: list) -> str:
    return "[" + ", ".join(_fmt_scalar(float(x)) for x in vec) + "]"


# ================================================================
# DISPLAY
# ================================================================

def show_main_menu(angle_mode: str) -> None:
    print("--- VECTOR ---")
    print(f"Angle: {angle_mode}")
    print("Press Enter to start")
    print("Enter ~ for instructions")
    print("Enter 0 to exit")


def show_instruction() -> None:
    print("--- INSTRUCTIONS ---")
    print()
    print("1. Data Definition")
    print("• Press Ctrl+O to Define or Edit vectors (VctA to VctD).")
    print("• Dimensions: 2D (x, y) or 3D (x, y, z).")
    print("• Auto-Zero: empty cell defaults to 0.")
    print()
    print("2. Basic Arithmetic")
    print("• Addition, subtraction, scalar multiplication.")
    print("• Example: 2VctA + 3VctB or sin(30)VctA")
    print()
    print("3. Vector Operations")
    print("• Dot product  : VctA•VctB or Dot(VctA, VctB)")
    print("• Cross product: VctA×VctB or Cross(VctA, VctB) [3D only]")
    print("• Magnitude    : Abs(VctA)")
    print("• Unit vector  : UnitV(VctA)")
    print("• Angle        : Angle(VctA, VctB)")
    print()
    print("4. Storage")
    print("• Vector results → VctAns  (RAM only, cleared on exit)")
    print("• Scalar results → Ans     (saved to state.json)")
    print()
    print("5. Controls")
    print("• Ctrl+O : OPTN menu")
    print("• back   : return to Vector start screen")
    print("• deg/rad/gra : switch angle mode")
    print()
    print("Type '0' to close instructions.")


# ================================================================
# VECTOR EDITOR  (readchar — arrow keys, Enter, Ctrl+A)
# ================================================================
# Uses `readchar` to read keystrokes one-by-one — zero asyncio,
# zero event-loop conflict, safe inside run_in_terminal().
#
# Controls:
#   Up / Down arrow  — move cursor between cells
#   Enter            — confirm cell, move to next
#   Backspace        — delete last character
#   Ctrl+A           — save immediately
#   Escape           — cancel

import readchar as _rc

def _editor_render(vct_name: str, cells: list, idx: int, buf: str, err: str) -> None:
    """
    Redraw the entire editor screen.
    cells  — list of confirmed float strings (or "" if not yet set)
    idx    — index of the active cell
    buf    — text being typed in the current cell
    err    — one-line error message (empty = no error)
    """
    clear()

    # ── Header preview ──────────────────────────────────────────
    preview = []
    for i, v in enumerate(cells):
        preview.append(buf if i == idx else (v or "0"))
    print(f"╔══════════════════════════════════════════════════════════╗")
    print(f"║                  EDIT VECTOR  [{vct_name}]                     ║")
    print(f"╚══════════════════════════════════════════════════════════╝")
    print(f"Preview: [{', '.join(preview)}]")
    print("────────────────────────────────────────────────────────────")
    # ── Cell rows ────────────────────────────────────────────────
    for i, label in enumerate(_DIM_LABELS[:len(cells)]):
        if i == idx:
            # Active cell: show typed buffer with cursor block
            display = buf + "█"
            print(f"► {vct_name}[{label}] : {display}")
        else:
            display = cells[i] or "0"
            print(f"  {vct_name}[{label}] : {display}")
    print("────────────────────────────────────────────────────────────")

    # ── Footer ───────────────────────────────────────────────────
    if err:
        print(f"⚠ Error: {err}")
    else:
        print("[↑↓: Navigate] [Enter: Confirm] [Ctrl+A: Save] [Esc: Cancel]")


def _eval_cell_expr(raw: str, angle_mode: str = "DEG") -> tuple:
    """
    Evaluate a cell expression string using VectorParser.
    Returns (float_value, "") on success or (None, error_message) on failure.
    Scalar-only: nếu kết quả là vector thì báo lỗi.
    """
    from .vector_engine import VectorParser, SyntaxERROR, MathERROR, UndefinedERROR, DimensionERROR
    s = raw.strip()
    if not s:
        return 0.0, ""
    try:
        parser = VectorParser()
        result = parser.evaluate(s, angle_mode)
        if isinstance(result, list):
            return None, "Cell value must be a scalar, not a vector"
        return float(result), ""
    except (SyntaxERROR, MathERROR, UndefinedERROR, DimensionERROR) as exc:
        # Strip the "Xxx ERROR: " prefix for compact display in editor
        return None, str(exc).split(": ", 1)[-1]
    except Exception as exc:
        return None, str(exc)


def run_vertical_vector_editor(vct_name: str, dim: int, angle_mode: str = "DEG") -> Optional[list]:
    """
    Arrow-key vector cell editor.
    Returns list[float] on Ctrl+A save, None on Escape/cancel.
    Zero asyncio — safe inside run_in_terminal().
    """
    # Seed with existing values when dim matches
    existing = load_vectors().get(vct_name)
    if existing and len(existing) == dim:
        cells = [_fmt_scalar(float(v)) for v in existing]
    else:
        cells = [""] * dim

    idx = 0       # active cell index
    buf = cells[idx]   # text being edited in the active cell
    err = ""

    while True:
        _editor_render(vct_name, cells, idx, buf, err)
        err = ""   # clear after each render

        key = _rc.readkey()

        # ── Ctrl+A → save immediately ────────────────────────────
        if key == _rc.key.CTRL_A:
            # Evaluate the buffer of the currently active cell first
            val, msg = _eval_cell_expr(buf, angle_mode)
            if msg:
                err = msg
                continue
            cells[idx] = _fmt_scalar(val)

            # Evaluate all cells to floats
            result = []
            for i, c in enumerate(cells):
                v, m = _eval_cell_expr(c, angle_mode)
                if m:
                    err = f"Cell {_DIM_LABELS[i] if i < 3 else i}: {m}"
                    idx = i
                    buf = cells[i]
                    break
                result.append(v)
            else:
                return result   # success
            continue

        # ── Escape → cancel ──────────────────────────────────────
        if key == getattr(_rc.key, "ESCAPE", "\x1b"):
            return None

        # ── Enter → confirm cell, move down ─────────────────────
        if key == _rc.key.ENTER:
            val, msg = _eval_cell_expr(buf, angle_mode)
            if msg:
                err = msg
                continue
            cells[idx] = _fmt_scalar(val)
            if idx < dim - 1:
                idx += 1
            buf = cells[idx]   # pre-fill next cell's current value
            # on last cell, Enter stays (user uses Ctrl+A to save)
            continue

        # ── Down arrow → move down (save current buf) ────────────
        if key == _rc.key.DOWN:
            val, msg = _eval_cell_expr(buf, angle_mode)
            if msg:
                err = msg
                continue
            cells[idx] = _fmt_scalar(val)
            if idx < dim - 1:
                idx += 1
                buf = cells[idx]
            continue

        # ── Up arrow → move up (save current buf) ────────────────
        if key == _rc.key.UP:
            val, msg = _eval_cell_expr(buf, angle_mode)
            if msg:
                err = msg
                continue
            cells[idx] = _fmt_scalar(val)
            if idx > 0:
                idx -= 1
                buf = cells[idx]
            continue

        # ── Backspace ────────────────────────────────────────────
        if key in (_rc.key.BACKSPACE, "\x08"):
            buf = buf[:-1]
            continue

        # ── Printable character → append to buffer ───────────────
        if key.isprintable() and len(key) == 1:
            buf += key
            continue


# ================================================================
# HELPER FOR EXISTING CODE COMPATIBILITY
# ================================================================

def _eval_cells(vct_name: str, vals: list, angle_mode: str = "DEG") -> Optional[list]:
    """Convert list of float-string cells to list[float]."""
    results = []
    for i, v in enumerate(vals):
        fv, msg = _eval_cell_expr(str(v), angle_mode)
        if msg:
            print(f"Error in {vct_name}[{_DIM_LABELS[i] if i < 3 else i}]: {msg}")
            return None
        results.append(fv)
    return results


# ================================================================
# DEFINE VECTOR FLOW (synchronous)
# ================================================================

def start_vector_definition_flow() -> None:
    """
    Define a new vector's dimension and values.
    SYNCHRONOUS — safe to call from run_in_terminal().
    """
    clear()
    print("--- Define Vector ---")
    for i, name in enumerate(_VECTOR_NAMES, start=1):
        print(f"{i}: {name}")
    print("0: Cancel")
    choice = input(">> ").strip()

    if choice == "0":
        return

    idx_map = {"1": "VctA", "2": "VctB", "3": "VctC", "4": "VctD"}
    if choice not in idx_map:
        return

    name = idx_map[choice]

    clear()
    print(f"Define {name}")
    print("1: 2D (x, y)")
    print("2: 3D (x, y, z)")
    print("0: Cancel")
    dim_choice = input(">> ").strip()

    if dim_choice == "0":
        return

    dim = {"1": 2, "2": 3}.get(dim_choice)
    if dim is None:
        return

    # Call the Pure Freedom editor
    vals = run_vertical_vector_editor(name, dim, angle_mode=load_angle_mode())
    if vals is not None:
        save_vector_data(name, vals)
        clear()
        print(f"{name} = {_fmt_vector(vals)}")
        print("Saved.")
        input("Press Enter to continue...")


# ================================================================
# EDIT VECTOR FLOW (synchronous)
# ================================================================

def start_vector_edit_flow() -> None:
    """
    Edit an existing vector's values (dimension locked).
    SYNCHRONOUS — safe to call from run_in_terminal().
    """
    vectors = load_vectors()

    while True:
        clear()
        print("--- Edit Vector ---")
        for i, name in enumerate(_VECTOR_NAMES, start=1):
            vec = vectors.get(name)
            status = _fmt_vector(vec) if vec else "undefined"
            print(f"{i}: {name} = {status}")
        print("0: Cancel")
        choice = input(">> ").strip()

        if choice == "0":
            return

        idx_map = {"1": "VctA", "2": "VctB", "3": "VctC", "4": "VctD"}
        if choice not in idx_map:
            continue

        name = idx_map[choice]
        vec  = vectors.get(name)

        if vec is None:
            clear()
            print(f"Dimension ERROR: {name} is undefined.")
            print("Use 'Define Vector' (option 1) first.")
            input("Press Enter to continue...")
            return

        dim  = len(vec)
        vals = run_vertical_vector_editor(name, dim, angle_mode=load_angle_mode())
        if vals is not None:
            save_vector_data(name, vals)
            clear()
            print(f"{name} = {_fmt_vector(vals)}")
            print("Saved.")
            input("Press Enter to continue...")
        return


# ================================================================
# OPTN MENU (synchronous)
# ================================================================

_OPTN_INSERTION_MAP = {
    "4": VectorID.VCTANS.value,
    "5": VectorID.VCTA.value,
    "6": VectorID.VCTB.value,
    "7": VectorID.VCTC.value,
    "8": VectorID.VCTD.value,
    "9": VectorOp.DOT.value,
    "A": VectorOp.CROSS.value,
    "B": VectorOp.ANGLE.value,
    "C": VectorOp.UNIT.value,
    "D": VectorOp.ABS.value,
}


def vector_optn_menu() -> str:
    """
    OPTN menu hub.  Returns a token string to insert into the prompt buffer,
    or "" for actions that don't insert text.
    SYNCHRONOUS — called directly inside run_in_terminal().
    """
    clear()
    print("--- VECTOR OPTN ---")
    print("1: Define Vector      2: Edit Vector")
    print("──────────────────────────────────────")
    print("3: VctCalc            4: VctAns")
    print(f"5: {VectorID.VCTA.value}               6: {VectorID.VCTB.value}")
    print(f"7: {VectorID.VCTC.value}               8: {VectorID.VCTD.value}")
    print("──────────────────────────────────────")
    print("9: • (Dot)            A: × (Cross)")
    print("B: Angle              C: Unit Vector")
    print("D: Abs                0: Cancel")

    choice = input(">> ").strip().upper()

    if choice == "0" or choice == "3":
        return ""

    if choice == "1":
        start_vector_definition_flow()
        return ""

    if choice == "2":
        start_vector_edit_flow()
        return ""

    return _OPTN_INSERTION_MAP.get(choice, "")


# ================================================================
# EXPRESSION LOOP
# ================================================================

def _vector_expression_loop(angle_mode: str) -> str:
    """
    Main calculation loop for Vector Mode.
    Returns the (possibly updated) angle_mode when user exits.

    Ctrl+O  → OPTN menu (token inserted into buffer)
    back    → return to Vector start screen
    deg/rad/gra → switch angle mode
    """
    from .vector_engine import (
        VectorParser, SyntaxERROR, DimensionERROR, MathERROR, UndefinedERROR,
    )

    history  = []
    vct_ans  = None   # RAM-only: list[float] | None
    parser   = VectorParser()

    def _reprint():
        clear()
        for line in history:
            print(line)

    def _hprint(line: str):
        print(line)
        history.append(line)

    # ── Key bindings ──────────────────────────────────────────────
    kb = KeyBindings()

    @kb.add("c-o")
    def _optn(event):
        """
        Ctrl + O handler.
        run_in_terminal() suspends the prompt, runs our sync function
        in the terminal, then restores the prompt.
        No async / no nested event loop needed.
        """
        buf = event.app.current_buffer

        def _run_optn_sync():
            token = vector_optn_menu()
            _reprint()          # redraw history after OPTN clears screen
            if token:
                buf.insert_text(token)

        run_in_terminal(_run_optn_sync)

    # ── Session ───────────────────────────────────────────────────
    session = PromptSession(key_bindings=kb)

    while True:
        # Show compact status line above prompt
        _status = (
            f" VctAns = {_fmt_vector(vct_ans)}" if vct_ans else ""
        )
        prompt_str = f"[{angle_mode}] >> "

        try:
            expr = session.prompt(prompt_str).strip()
        except (KeyboardInterrupt, EOFError):
            break

        # ── Exit ──────────────────────────────────────────────────
        if expr.lower() == "back":
            clear()
            return None

        if expr == "":
            continue

        # ── Angle mode toggle ─────────────────────────────────────
        if expr.lower() in ("deg", "rad", "gra"):
            angle_mode = expr.upper()
            save_angle_mode(angle_mode)
            _hprint(f"Angle mode: {angle_mode}")
            continue

        # ── Record input ──────────────────────────────────────────
        history.append(f"[{angle_mode}] >> {expr}")

        # ── Evaluate ──────────────────────────────────────────────
        try:
            result = parser.evaluate(expr, angle_mode, vct_ans=vct_ans)
        except (SyntaxERROR, DimensionERROR, MathERROR, UndefinedERROR) as exc:
            _hprint(f"{exc}")
            continue
        except Exception as exc:
            _hprint(f"Error: {exc}")
            continue

        vct_ans = parser.last_vct_ans
        _hprint(f"{parser.fmt(result)}")

    return angle_mode


# ================================================================
# ENTRY POINT
# ================================================================

def vector_mode() -> None:
    """Entry point for Mode 17. Called by menu.py."""
    angle_mode = load_angle_mode()

    while True:
        clear()
        show_main_menu(angle_mode)

        cmd = input().strip()

        if cmd == "0":
            clear()
            return

        if cmd == "~":
            while True:
                clear()
                show_instruction()
                if input().strip() == "0":
                    break
            continue

        if cmd == "":
            clear()
            print("Vector mode active. Type 'back' to exit.")
            result = _vector_expression_loop(angle_mode)
            
            if result is None:
                clear()
                return 
            
            angle_mode = result
