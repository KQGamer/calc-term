# dist_ui.py
# -----------
# Mode 19 — Distribution (Casio fx-580VN X simulator)
#
# UI flow (mirrors Casio fx-580VN X):
#
#   distribution_mode()
#     └─ show_main_menu()         ← pick distribution (1-7)
#         └─ run_dist_form()      ← field-by-field input with ↑↓ nav
#             └─ show_result()    ← display result, offer Edit / New
#
# Field editor (run_dist_form):
#   - Arrow ↑↓ navigates between fields
#   - Each field accepts a full expression (e.g. 1/sqrt(2))
#   - Backspace edits current buffer
#   - Digit / operator / letter → in-place edit (clears old value)
#   - Enter  → evaluate field, move to next
#   - Ctrl+A → evaluate all fields and compute result
#   - Escape → cancel, return to menu
#
# After result:
#   E → Edit (keep old values, cursor back to field 1)
#   N → New  (pick a different distribution)
#   0 → Exit mode

import os
import json
from pathlib import Path
from typing import Optional

import readchar as _rc

from .dist_engine import (
    DistEngine, DistResult,
    DIST_KEYS, DIST_REGISTRY,
    DistInputERROR, DistMathERROR,
    eval_param_expr,
)

# ================================================================
# PATHS & CONSTANTS
# ================================================================

_STATE_FILE = Path(__file__).parent / "state.json"
_VALID_ANGLE_MODES = ("DEG", "RAD", "GRA")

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


# ================================================================
# UTILITIES
# ================================================================

def clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _fmt_value(v: float) -> str:
    return DistEngine.fmt_value(v)


# ================================================================
# DISPLAY HELPERS
# ================================================================

def show_main_menu(angle_mode: str) -> None:
    """Distribution picker — shows all 7 distributions."""
    clear()
    print("╔══════════════════════════════════╗")
    print("║       DISTRIBUTION MODE 19       ║")
    print(f"║          Angle : {angle_mode:<3}             ║")
    print("╠══════════════════════════════════╣")
    for i, key in enumerate(DIST_KEYS, start=1):
        name = DIST_REGISTRY[key]["name"]
        print(f"║  {i}: {name:<28} ║")
    print("╠══════════════════════════════════╣")
    print("║  ~: Instructions   0: Exit       ║")
    print("╠══════════════════════════════════╣")
    print("║  deg / rad / gra : angle mode    ║")
    print("╚══════════════════════════════════╝")


def show_instruction() -> None:
    clear()
    print("--- INSTRUCTIONS ---")
    print()
    print("1. Pick a Distribution (1-7) from the menu.")
    print()
    print("2. Field Input Form:")
    print("   • ↑ ↓       navigate between parameter fields")
    print("   • Enter      confirm field, move to next")
    print("   • Digit/op   start in-place edit (clears current value)")
    print("   • Backspace  delete last character")
    print("   • Ctrl+A     compute result immediately")
    print("   • Escape     cancel, return to menu")
    print()
    print("3. Expressions are allowed in every field:")
    print("   e.g.  1/sqrt(2)   sin(30)   pi/4   2^0.5")
    print()
    print("4. After result:")
    print("   • E  Edit — keep values, fix any field")
    print("   • N  New  — pick a different distribution")
    print("   • 0  Exit")
    print()
    print("5. Distributions:")
    print("   • Normal PD    : f(x)  = density at x")
    print("   • Normal CD    : p     = P(lower ≤ X ≤ upper)")
    print("   • Inverse Norm : x     = value with left-tail area")
    print("   • Binomial PD  : P(X=x)")
    print("   • Binomial CD  : P(X≤x)")
    print("   • Poisson PD   : P(X=x)")
    print("   • Poisson CD   : P(X≤x)")
    print()
    print("6. Result is saved to Ans (state.json).")
    print()
    print("Type '0' to close.")


# ================================================================
# FIELD FORM RENDERER
# ================================================================

def _form_render(
    dist_key:  str,
    fields:    list[tuple[str, str]],   # [(key, label), ...]
    values:    list[str],               # confirmed strings, "" = blank
    idx:       int,                     # active field index
    buf:       str,                     # live buffer for active field
    err:       str,                     # one-line error (empty = none)
    angle_mode: str,
) -> None:
    """Redraw the parameter input form."""
    clear()

    dist_name = DIST_REGISTRY[dist_key]["name"]
    result_lbl = DIST_REGISTRY[dist_key]["result_label"]

    # ── Header ───────────────────────────────────────────────────
    title = f"  {dist_name}  [{angle_mode}]"
    bar   = "═" * (len(title) + 2)
    print(f"╔{bar}╗")
    print(f"║{title}  ║")
    print(f"╚{bar}╝")
    print(f"  Computing : {result_lbl}")
    print("─" * (len(bar) + 2))

    # ── Fields ───────────────────────────────────────────────────
    label_w = max(len(lbl) for _, lbl in fields) + 1

    for i, (key, lbl) in enumerate(fields):
        if i == idx:
            display = (buf + "█") if buf != "" else "█"
            marker  = "►"
            cell    = f" {display}"
        else:
            display = values[i] if values[i] != "" else "0"
            marker  = " "
            cell    = f" {display}"
        print(f"  {marker} {lbl.ljust(label_w)} = {cell}")

    print("─" * (len(bar) + 2))

    # ── Footer ───────────────────────────────────────────────────
    if err:
        print(f"⚠ {err}")
    else:
        print("[↑↓: Move] [Enter: Next] [Ctrl+A: Compute] [Esc: Back]")


