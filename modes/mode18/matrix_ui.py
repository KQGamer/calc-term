# matrix_ui.py
# -------------
# Mode 18 — Matrix (Casio fx-580VN X simulator)
#
# Architecture mirrors vector_ui.py:
#   readchar  → real-time arrow-key navigation in the grid editor
#   prompt_toolkit PromptSession + KeyBindings → expression loop
#   run_in_terminal() → bridges sync editor into async prompt safely
#
# Matrix editor supports all 16 grid layouts (1–4 rows × 1–4 cols).
# Cursor moves freely with arrow keys; Enter advances right then down.

import os
import json
from pathlib import Path
from enum import Enum
from typing import Optional

from prompt_toolkit             import PromptSession
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.application import run_in_terminal

import readchar as _rc

# ================================================================
# PATHS & CONSTANTS
# ================================================================

_STATE_FILE  = Path(__file__).parent / "state.json"
_MATRIX_FILE = Path(__file__).parent / "matrix_value.json"

_VALID_ANGLE_MODES = ("DEG", "RAD", "GRA")
_MATRIX_NAMES      = ("MatA", "MatB", "MatC", "MatD")


# ================================================================
# ENUMS
# ================================================================

class MatrixID(Enum):
    MATA   = "MatA"
    MATB   = "MatB"
    MATC   = "MatC"
    MATD   = "MatD"
    MATANS = "MatAns"


class MatrixFunc(Enum):
    DET      = "Det("
    TRN      = "Trn("
    INV      = "Inv("
    IDENTITY = "Identity("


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


def load_matrices() -> dict:
    try:
        data = json.loads(_MATRIX_FILE.read_text(encoding="utf-8"))
        return {name: data.get(name) for name in _MATRIX_NAMES}
    except Exception:
        return {name: None for name in _MATRIX_NAMES}


