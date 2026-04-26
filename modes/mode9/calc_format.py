# calc_format.py
# --------------
# Formats evaluation results for display in Mode 9.
# Mimics Casio fx-580 VN X output style.
#
# Handles:
#   - float          → clean decimal string
#   - DivRResult     → "Quotient=Q  Remainder=R"
#   - _PolResult     → "r=...  θ=..."
#   - _RecResult     → "x=...  y=..."

import math
from .calc_eval import DivRResult, _PolResult, _RecResult, CalcState


# ================================================================
# PART 1 — FLOAT FORMATTER
# ================================================================

def _fmt_float(x: float, precision: int = 10) -> str:
    """
    Format a float in Casio style:
    - Integers shown without decimal point: 3.0 → "3"
    - Trailing zeros stripped: 1.50000 → "1.5"
    - Very large/small → scientific notation: 1.23*10^5
    - Floating point noise cleaned: 2.9999999999 → "3"
    """
    # Clean noise near zero
    # Step 1: check for true zero
    if x == 0.0:
        return "0"

    # Step 2: very large or very small → scientific notation BEFORE rounding
    # Must check first because round(1e-15, 10) = 0.0 loses the value
    if abs(x) >= 1e10 or abs(x) < 1e-4:
        return _fmt_scientific(x)

    # Step 3: round to remove floating point noise for normal range numbers
    rounded = round(x, precision)

    # Step 4: clean residual noise near zero (only for normal range)
    if abs(rounded) < 1e-10:
        return "0"

    # Step 5: integer check
    if rounded == int(rounded):
        return str(int(rounded))

    # Step 6: decimal — strip trailing zeros
    return f"{rounded:.{precision}f}".rstrip("0").rstrip(".")


def _fmt_scientific(x: float) -> str:
    """Format as Casio-style scientific notation: 1.23*10^5"""
    formatted = f"{x:.9E}"
    mantissa, exp = formatted.split("E")
    mantissa = mantissa.rstrip("0").rstrip(".")
    exp_int  = int(exp)
    return f"{mantissa}*10^{exp_int}"


# ================================================================
# PART 2 — RESULT FORMATTERS
# ================================================================

def _fmt_divr(result: DivRResult) -> str:
    """Format ÷R result: Quotient=5, Remainder=2"""
    return f"Quotient={result.quotient}, Remainder={result.remainder}"


def _fmt_pol(result: _PolResult, state: CalcState) -> str:
    """
    Format Pol(x,y) result.
    Displays r and θ on separate lines.
    θ unit depends on current angle mode.
    """
    unit = {"DEG": "°", "RAD": "^r", "GRA": "^g"}.get(state.angle_mode, "")
    r_str     = _fmt_float(result.r)
    theta_str = _fmt_float(result.theta)
    return f"r={r_str}, θ={theta_str}{unit}"


def _fmt_rec(result: _RecResult) -> str:
    """
    Format Rec(r,θ) result.
    Displays x and y on separate lines.
    """
    x_str = _fmt_float(result.x)
    y_str = _fmt_float(result.y)
    return f"x={x_str}, y={y_str}"


# ================================================================
# PART 3 — PUBLIC API
# ================================================================

def format_result(result: object, state: CalcState) -> str:
    """
    Format any result from calc_eval.evaluate() into a display string.

    Args:
        result: Value returned by evaluate() —
                float, DivRResult, _PolResult, or _RecResult.
        state:  CalcState (needed for angle unit in Pol output).

    Returns:
        Display string in Casio style.

    Examples:
        format_result(3.14159, state)          → "3.14159"
        format_result(DivRResult(5,2), state)  → "Quotient=5  Remainder=2"
        format_result(_PolResult(5,53.13),s)   → "r=5\nθ=53.13°"
    """
    if isinstance(result, float):
        return _fmt_float(result)

    if isinstance(result, DivRResult):
        return _fmt_divr(result)

    if isinstance(result, _PolResult):
        return _fmt_pol(result, state)

    if isinstance(result, _RecResult):
        return _fmt_rec(result)

    # Fallback
    return str(result)
