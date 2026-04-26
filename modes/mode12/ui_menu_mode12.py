# ui_menu_mode12.py
# ------------------
# UI loop for Mode 12 — Polynomial Inequality (Degree 2 - 4).
# Core logic: symbolic root finding (sympy) + sign-chart method.

import os
from sympy import (
    symbols, Rational, factor_list, Poly, sqrt, S,
    simplify, nsimplify, oo
)

x = symbols('x')


def _clear():
    os.system("cls" if os.name == "nt" else "clear")


# ================================================================
# PART 1 — EXACT ROOT UTILITIES
# ================================================================

def _coeff_to_rational(v: float):
    """
    Convert a float coefficient to an exact sympy Rational.
    Handles integers and simple decimals (up to 1e6 denominator).
    """
    return nsimplify(v, rational=True)


def _get_roots_exact(coeffs: list):
    """
    Returns (real_roots, leading_positive) where:
      real_roots = list of (sympy_exact_value, multiplicity)
                   sorted ascending by exact value
      leading_positive = True if leading coefficient > 0

    Method: convert coeffs to Rational → build sympy Poly →
    use factor_list to get exact factors and multiplicities.
    No float approximation for the roots themselves.
    Falls back to numpy only for 'ugly' coefficients where
    sympy cannot factor exactly (returns irrational roots as
    sympy expressions — still exact, just not rational).
    """
    from sympy import factor_list, Poly, nroots, Symbol
    from sympy import re as sym_re, im as sym_im, I

    rat_coeffs = [_coeff_to_rational(c) for c in coeffs]
    poly = Poly(rat_coeffs, x, domain='QQ')
    leading = rat_coeffs[0]

    try:
        # factor_list returns (content, [(factor, mult), ...])
        _, factors = factor_list(poly.as_expr(), x)
    except Exception:
        factors = None

    real_roots = []

    if factors:
        for expr, mult in factors:
            p = Poly(expr, x)
            deg = p.degree()

            if deg == 1:
                # linear: ax + b = 0  →  x = -b/a  (exact rational)
                a_c, b_c = p.nth(1), p.nth(0)
                root_val = -b_c / a_c
                real_roots.append((root_val, int(mult)))

            elif deg == 2:
                # quadratic: check discriminant
                a_c = p.nth(2)
                b_c = p.nth(1)
                c_c = p.nth(0)
                disc = b_c**2 - 4*a_c*c_c
                disc = simplify(disc)
                if disc == S.Zero:
                    root_val = -b_c / (2*a_c)
                    real_roots.append((root_val, int(2 * mult)))
                elif disc > 0:
                    sd = sqrt(disc)
                    r1 = (-b_c - sd) / (2*a_c)
                    r2 = (-b_c + sd) / (2*a_c)
                    # ensure r1 < r2
                    if simplify(r2 - r1) < 0:
                        r1, r2 = r2, r1
                    real_roots.append((simplify(r1), int(mult)))
                    real_roots.append((simplify(r2), int(mult)))
                # else: disc < 0 → complex, skip

            elif deg >= 3:
                # For degree 3+ irreducible factors over QQ:
                # use nroots for numerical values but keep them
                # as sympy Float (still exact enough for comparison)
                try:
                    nr = nroots(p, n=50)
                    for r in nr:
                        if abs(sym_im(r).evalf()) < 1e-30:
                            real_roots.append((sym_re(r).evalf(50), int(mult)))
                except Exception:
                    pass

    else:
        # Fallback: nroots on full polynomial
        try:
            from sympy import nroots
            nr = nroots(poly, n=50)
            from sympy import im as sym_im, re as sym_re
            for r in nr:
                if abs(sym_im(r).evalf()) < 1e-30:
                    real_roots.append((sym_re(r).evalf(50), 1))
        except Exception:
            real_roots = []

    # Sort ascending (sympy can compare exact rationals directly)
    try:
        real_roots.sort(key=lambda t: float(t[0]))
    except Exception:
        real_roots.sort(key=lambda t: t[0])

    leading_positive = (leading > 0)
    return real_roots, leading_positive


