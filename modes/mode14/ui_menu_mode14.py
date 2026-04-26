# ratio_mode.py
# ---------------
# Ratio Mode for Mode 14.
# Solves for X in: A:B = X:D  or  A:B = C:X

import os
import math


def _clear():
    os.system("cls" if os.name == "nt" else "clear")


# ================================================================
# PART 1 — SAFE EXPRESSION EVALUATOR  (shared with verify_mode)
# ================================================================

_EPS = 1e-9

def _make_safe_fn(fn, name):
    def _wrapped(*args):
        try:
            result = fn(*args)
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError(f"Error: Math error ({exc})")
        if isinstance(result, complex):
            raise ValueError("Error: Math error")
        return result
    _wrapped.__name__ = name
    return _wrapped

_EVAL_NS = {
    "__builtins__": {},
    "pi":   math.pi,
    "e":    math.e,
    "abs":  abs,
    "round": round,
}
for _fname, _ffn in {
    "sqrt": math.sqrt, "log": math.log, "log10": math.log10,
    "log2": math.log2, "ln": math.log,  "exp": math.exp,
    "sin": math.sin,   "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan,
    "ceil": math.ceil, "floor": math.floor, "factorial": math.factorial,
}.items():
    _EVAL_NS[_fname] = _make_safe_fn(_ffn, _fname)


def safe_eval(expr: str) -> float:
    if not expr:
        raise ValueError("Error: Invalid syntax")
    expr = expr.replace("^", "**").replace("×", "*").replace("÷", "/")
    try:
        value = eval(expr, _EVAL_NS)       # pylint: disable=eval-used
    except ZeroDivisionError:
        raise ValueError("Error: Division by zero")
    except ValueError:
        raise
    except Exception:
        raise ValueError("Error: Invalid syntax")
    if isinstance(value, complex):
        raise ValueError("Error: Math error")
    if not isinstance(value, (int, float)):
        raise ValueError("Error: Invalid syntax")
    if math.isnan(value):
        raise ValueError("Error: Math error")
    if math.isinf(value):
        raise ValueError("Error: Math error (overflow)")
    return float(value)


def _fmt(v: float) -> str:
    i = int(round(v))
    if abs(v) >= 0.5 and abs(v - i) < _EPS:
        return str(i)
    if v == 0.0:
        return "0"
    return f"{v:.10g}"


# ================================================================
# PART 2 — RATIO INPUT HELPER
# ================================================================

def _input_val(label: str, history: list):
    """
    Prompt for one value. Returns float, or raises ValueError on bad input.
    Returning None signals the caller to exit (user entered "0").
    """
    raw = input(f"Enter {label}: ").strip()
    history.append(f"Enter {label}: {raw}")
    # sentinel: exit
    return safe_eval(raw)   # raises ValueError on bad input


# ================================================================
# PART 3 — SINGLE RATIO SESSION
# ================================================================

def _ratio_once(history: list) -> bool:
    """
    Run one ratio session. Returns True to keep looping, False to exit.
    """
    def out(line=""):
        print(line)
        history.append(line)

    # --- Choose type ---
    out("Select type:")
    out("1. A : B = X : D")
    out("2. A : B = C : X")

    type_raw = input("--> ").strip()
    history.append(f"--> {type_raw}")

    if type_raw not in ("1", "2"):
        out("Error: Invalid choice")
        out()
        return True

    # --- Collect inputs ---
    try:
        if type_raw == "1":
            # A : B = X : D  =>  X = A*D / B
            a = _input_val("A", history)
            if a is None: return False
            b = _input_val("B", history)
            if b is None: return False
            d = _input_val("D", history)
            if d is None: return False

            if abs(b) < _EPS:
                out("Error: Division by zero (B = 0)")
                out()
                return True

            x = (a * d) / b

        else:
            # A : B = C : X  =>  X = B*C / A
            a = _input_val("A", history)
            if a is None: return False
            b = _input_val("B", history)
            if b is None: return False
            c = _input_val("C", history)
            if c is None: return False

            if abs(a) < _EPS:
                out("Error: Division by zero (A = 0)")
                out()
                return True

            x = (b * c) / a

    except ValueError as exc:
        out(str(exc))
        out()
        return True

    # --- Result ---
    out("--- Result ---")
    out(f"X = {_fmt(x)}")
    out()
    return True


# ================================================================
# PART 4 — ENTRY POINT
# ================================================================

def ratio_mode():
    """Entry point for Mode 14. Called by menu.py."""
    _clear()
    history = []

    print("--- RATIO MODE ---")
    print("Press Enter to start")
    print("Enter 0 to exit")

    confirm = input().strip()
    if confirm == "0":
        _clear()
        return
    if confirm != "":
        _clear()
        print("Error: Invalid syntax")
        return

    _clear()

    first = True
    while True:
        if not first:
            _clear()
            for line in history:
                print(line)

        first = False

        cmd = input("Press Enter for new ratio, '0' to exit: ").strip()
        print("\033[F\033[K", end="")

        if cmd == "0":
            _clear()
            return

        if cmd != "":
            _clear()
            print("Error: Invalid syntax")
            return

        try:
            keep_going = _ratio_once(history)
        except SystemExit:
            raise
        except Exception as exc:
            msg = f"Error: {exc}"
            print(msg)
            history.append(msg)
            history.append("")
            keep_going = True

        if not keep_going:
            _clear()
            return