# ================================================================
# RESULT SCREEN
# ================================================================

def _show_result(result: DistResult, dist_key: str) -> str:
    """
    Display the computation result with a dynamically-sized box.
    Every row fits exactly — no overflow, no ragged right edge.
    Returns: 'edit' | 'new' | 'exit'
    """
    clear()
    dist_name = DIST_REGISTRY[dist_key]["name"]
    fields    = DIST_REGISTRY[dist_key]["fields"]
    footer    = "E: Edit    N: New    0: Exit"

    # ── Align label column (all input rows) ──────────────────────
    lbl_w = max(len(lbl) for _, lbl in fields)

    input_lines = []
    for key, lbl in fields:
        val_str = _fmt_value(result.inputs[key])
        input_lines.append(f"  {lbl.ljust(lbl_w)} = {val_str}")

    res_line = f"  {result.label} = {_fmt_value(result.value)}"

    # ── Box width = widest content + 2 (one space pad each side) ─
    inner_w = max(
        len(dist_name),
        max(len(l) for l in input_lines),
        len(res_line),
        len(footer),
    ) + 2

    bar = "═" * inner_w
    sep = "╠" + bar + "╣"

    def row(text: str) -> str:
        """Pad text to inner_w-2 then wrap with ║ and one space each side."""
        return "║ " + text.ljust(inner_w - 2) + " ║"

    # ── Render ────────────────────────────────────────────────────
    print("╔" + bar + "╗")
    print(row(dist_name))
    print(sep)
    for line in input_lines:
        print(row(line))
    print(sep)
    print(row(res_line))
    print(sep)
    print(row(footer))
    print("╚" + bar + "╝")

    while True:
        ch = input(">> ").strip().upper()
        if ch == "E":
            return "edit"
        if ch == "N":
            return "new"
        if ch == "0":
            return "exit"


# ================================================================
# FIELD FORM  (readchar — arrow keys + expression input)
# ================================================================

def run_dist_form(
    dist_key:    str,
    angle_mode:  str,
    seed_values: Optional[list[str]] = None,   # pre-fill from previous run
) -> Optional[dict]:
    """
    Interactive parameter input form.
    Returns dict {key: float} on Ctrl+A success, None on Escape.

    seed_values: list of confirmed string values from previous run
                 (for Edit mode — keep old values, cursor to field 0).
    """
    fields = DIST_REGISTRY[dist_key]["fields"]
    n      = len(fields)

    # Seed with previous values or blanks
    if seed_values and len(seed_values) == n:
        values = list(seed_values)
    else:
        values = [""] * n

    idx = 0
    buf = values[idx]
    err = ""

    def _commit_buf() -> tuple[bool, str]:
        """Validate buf into values[idx]. Returns (ok, err_msg)."""
        try:
            raw = buf if buf.strip() else "0"
            val = eval_param_expr(raw, angle_mode)
            values[idx] = _fmt_value(val)
            return True, ""
        except DistInputERROR as exc:
            return False, str(exc)
        except Exception as exc:
            return False, str(exc)

    def _collect_all() -> tuple[Optional[dict], str]:
        """Evaluate all fields → {key: float}. Returns (params, err)."""
        params = {}
        for i, (key, lbl) in enumerate(fields):
            raw = values[i]
            try:
                params[key] = eval_param_expr(raw, angle_mode)
            except DistInputERROR as exc:
                return None, f"{lbl}: {exc}"
            except Exception as exc:
                return None, f"{lbl}: {exc}"
        return params, ""

    while True:
        _form_render(dist_key, fields, values, idx, buf, err, angle_mode)
        err = ""

        key = _rc.readkey()

        # ── Ctrl+A → compute ──────────────────────────────────────
        if key == _rc.key.CTRL_A:
            ok, msg = _commit_buf()
            if not ok:
                err = msg
                continue
            params, msg = _collect_all()
            if msg:
                err = msg
                continue
            return params

        # ── Escape → cancel ───────────────────────────────────────
        if key == getattr(_rc.key, "ESCAPE", "\x1b"):
            return None

        # ── Enter → confirm + move down ───────────────────────────
        if key == _rc.key.ENTER:
            ok, msg = _commit_buf()
            if not ok:
                err = msg
                continue
            if idx < n - 1:
                idx += 1
                buf = values[idx]
            continue

        # ── Down arrow → move down ────────────────────────────────
        if key == _rc.key.DOWN:
            ok, msg = _commit_buf()
            if not ok:
                err = msg
                continue
            if idx < n - 1:
                idx += 1
                buf = values[idx]
            continue

        # ── Up arrow → move up ────────────────────────────────────
        if key == _rc.key.UP:
            ok, msg = _commit_buf()
            if not ok:
                err = msg
                continue
            if idx > 0:
                idx -= 1
                buf = values[idx]
            continue

        # ── Backspace ─────────────────────────────────────────────
        if key in (_rc.key.BACKSPACE, "\x08"):
            buf = buf[:-1]
            continue

        # ── Printable: in-place edit ──────────────────────────────
        if key.isprintable() and len(key) == 1:
            # If buffer still holds confirmed value and user starts
            # typing a digit/operator → clear and start fresh
            if buf == values[idx] and buf != "":
                if key in "0123456789-+*/^.(":
                    buf = key
                else:
                    buf += key
            else:
                buf += key
            continue