def _fmt_root(v) -> str:
    """
    Format a sympy exact root value for display.
    - If it's a Rational (integer or fraction): exact string
    - If it's an irrational but simple sqrt expression: keep sympy str
    - If it's a high-precision Float: round to 6 decimal places,
      but display as integer if it IS an integer.
    """
    from sympy import Rational as Rat, Float, Integer, nsimplify, sqrt

    # Try to simplify to exact form
    try:
        exact = nsimplify(v, rational=False, tolerance=1e-10)
        # If it's an integer
        if exact.is_Integer:
            return str(int(exact))
        # If it's a rational fraction
        if exact.is_Rational:
            return str(exact)  # e.g. "1/2"
        # If it contains sqrt → keep sympy representation
        if exact.free_symbols == set() and not exact.is_Float:
            s = str(exact)
            # Only use if it looks clean (no 'zoo', 'nan', etc.)
            if len(s) <= 20 and 'zoo' not in s and 'nan' not in s:
                return s
    except Exception:
        pass

    # Fallback: float rounded
    fv = float(v)
    i = int(round(fv))
    if abs(fv - i) < 1e-9:
        return str(i)
    return str(round(fv, 6))


# ================================================================
# PART 2 — UNIVERSAL SIGN-CHART SOLVER
# ================================================================

