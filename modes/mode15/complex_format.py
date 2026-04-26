# complex_format.py
# ------------------
# Converts a complex number → display string in Casio fx-580 VN X style.
#
# Casio simplifies special cases:
#   3+0i  → "3"
#   0+2i  → "2i"
#   0+1i  → "i"
#   0-1i  → "-i"
#   3-0i  → "3"  (imaginary part hidden when zero)

import cmath
import math

from .complex_calc import _PolarTagged, CalcState


# ==============================================================
# PART 1 — HELPER: format a real number for display
# ==============================================================

def _fmt_real(x: float, precision: int = 10) -> str:
    """
    Format a real number in Casio style:
    - Strip trailing decimals (1.0 → "1", 1.5 → "1.5")
    - Use ×10^ notation for numbers >= 1e10 or < 1e-4
    - Clean floating point noise with epsilon before processing
    """
    # Clean floating point noise: -2.449e-16 → 0
    EPSILON = 1e-9
    if abs(x) < EPSILON:
        return "0"

    # Round to avoid 1.9999999999 being displayed as 2
    rounded = round(x, precision)

    # Very large or very small → use scientific notation FIRST
    # (must check before int() because 1e10 == int(1e10) is True)
    if abs(rounded) >= 1e10 or abs(rounded) < 1e-4:
        formatted = f"{rounded:.9E}"
        mantissa, exp = formatted.split("E")
        mantissa = mantissa.rstrip("0").rstrip(".")
        exp_int = int(exp)
        return f"{mantissa}×10^{exp_int}"

    # Plain integer
    if rounded == int(rounded):
        return str(int(rounded))

    # Decimal — strip trailing zeros
    formatted = f"{rounded:.{precision}f}".rstrip("0").rstrip(".")
    return formatted


# ==============================================================
# PART 2 — RECTANGULAR FORMAT: a+bi
# ==============================================================

def format_rect(z: complex) -> str:
    """
    Format a complex number in rectangular form: a+bi.

    Special cases (Casio style):
        3+0i  → "3"
        0+2i  → "2i"
        0+1i  → "i"
        0-1i  → "-i"
        3+1i  → "3+i"
        3-1i  → "3-i"
        -3+2i → "-3+2i"
    """
    # Clean floating point noise before formatting
    # Example: sqrt(-4) → real = -2.449e-16 should be treated as 0
    EPSILON = 1e-9
    re = 0.0 if abs(z.real) < EPSILON else round(z.real, 10)
    im = 0.0 if abs(z.imag) < EPSILON else round(z.imag, 10)

    # Real part only
    if im == 0:
        return _fmt_real(re)

    # Imaginary part only
    if re == 0:
        return _fmt_imag_only(im)

    # Both parts
    real_str = _fmt_real(re)
    imag_str = _fmt_imag_part(im)   # Already includes +/- sign

    return f"{real_str}{imag_str}"


def _fmt_imag_only(im: float) -> str:
    """Format the imaginary part when the real part is zero."""
    if im == 1:
        return "i"
    if im == -1:
        return "-i"
    return f"{_fmt_real(im)}i"


def _fmt_imag_part(im: float) -> str:
    """
    Format the imaginary part with its sign, to append after the real part.
    Examples: im=2 → "+2i", im=-3 → "-3i", im=1 → "+i", im=-1 → "-i"
    """
    if im > 0:
        if im == 1:
            return "+i"
        return f"+{_fmt_real(im)}i"
    else:
        if im == -1:
            return "-i"
        return f"{_fmt_real(im)}i"   # _fmt_real already includes '-' for negative numbers


# ==============================================================
# PART 3 — POLAR FORMAT: r∠θ
# ==============================================================

def format_polar(z: complex, state: CalcState) -> str:
    """
    Format a complex number in polar form: r∠θ.
    θ is displayed according to the current angle mode (DEG or RAD).

    Casio displays:
        3+4i  → "5∠53.13010235°"  (in DEG mode)
        1+i   → "1.414213562∠45°"
    """
    r   = abs(z)
    rad = cmath.phase(z)   # Always radians from cmath

    # Convert to display unit
    if state.angle_mode == "DEG":
        theta     = math.degrees(rad)
        angle_unit = "°"
    else:
        theta     = rad
        angle_unit = "^r"   # Casio uses ^r notation for radians

    r_str     = _fmt_real(r)
    theta_str = _fmt_real(theta)

    return f"{r_str}∠{theta_str}{angle_unit}"


# ==============================================================
# PART 4 — PUBLIC API
# The only function that main.py (complex_mode) needs to call.
# ==============================================================

def format_result(result: object, state: CalcState) -> str:
    """
    Format a result from complex_calc.evaluate() into a display string.

    Args:
        result: Value returned by evaluate() —
                can be complex or _PolarTagged.
        state:  CalcState to determine DEG/RAD mode.

    Returns:
        Display string in Casio style.

    Examples:
        format_result(complex(3, 4), state)   → "3+4i"
        format_result(polar_tagged, state)    → "5∠53.13°"
    """
    # Result tagged for polar display (from ▶ r∠θ)
    if isinstance(result, _PolarTagged):
        return format_polar(result.z, result.state)

    # Standard complex number → rectangular form
    if isinstance(result, complex):
        return format_rect(result)

    # Unexpected case
    return str(result)