# ================================================================
# MAIN DISTRIBUTION FLOW
# ================================================================

def _distribution_flow(angle_mode: str) -> str:
    """
    Inner loop: pick distribution → form → result → edit/new/exit.
    Returns updated angle_mode.
    """
    engine = DistEngine()

    dist_key    = None
    seed_values = None   # carry values between Edit cycles

    while True:
        # ── Pick distribution ─────────────────────────────────────
        if dist_key is None:
            show_main_menu(angle_mode)
            cmd = input(">> ").strip()

            if cmd == "0":
                return angle_mode

            if cmd == "~":
                show_instruction()
                continue

            if cmd.lower() in ("deg", "rad", "gra"):
                angle_mode = cmd.upper()
                save_angle_mode(angle_mode)
                continue

            if cmd not in [str(i) for i in range(1, len(DIST_KEYS) + 1)]:
                continue

            dist_key    = DIST_KEYS[int(cmd) - 1]
            seed_values = None   # fresh start

        # ── Field form ────────────────────────────────────────────
        params = run_dist_form(dist_key, angle_mode, seed_values)

        if params is None:
            # Escape → back to distribution picker
            dist_key    = None
            seed_values = None
            continue

        # ── Compute ───────────────────────────────────────────────
        try:
            result = engine.compute(dist_key, params)
        except DistInputERROR as exc:
            clear()
            print(f"Input ERROR: {exc}")
            input("Press Enter to continue...")
            # Return to form with values preserved
            seed_values = [
                _fmt_value(params[key])
                for key, _ in DIST_REGISTRY[dist_key]["fields"]
            ]
            continue
        except DistMathERROR as exc:
            clear()
            print(f"{exc}")
            input("Press Enter to continue...")
            seed_values = [
                _fmt_value(params[key])
                for key, _ in DIST_REGISTRY[dist_key]["fields"]
            ]
            continue

        # ── Show result ───────────────────────────────────────────
        action = _show_result(result, dist_key)

        if action == "edit":
            # Keep current dist_key, pre-fill form with old values
            seed_values = [
                _fmt_value(result.inputs[key])
                for key, _ in DIST_REGISTRY[dist_key]["fields"]
            ]
            continue

        if action == "new":
            dist_key    = None
            seed_values = None
            continue

        # action == "exit"
        return angle_mode


# ================================================================
# ENTRY POINT
# ================================================================

def distribution_mode() -> None:
    """Entry point for Mode 19. Called by menu.py."""
    angle_mode = load_angle_mode()

    while True:
        clear()
        show_main_menu(angle_mode)
        cmd = input(">> ").strip()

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

        if cmd.lower() in ("deg", "rad", "gra"):
            angle_mode = cmd.upper()
            save_angle_mode(angle_mode)
            continue

        if cmd in [str(i) for i in range(1, len(DIST_KEYS) + 1)]:
            # Jump straight into the selected distribution
            dist_key = DIST_KEYS[int(cmd) - 1]

            seed_values = None
            engine      = DistEngine()

            while True:
                params = run_dist_form(dist_key, angle_mode, seed_values)

                if params is None:
                    break   # Escape → back to menu

                try:
                    result = engine.compute(dist_key, params)
                except (DistInputERROR, DistMathERROR) as exc:
                    clear()
                    print(f"ERROR: {exc}")
                    input("Press Enter to continue...")
                    seed_values = [
                        _fmt_value(params.get(key, 0.0))
                        for key, _ in DIST_REGISTRY[dist_key]["fields"]
                    ]
                    continue

                action = _show_result(result, dist_key)

                if action == "edit":
                    seed_values = [
                        _fmt_value(result.inputs[key])
                        for key, _ in DIST_REGISTRY[dist_key]["fields"]
                    ]
                    continue

                if action == "new":
                    break   # back to menu for new distribution

                # exit
                clear()
                return