def _build_solution(real_roots: list, leading_positive: bool, sign: str) -> str:
    """
    Build the solution string for f(x) `sign` 0 using sign-chart method.

    real_roots: list of (value, multiplicity) sorted ascending — exact sympy values
    leading_positive: True if leading coefficient > 0
    sign: one of '>', '<', '>=', '<='

    Core algorithm:
    - Compute sign of f in each open interval between roots.
    - For each root: even multiplicity → no sign change; odd → sign change.
    - Walk through a "merged interval" structure that collapses adjacent
      same-sign open intervals across even-mult roots.
    - Format output in Casio style.
    """
    n = len(real_roots)

    # No real roots
    if n == 0:
        if leading_positive == (sign in ('>', '>=')):
            return "All Real Numbers"
        else:
            return "No Solution"

    roots_vals  = [r[0] for r in real_roots]
    roots_mults = [r[1] for r in real_roots]
    fmts        = [_fmt_root(v) for v in roots_vals]

    # --- Step 1: compute open-interval signs (n+1 intervals) ---
    # interval_signs[i] = True(+) / False(−) for the i-th open interval
    # interval_signs[n] = sign at +∞ = leading_positive
    interval_signs = [None] * (n + 1)
    interval_signs[n] = leading_positive
    for i in range(n - 1, -1, -1):
        if roots_mults[i] % 2 == 1:
            interval_signs[i] = not interval_signs[i + 1]
        else:
            interval_signs[i] = interval_signs[i + 1]

    want_positive = sign in ('>', '>=')
    strict        = sign in ('>', '<')

    # --- Step 2: build "merged segments" ---
    # A merged segment is a maximal contiguous set of open intervals that all
    # have the same sign, connected through even-mult roots (which carry f=0
    # but don't flip the sign).
    #
    # Each segment is described by:
    #   (left_bound_idx, right_bound_idx, positive, excluded_roots_inside)
    # where left_bound_idx / right_bound_idx are indices into roots_vals
    # (-1 means −∞, n means +∞), and excluded_roots_inside are the even-mult
    # roots strictly inside this segment (they are zero-points embedded in
    # an otherwise same-sign zone).

    segments = []  # list of dicts
    i = 0
    while i <= n:
        seg_sign = interval_signs[i]
        # Find how far this segment extends through even-mult roots
        left_idx = i - 1   # root index on the left boundary (-1 = -∞)
        j = i
        excluded = []
        while j < n and roots_mults[j] % 2 == 0 and interval_signs[j+1] == seg_sign:
            # even-mult root at j is inside this segment
            excluded.append(j)
            j += 1
        right_idx = j   # root index on the right boundary (n = +∞)
        segments.append({
            'left': left_idx,
            'right': right_idx,
            'positive': seg_sign,
            'excluded': excluded,   # root indices of even-mult zeros inside
        })
        i = j + 1

    # --- Step 3: collect solution pieces ---
    result_parts = []   # list of strings, will be joined with ", "
    # For each segment that matches want_positive, emit one piece.
    for seg in segments:
        if seg['positive'] != want_positive:
            # Segment doesn't satisfy inequality — but check for isolated roots
            # (for non-strict): even-mult roots inside a wrong-sign segment
            # are isolated zeros → add as "x = r"
            if not strict:
                for ei in seg['excluded']:
                    result_parts.append(('point', fmts[ei], ei))
            continue

        li = seg['left']   # -1 = -∞
        ri = seg['right']  # n  = +∞
        excl = seg['excluded']

        # Left endpoint string
        if li == -1:
            l_str = None   # -∞
        else:
            l_str = fmts[li]

        # Right endpoint string
        if ri == n:
            r_str = None   # +∞
        else:
            r_str = fmts[ri]

        # Build interval notation
        # For non-strict, the boundary roots (li, ri) are included (they are f=0)
        # UNLESS they are even-mult roots where the OTHER side doesn't satisfy.
        # Actually the boundary roots are always zeros, so they're included
        # for non-strict. But we need to check: is the boundary root already
        # "owned" by an adjacent segment? No — each boundary belongs to both.
        # For Casio style: non-strict always uses ≤/≥ at the boundary roots;
        # they are endpoints of the merged interval.

        # Build the interval piece
        if l_str is None and r_str is None:
            # entire real line segment — if strict with exclusions, skip "All Real Numbers"
            if strict and excl:
                interval_str = None   # pure exclusion, handled below
            else:
                interval_str = "All Real Numbers"
        elif l_str is None:
            # (-∞, r]
            bracket = "<" if strict else "≤"
            interval_str = f"x {bracket} {r_str}"
        elif r_str is None:
            # [l, +∞)
            bracket = "<" if strict else "≤"
            interval_str = f"{l_str} {bracket} x"
        else:
            # [l, r]
            bracket = "<" if strict else "≤"
            interval_str = f"{l_str} {bracket} x {bracket} {r_str}"

        # For strict: annotate even-mult excluded roots with "and x ≠ r"
        exclusion_str = ""
        if strict and excl:
            for ei in excl:
                exclusion_str += f" and x ≠ {fmts[ei]}"

        if interval_str is None:
            # Pure exclusion from all-reals segment: emit as "x ≠ r1 and x ≠ r2..."
            # Build from exclusion_str (starts with " and ")
            pure_excl = exclusion_str.strip()
            # Convert "and x ≠ 0 and x ≠ 2" → "x ≠ 0 and x ≠ 2"
            if pure_excl.startswith("and "):
                pure_excl = pure_excl[4:]
            result_parts.append(('interval', pure_excl, li, ri))
        else:
            result_parts.append(('interval', interval_str + exclusion_str, li, ri))

    # --- Step 4: also add even-mult boundary roots as standalone points
    # for non-strict, IF they sit between two non-satisfying segments.
    # These are even-mult roots that are NOT inside any satisfying segment
    # (already handled above as 'point' tuples).
    # Additionally: for non-strict, an odd-mult root that is the boundary between
    # a satisfying and non-satisfying segment is already included as the
    # endpoint of the satisfying segment (via ≤). ✓
    # And: even-mult root inside a satisfying segment is included via ≤ endpoints. ✓

    # --- Step 5: sort and format output ---
    # Sort: interval pieces by their left boundary index, points by root index
    def sort_key(p):
        if p[0] == 'point':
            return p[2]  # root index
        else:
            return p[2]  # left boundary index (-1, 0, 1, ...)

    result_parts.sort(key=sort_key)

    if not result_parts:
        return "No Solution"

    # Build final string
    output_pieces = []
    for p in result_parts:
        if p[0] == 'point':
            output_pieces.append(f"x = {p[1]}")
        else:
            output_pieces.append(p[1])

    return ", ".join(output_pieces)


# ================================================================
# PART 3 — SIGN INPUT
# ================================================================

def _input_sign(history: list):
    def out(line=""):
        print(line)
        history.append(line)

    out("Choose inequality sign:")
    out("1. > 0")
    out("2. < 0")
    out("3. >= 0")
    out("4. <= 0")

    raw = input("--> ").strip()
    history.append(f"--> {raw}")

    sign_map = {"1": ">", "2": "<", "3": ">=", "4": "<="}
    if raw not in sign_map:
        out("Error: Invalid choice")
        out()
        return None
    return sign_map[raw]


