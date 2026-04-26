# verify_mode.py
# ---------------
# Verify Mode for Mode 13.
# Evaluates a comparison between two numeric expressions.

import os
import math


def _clear():
    os.system("cls" if os.name == "nt" else "clear")


# ================================================================
# PART 1 — SAFE EXPRESSION EVALUATOR
# ================================================================

# Tolerance for == and != comparisons (mirrors Casio floating behaviour)
_EPS = 1e-9

_SAFE_GLOBALS = {
    "__builtins__": {},
    # Constants
    "pi":   math.pi,
    "e":    math.e,
    # Basic math
    "abs":   abs,
    "round": round,
    # math functions — wrapped so errors surface as ValueError
}

def _make_safe_fn(fn, name):
    """Wrap a math function so domain errors raise ValueError cleanly."""
    def _wrapped(*args):
        try:
            result = fn(*args)
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError(f"Error: Math error ({exc})")
        if isinstance(result, complex):
            raise ValueError("Error: Math error (complex result)")
        return result
    _wrapped.__name__ = name
    return _wrapped


_MATH_FNS = {
    "sqrt":  math.sqrt,
    "log":   math.log,      # log(x) = ln(x) ; log(x, base) supported
    "log10": math.log10,
    "log2":  math.log2,
    "ln":    math.log,      # alias
    "exp":   math.exp,
    "sin":   math.sin,
    "cos":   math.cos,
    "tan":   math.tan,
    "asin":  math.asin,
    "acos":  math.acos,
    "atan":  math.atan,
    "atan2": math.atan2,
    "sinh":  math.sinh,
    "cosh":  math.cosh,
    "tanh":  math.tanh,
    "ceil":  math.ceil,
    "floor": math.floor,
    "factorial": math.factorial,
    "gcd":   math.gcd,
}

_EVAL_NS = {**_SAFE_GLOBALS}
for _fname, _ffn in _MATH_FNS.items():
    _EVAL_NS[_fname] = _make_safe_fn(_ffn, _fname)


def safe_eval(expr: str) -> float:
    """
    Safely evaluate a numeric expression string.
    Supports: +−×÷, ^(→**), parentheses, pi, e, sqrt, log, sin, cos, tan, etc.
    Returns a float.
    Raises ValueError with a user-facing message on any error.
    """
    if not expr:
        raise ValueError("Error: Invalid syntax")

    # Casio-style substitutions
    expr = expr.replace("^", "**")
    expr = expr.replace("×", "*")
    expr = expr.replace("÷", "/")

    # Reject obvious non-numeric tokens (letters not part of known names)
    # — let eval handle it; unknown names will raise NameError caught below

    try:
        value = eval(expr, _EVAL_NS)          # pylint: disable=eval-used
    except ZeroDivisionError:
        raise ValueError("Error: Division by zero")
    except ValueError:
        raise   # re-raise our own ValueErrors from wrapped fns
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


def _compare(v1: float, op: str, v2: float) -> bool:
    """
    Compare two floats with the given operator.
    == and != use an epsilon tolerance to match Casio behaviour.
    """
    if op == "==":
        return abs(v1 - v2) <= _EPS
    if op == "!=":
        return abs(v1 - v2) > _EPS
    if op == ">":
        return v1 > v2
    if op == "<":
        return v1 < v2
    if op == ">=":
        return v1 >= v2 or abs(v1 - v2) <= _EPS
    if op == "<=":
        return v1 <= v2 or abs(v1 - v2) <= _EPS
    raise ValueError(f"Unknown operator: {op}")


# ================================================================
# PART 2 — SINGLE VERIFY SESSION
# ================================================================

_OP_MAP = {
    "1": ("==",  "="),
    "2": ("!=",  "≠"),
    "3": (">",   ">"),
    "4": ("<",   "<"),
    "5": (">=",  "≥"),
    "6": ("<=",  "≤"),
}


def _verify_once(history: list) -> bool:
    """
    Run one verify session. Appends all output lines to history.
    Returns True to keep looping, False to exit to main menu.
    """
    def out(line=""):
        print(line)
        history.append(line)

    # --- Statement 1 ---
    raw1 = input("Enter statement 1: ").strip()
    history.append(f"Enter statement 1: {raw1}")

    if raw1 == "":
        out("Error: Invalid syntax")
        out()
        return True

    try:
        val1 = safe_eval(raw1)
    except ValueError as exc:
        out(str(exc))
        out()
        return True

    # --- Operator ---
    out("Choose operator:")
    out("1. =")
    out("2. \u2260")
    out("3. >")
    out("4. <")
    out("5. \u2265")
    out("6. \u2264")

    op_raw = input("--> ").strip()
    history.append(f"--> {op_raw}")

    # Empty → default "= 0"
    if op_raw == "":
        op_sym, op_label = "==", "="
        val2 = 0.0
        # Display the implicit second statement
        out(f"--- Result ---")
        out(f"{_fmt(val1)} {op_label} {_fmt(val2)}")
        out("True" if _compare(val1, op_sym, val2) else "False")
        out()
        return True

    if op_raw == "0":
        return False

    if op_raw not in _OP_MAP:
        out("Error: Invalid choice")
        out()
        return True

    op_sym, op_label = _OP_MAP[op_raw]

    # --- Statement 2 ---
    raw2 = input("Enter statement 2: ").strip()
    history.append(f"Enter statement 2: {raw2}")

    # Empty statement 2 → treat as 0
    if raw2 == "":
        val2 = 0.0
    else:
        try:
            val2 = safe_eval(raw2)
        except ValueError as exc:
            out(str(exc))
            out()
            return True

    # --- Result ---
    out("--- Result ---")
    out(f"{_fmt(val1)} {op_label} {_fmt(val2)}")
    out("True" if _compare(val1, op_sym, val2) else "False")
    out()
    return True


def _fmt(v: float) -> str:
    """Format a float for display: integer if exact, else up to 10 sig figs."""
    i = int(round(v))
    # Only snap to integer if the value is large enough that _EPS is meaningful
    # relative to it — avoids treating 1e-10 as 0.
    if abs(v) >= 0.5 and abs(v - i) < _EPS:
        return str(i)
    if v == 0.0:
        return "0"
    # Use up to 10 significant digits, strip trailing zeros
    s = f"{v:.10g}"
    return s


# ================================================================
# PART 3 — ENTRY POINT
# ================================================================

def verify_mode():
    """Entry point for Mode 13. Called by menu.py."""
    _clear()
    history = []

    print("--- VERIFY MODE ---")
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

        cmd = input("Press Enter to verify, '0' to exit: ").strip()
        print("\033[F\033[K", end="")

        if cmd == "0":
            _clear()
            return

        if cmd != "":
            _clear()
            print("Error: Invalid syntax")
            return

        try:
            keep_going = _verify_once(history)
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