def save_matrix_data(mat_name: str, values: list[list]) -> None:
    data = {}
    if _MATRIX_FILE.exists():
        try:
            data = json.loads(_MATRIX_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    data[mat_name] = values
    _MATRIX_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


# ================================================================
# UTILITIES
# ================================================================

def clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _fmt_val(v: float) -> str:
    """Format a single matrix element — 10 sig-fig, strip trailing zeros."""
    if v != v:          # NaN
        return "NaN"
    if v == float("inf"):
        return "∞"
    if v == float("-inf"):
        return "-∞"
    # Use 10.10g: up to 10 significant digits, no trailing zeros
    s = f"{v:.10g}"
    return s


def _fmt_matrix_aligned(mat: list[list]) -> list[str]:
    """
    Return a list of printable lines for a matrix, columns right-aligned.
    Example (2×2):
        [  -2    1  ]
        [ 1.5  -0.5 ]
    """
    if not mat:
        return ["(empty)"]
    rows = len(mat)
    cols = len(mat[0])
    # Build string table
    table = [[_fmt_val(mat[r][c]) for c in range(cols)] for r in range(rows)]
    # Column widths
    col_w = [max(len(table[r][c]) for r in range(rows)) for c in range(cols)]
    lines = []
    for r in range(rows):
        cells = "  ".join(table[r][c].rjust(col_w[c]) for c in range(cols))
        lines.append(f"[ {cells} ]")
    return lines


def _mat_summary(mat: list[list]) -> str:
    """One-line summary for menus: e.g. '2×3 matrix'."""
    if mat is None:
        return "undefined"
    r, c = len(mat), len(mat[0]) if mat else 0
    return f"{r}×{c}"


# ================================================================
# CELL EXPRESSION EVALUATOR
# ================================================================

def _eval_cell_expr(raw: str, angle_mode: str = "DEG") -> tuple:
    """
    Evaluate a cell expression. Returns (float, "") or (None, error_msg).
    Scalars only — rejects vector/matrix results.
    """
    from .matrix_engine import MatrixParser, SyntaxERROR, MathERROR, UndefinedERROR, DimensionERROR
    s = raw.strip()
    if not s:
        return 0.0, ""
    try:
        parser = MatrixParser()
        result = parser.evaluate(s, angle_mode)
        if isinstance(result, list):
            return None, "Cell value must be a scalar"
        return float(result), ""
    except (SyntaxERROR, MathERROR, UndefinedERROR, DimensionERROR) as exc:
        return None, str(exc).split(": ", 1)[-1]
    except Exception as exc:
        return None, str(exc)


# ================================================================
# GRID EDITOR  (readchar — arrow keys, Enter, Ctrl+A, Escape)
# ================================================================
#
# Layout (example 3×2, cursor at row=1, col=0):
#
#   ╔══════════════════════════════════════╗
#   ║         EDIT MATRIX  [MatA]  3×2     ║
#   ╚══════════════════════════════════════╝
#   Preview:
#   [  1    2  ]
#   [  3    4  ]    ← row 1, no highlight
#   [  5    6  ]
#   ────────────────────────────────────
#        [1]    [2]
#    [0]  1      2
#  ► [1]  3█     4      ← active row, active cell has █ cursor
#    [2]  5      6
#   ────────────────────────────────────
#   [↑↓←→: Navigate] [Enter: Next] [Ctrl+A: Save] [Esc: Cancel]

def _grid_render(
    mat_name: str,
    rows: int, cols: int,
    cells: list[list[str]],   # [rows][cols] confirmed string values
    cur_r: int, cur_c: int,
    buf: str,
    err: str,
) -> None:
    """Redraw the full editor screen."""
    clear()

    # ── Header ───────────────────────────────────────────────────
    title = f"EDIT MATRIX  [{mat_name}]  {rows}×{cols}"
    bar   = "═" * (len(title) + 4)
    print(f"╔{bar}╗")
    print(f"║  {title}  ║")
    print(f"╚{bar}╝")

    # ── Preview (render current state including live buffer) ──────
    print("Preview:")
    preview_mat = []
    for r in range(rows):
        row_vals = []
        for c in range(cols):
            if r == cur_r and c == cur_c:
                s = buf if buf != "" else "0"
            else:
                s = cells[r][c] if cells[r][c] != "" else "0"
            try:
                row_vals.append(float(s))
            except ValueError:
                row_vals.append(0.0)
        preview_mat.append(row_vals)
    for line in _fmt_matrix_aligned(preview_mat):
        print(f"  {line}")

    print("─" * 44)

    # ── Grid ─────────────────────────────────────────────────────
    # Column header
    col_header = "        " + "".join(f" [{c+1}]      " for c in range(cols))
    print(col_header)

    for r in range(rows):
        # Row prefix: ►[r] for active row, else  [r]
        prefix = f"► [{r+1}]" if r == cur_r else f"  [{r+1}]"
        cells_str = ""
        for c in range(cols):
            if r == cur_r and c == cur_c:
                # Active cell: show buffer with block cursor
                display = (buf + "█") if buf != "" else "█"
                # Highlight active cell with angle brackets
                cell_display = f" > {display} < "
            else:
                val = cells[r][c] if cells[r][c] != "" else "0"
                cell_display = f"   {val}    "
            cells_str += f"  {cell_display}"
        print(f"{prefix}{cells_str}")

    print("─" * 44)

    # ── Footer ───────────────────────────────────────────────────
    if err:
        print(f"⚠  {err}")
    else:
        print("[↑↓←→: Move]  [Enter: Next]  [Ctrl+A: Save]  [Esc: Cancel]")


def run_matrix_editor(
    mat_name: str,
    rows: int,
    cols: int,
    angle_mode: str = "DEG",
) -> Optional[list[list[float]]]:
    """
    Interactive grid editor for a matrix.
    Returns list[list[float]] on Ctrl+A save, None on Escape/cancel.
    Zero asyncio — safe inside run_in_terminal().

    Navigation:
      ← → ↑ ↓   move cursor (clamped at borders)
      Enter       confirm cell, advance right then down (like Casio)
      Backspace   delete last char in buffer
      Ctrl+A      save all cells
      Escape      cancel without saving
    """
    # Seed with existing values if dimensions match
    existing = load_matrices().get(mat_name)
    if (existing
            and len(existing) == rows
            and all(len(row) == cols for row in existing)):
        cells = [[_fmt_val(float(v)) for v in row] for row in existing]
    else:
        cells = [[""] * cols for _ in range(rows)]

    cur_r, cur_c = 0, 0
    buf = cells[cur_r][cur_c]   # live edit buffer for active cell
    err = ""

    def _next_cell() -> tuple[int, int]:
        """Advance cursor right, then wrap to next row."""
        nc = cur_c + 1
        nr = cur_r
        if nc >= cols:
            nc = 0
            nr = cur_r + 1
        if nr >= rows:
            nr = rows - 1   # stay on last cell instead of overflow
            nc = cols - 1
        return nr, nc

    def _commit_buf() -> tuple[bool, str]:
        """Validate and commit buf into cells[cur_r][cur_c]. Returns (ok, err)."""
        val, msg = _eval_cell_expr(buf, angle_mode)
        if msg:
            return False, msg
        cells[cur_r][cur_c] = _fmt_val(val)
        return True, ""

    def _collect_all() -> Optional[list[list[float]]]:
        """Evaluate every cell to float. Returns matrix or None on error."""
        result = []
        for r in range(rows):
            row_vals = []
            for c in range(cols):
                raw = cells[r][c]
                val, msg = _eval_cell_expr(raw, angle_mode)
                if msg:
                    return None, f"[{r}][{c}]: {msg}"
                row_vals.append(val)
            result.append(row_vals)
        return result, ""

    while True:
        _grid_render(mat_name, rows, cols, cells, cur_r, cur_c, buf, err)
        err = ""

        key = _rc.readkey()

        # ── Ctrl+A → save ─────────────────────────────────────────
        if key == _rc.key.CTRL_A:
            ok, msg = _commit_buf()
            if not ok:
                err = msg
                continue
            mat, msg = _collect_all()
            if msg:
                err = msg
                continue
            return mat

        # ── Escape → cancel ───────────────────────────────────────
        if key == getattr(_rc.key, "ESCAPE", "\x1b"):
            return None

        # ── Enter → confirm + advance ─────────────────────────────
        if key == _rc.key.ENTER:
            ok, msg = _commit_buf()
            if not ok:
                err = msg
                continue
            nr, nc = _next_cell()
            cur_r, cur_c = nr, nc
            buf = cells[cur_r][cur_c]
            continue

        # ── Arrow keys ────────────────────────────────────────────
        if key == _rc.key.RIGHT:
            ok, msg = _commit_buf()
            if not ok:
                err = msg
                continue
            if cur_c < cols - 1:
                cur_c += 1
            buf = cells[cur_r][cur_c]
            continue

        if key == _rc.key.LEFT:
            ok, msg = _commit_buf()
            if not ok:
                err = msg
                continue
            if cur_c > 0:
                cur_c -= 1
            buf = cells[cur_r][cur_c]
            continue

        if key == _rc.key.DOWN:
            ok, msg = _commit_buf()
            if not ok:
                err = msg
                continue
            if cur_r < rows - 1:
                cur_r += 1
            buf = cells[cur_r][cur_c]
            continue

        if key == _rc.key.UP:
            ok, msg = _commit_buf()
            if not ok:
                err = msg
                continue
            if cur_r > 0:
                cur_r -= 1
            buf = cells[cur_r][cur_c]
            continue

        # ── Backspace ─────────────────────────────────────────────
        if key in (_rc.key.BACKSPACE, "\x08"):
            buf = buf[:-1]
            continue

        # ── Digit / minus / dot → start fresh or append ──────────
        if key.isprintable() and len(key) == 1:
            # If buf still holds the old confirmed value and user
            # presses a digit or '-', clear it first (in-place edit)
            if buf == cells[cur_r][cur_c] and buf != "":
                if key in "0123456789-":
                    buf = key
                else:
                    buf += key
            else:
                buf += key
            continue


# ================================================================
# DEFINE MATRIX FLOW (synchronous)
# ================================================================

def start_matrix_definition_flow() -> None:
    """
    Ask: which matrix → rows → cols → open blank editor.
    SYNCHRONOUS — safe inside run_in_terminal().
    """
    clear()
    print("--- Define Matrix ---")
    for i, name in enumerate(_MATRIX_NAMES, start=1):
        print(f"{i}: {name}")
    print("0: Cancel")
    choice = input(">> ").strip()

    if choice == "0":
        return
    idx_map = {"1": "MatA", "2": "MatB", "3": "MatC", "4": "MatD"}
    if choice not in idx_map:
        return
    name = idx_map[choice]

    # ── Row count ────────────────────────────────────────────────
    clear()
    print(f"Define {name} — Rows (1-4):")
    for i in range(1, 5):
        print(f"  {i}: {i} row{'s' if i > 1 else ''}")
    print("  0: Cancel")
    r_choice = input(">> ").strip()
    if r_choice == "0":
        return
    if r_choice not in ("1", "2", "3", "4"):
        return
    rows = int(r_choice)

    # ── Column count ─────────────────────────────────────────────
    clear()
    print(f"Define {name} — Cols (1-4):")
    for i in range(1, 5):
        print(f"  {i}: {i} column{'s' if i > 1 else ''}")
    print("  0: Cancel")
    c_choice = input(">> ").strip()
    if c_choice == "0":
        return
    if c_choice not in ("1", "2", "3", "4"):
        return
    cols = int(c_choice)

    # ── Open blank editor ────────────────────────────────────────
    vals = run_matrix_editor(name, rows, cols, angle_mode=load_angle_mode())
    if vals is not None:
        save_matrix_data(name, vals)
        clear()
        print(f"{name}({rows}×{cols}) saved:")
        for line in _fmt_matrix_aligned(vals):
            print(f"  {line}")
        input("\nPress Enter to continue...")


# ================================================================
# EDIT MATRIX FLOW (synchronous)
# ================================================================

def start_matrix_edit_flow() -> None:
    """
    Pick an existing matrix → open editor with existing data.
    SYNCHRONOUS — safe inside run_in_terminal().
    """
    matrices = load_matrices()

    while True:
        clear()
        print("--- Edit Matrix ---")
        for i, name in enumerate(_MATRIX_NAMES, start=1):
            mat = matrices.get(name)
            status = _mat_summary(mat)
            print(f"{i}: {name}  [{status}]")
        print("0: Cancel")
        choice = input(">> ").strip()

        if choice == "0":
            return

        idx_map = {"1": "MatA", "2": "MatB", "3": "MatC", "4": "MatD"}
        if choice not in idx_map:
            continue

        name = idx_map[choice]
        mat  = matrices.get(name)

        if mat is None:
            clear()
            print(f"Dimension ERROR: {name} is undefined.")
            print("Use 'Define Matrix' (option 1) first.")
            input("Press Enter to continue...")
            return

        rows = len(mat)
        cols = len(mat[0])
        vals = run_matrix_editor(name, rows, cols, angle_mode=load_angle_mode())
        if vals is not None:
            save_matrix_data(name, vals)
            clear()
            print(f"{name}  ({rows}×{cols})  saved:")
            for line in _fmt_matrix_aligned(vals):
                print(f"  {line}")
            input("\nPress Enter to continue...")
        return


# ================================================================
# OPTN MENU (synchronous)
# ================================================================

# Items 3-6 → insert matrix name into prompt buffer
# Items 7-10 → insert function token
_OPTN_INSERTION_MAP = {
    "3": MatrixID.MATANS.value,    # MatAns
    "4": MatrixID.MATA.value,      # MatA
    "5": MatrixID.MATB.value,      # MatB
    "6": MatrixID.MATC.value,      # MatC
    "7": MatrixID.MATD.value,      # MatD
    "8": MatrixFunc.DET.value,     # Det(
    "9": MatrixFunc.TRN.value,     # Trn(
    "A": MatrixFunc.INV.value,     # Inv(
    "B": MatrixFunc.IDENTITY.value,# Identity(
}


def matrix_optn_menu() -> str:
    """
    OPTN menu for Matrix mode.
    Returns a token string to insert into the prompt buffer,
    or "" for actions that open sub-flows (define/edit).
    SYNCHRONOUS — called inside run_in_terminal().
    """
    clear()
    print("--- MATRIX OPTN ---")
    print("1: Define Matrix      2: Edit Matrix")
    print("──────────────────────────────────────")
    print(f"3: MatAns")
    print(f"4: {MatrixID.MATA.value}               5: {MatrixID.MATB.value}")
    print(f"6: {MatrixID.MATC.value}               7: {MatrixID.MATD.value}")
    print("──────────────────────────────────────")
    print("8: Determinant        9: Transposition")
    print("A: Inverse            B: Identity")
    print("0: Cancel")

    choice = input(">> ").strip().upper()

    if choice == "0":
        return ""

    if choice == "1":
        start_matrix_definition_flow()
        return ""

    if choice == "2":
        start_matrix_edit_flow()
        return ""

    return _OPTN_INSERTION_MAP.get(choice, "")


# ================================================================
# DISPLAY
# ================================================================

def show_main_menu(angle_mode: str) -> None:
    print("--- MATRIX ---")
    print(f"Angle: {angle_mode}")
    print("Press Enter to start")
    print("Enter ~ for instructions")
    print("Enter 0 to exit")


def show_instruction() -> None:
    print("--- INSTRUCTIONS ---")
    print()
    print("1. Data Definition")
    print("• Press Ctrl+O → Define Matrix: choose rows (1-4) and cols (1-4).")
    print("• Press Ctrl+O → Edit Matrix: modify values of existing matrix.")
    print("• Supported: MatA, MatB, MatC, MatD  (up to 4×4).")
    print("• Auto-Zero: empty cell defaults to 0.")
    print()
    print("2. Editor Navigation")
    print("• ← → ↑ ↓       move cursor between cells")
    print("• Enter         confirm cell, advance right then wrap down")
    print("• Digit / -     start in-place edit (clears current cell)")
    print("• Backspace     delete last character")
    print("• Ctrl+A        save all and exit editor")
    print("• Escape        cancel without saving")
    print()
    print("3. Arithmetic")
    print("• MatA + MatB   MatA - MatB   MatA * MatB")
    print("• 3 * MatA      MatA * 3")
    print("• MatA ^ 2      MatA ^ -1  (integer power; -1 = inverse)")
    print()
    print("4. Functions")
    print("• det(MatA)      determinant  → scalar")
    print("• inv(MatA)      inverse      → matrix")
    print("• trn(MatA)      transpose    → matrix")
    print("• Abs(MatA)      Frobenius norm → scalar")
    print("• Identity(n)    n×n identity matrix  (n = 1..4)")
    print()
    print("5. Storage")
    print("• Matrix results → MatAns  (persisted to matrix_value.json)")
    print("• Scalar results → Ans     (persisted to state.json)")
    print()
    print("6. Controls")
    print("• Ctrl+O : OPTN menu")
    print("• back   : return to Matrix start screen")
    print("• deg/rad/gra : switch angle mode")
    print()
    print("Type '0' to close instructions.")


# ================================================================
# RESULT FORMATTING
# ================================================================

def _hprint_matrix(mat: list[list], history: list, header: str = "MatAns") -> None:
    """Print and record a matrix result with aligned columns."""
    rows = len(mat)
    cols = len(mat[0])
    label = f"{header} ({rows}×{cols}):"
    print(label)
    history.append(label)
    for line in _fmt_matrix_aligned(mat):
        print(f"  {line}")
        history.append(f"  {line}")


# ================================================================
# EXPRESSION LOOP
# ================================================================

def _matrix_expression_loop(angle_mode: str):
    """
    Main calculation loop for Matrix Mode.
    Returns updated angle_mode (str) or None when user types 'back'.

    Ctrl+O  → OPTN menu (token inserted into buffer)
    back    → return to Matrix start screen
    deg/rad/gra → switch angle mode
    """
    from .matrix_engine import (
        MatrixParser, SyntaxERROR, DimensionERROR, MathERROR, UndefinedERROR,
    )

    history = []
    parser  = MatrixParser()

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
        buf = event.app.current_buffer

        def _run_optn_sync():
            token = matrix_optn_menu()
            _reprint()
            if token:
                buf.insert_text(token)

        run_in_terminal(_run_optn_sync)

    # ── Session ───────────────────────────────────────────────────
    session = PromptSession(key_bindings=kb)

    while True:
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
            result = parser.evaluate(expr, angle_mode)
        except (SyntaxERROR, DimensionERROR, MathERROR, UndefinedERROR) as exc:
            _hprint(f"{exc}")
            continue
        except Exception as exc:
            _hprint(f"Error: {exc}")
            continue

        # ── Display result ────────────────────────────────────────
        if isinstance(result, list) and result and isinstance(result[0], list):
            _hprint_matrix(result, history)
        else:
            _hprint(f"Result: {_fmt_val(float(result))}")

    return angle_mode


# ================================================================
# ENTRY POINT
# ================================================================

def matrix_mode() -> None:
    """Entry point for Mode 18. Called by menu.py."""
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
            print("Matrix mode active. Type 'back' to exit.")
            result = _matrix_expression_loop(angle_mode)

            if result is None:
                clear()
                return

            angle_mode = result