# ================================================================
# PART 4 — DEGREE SOLVERS (unified via sign-chart)
# ================================================================

def _solve_deg2(history: list) -> bool:
    def out(line=""):
        print(line)
        history.append(line)

    vals = {}
    for label in ["a", "b", "c"]:
        raw = input(f"Enter {label}: ").strip()
        history.append(f"Enter {label}: {raw}")
        try:
            vals[label] = float(raw)
        except ValueError:
            out("Error: Invalid coefficient")
            out()
            return True

    a = vals["a"]
    if abs(a) < 1e-9:
        out("Error: coefficient a cannot be zero")
        out()
        return True

    sign = _input_sign(history)
    if sign is None:
        return True

    coeffs = [vals["a"], vals["b"], vals["c"]]
    real_roots, leading_pos = _get_roots_exact(coeffs)

    out("--- Result ---")
    out(_build_solution(real_roots, leading_pos, sign))
    out()
    return True


def _solve_deg3(history: list) -> bool:
    def out(line=""):
        print(line)
        history.append(line)

    vals = {}
    for label in ["a", "b", "c", "d"]:
        raw = input(f"Enter {label}: ").strip()
        history.append(f"Enter {label}: {raw}")
        try:
            vals[label] = float(raw)
        except ValueError:
            out("Error: Invalid coefficient")
            out()
            return True

    a = vals["a"]
    if abs(a) < 1e-9:
        out("Error: coefficient a cannot be zero")
        out()
        return True

    sign = _input_sign(history)
    if sign is None:
        return True

    coeffs = [vals["a"], vals["b"], vals["c"], vals["d"]]
    real_roots, leading_pos = _get_roots_exact(coeffs)

    out("--- Result ---")
    out(_build_solution(real_roots, leading_pos, sign))
    out()
    return True


def _solve_deg4(history: list) -> bool:
    def out(line=""):
        print(line)
        history.append(line)

    vals = {}
    for label in ["a", "b", "c", "d", "e"]:
        raw = input(f"Enter {label}: ").strip()
        history.append(f"Enter {label}: {raw}")
        try:
            vals[label] = float(raw)
        except ValueError:
            out("Error: Invalid coefficient")
            out()
            return True

    a = vals["a"]
    if abs(a) < 1e-9:
        out("Error: coefficient a cannot be zero")
        out()
        return True

    sign = _input_sign(history)
    if sign is None:
        return True

    coeffs = [vals["a"], vals["b"], vals["c"], vals["d"], vals["e"]]
    real_roots, leading_pos = _get_roots_exact(coeffs)

    out("--- Result ---")
    out(_build_solution(real_roots, leading_pos, sign))
    out()
    return True


# ================================================================
# PART 5 — MAIN DISPATCHER
# ================================================================

def _solve_once(history: list) -> bool:
    def out(line=""):
        print(line)
        history.append(line)

    deg_raw = input("Choose degree (2 - 4): ").strip()
    history.append(f"Choose degree (2 - 4): {deg_raw}")

    if deg_raw == "0":
        return False

    try:
        degree = int(deg_raw)
    except ValueError:
        out("Error: Invalid input")
        out()
        return True

    if degree < 2 or degree > 4:
        out("Error: Degree must be between 2 and 4")
        out()
        return True

    if degree == 2:
        return _solve_deg2(history)
    elif degree == 3:
        return _solve_deg3(history)
    else:
        return _solve_deg4(history)


# ================================================================
# PART 6 — ENTRY POINT
# ================================================================

def poly_ineq_mode():
    """Entry point for Mode 12. Called by menu.py."""
    _clear()
    history = []

    print("--- POLYNOMIAL INEQUALITY ---")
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

        cmd = input("Press Enter for new inequality, '0' to exit: ").strip()
        print("\033[F\033[K", end="")

        if cmd == "0":
            _clear()
            return

        if cmd != "":
            _clear()
            print("Error: Invalid syntax")
            return

        try:
            keep_going = _solve_once(history)
        except SystemExit:
            raise
        except Exception as e:
            msg = f"Error: {e}"
            print(msg)
            history.append(msg)
            history.append("")
            keep_going = True

        if not keep_going:
            _clear()
            return
