# ui_menu_mode8.py
# ----------------
# UI loop for Mode 8 — Polynomial Equation (Degree 1 - 4).

import os
import math
import numpy as np


def _clear():
    os.system("cls" if os.name == "nt" else "clear")


def _solve_once(history: list) -> bool:
    """
    Run one polynomial equation calculation.
    Appends all printed lines to history for reprint.
    Returns False if user wants to exit.
    """

    def out(line=""):
        print(line)
        history.append(line)

    deg_raw = input("Choose degree (1 - 4): ").strip()
    history.append(f"Choose degree (1 - 4): {deg_raw}")

    try:
        degree = int(deg_raw)
    except ValueError:
        out("Error: Invalid degree input")
        out()
        return True

    if degree < 1 or degree > 4:
        out("Error: Degree must be between 1 and 4")
        out()
        return True

    # Degree 1
    if degree == 1:
        a_raw = input("Enter a: ").strip()
        b_raw = input("Enter b: ").strip()
        history.append(f"Enter a: {a_raw}")
        history.append(f"Enter b: {b_raw}")
        a, b = float(a_raw), float(b_raw)

        if a == 0 and b == 0:
            out("--- Result ---")
            out("Infinite solutions")
            out()
            return True
        if a == 0:
            out("--- Result ---")
            out("No solution")
            out()
            return True
        out("--- Result ---")
        out("Type: One unique solution")
        out(f"x = {-b / a}")
        out()
        return True

    # Degree 2
    if degree == 2:
        a_raw = input("Enter a: ").strip()
        b_raw = input("Enter b: ").strip()
        c_raw = input("Enter c: ").strip()
        history.append(f"Enter a: {a_raw}")
        history.append(f"Enter b: {b_raw}")
        history.append(f"Enter c: {c_raw}")
        a, b, c = float(a_raw), float(b_raw), float(c_raw)
        EPS   = 1e-9

        if abs(a) < EPS:
            out("Error: coefficient a cannot be zero")
            out()
            return True
        
        out("--- Result ---")
        EPS   = 1e-9
        delta = b * b - 4 * a * c
        if delta < -EPS:
            rp = -b / (2 * a)
            ip = math.sqrt(-delta) / (2 * a)
            out("Type: Two complex roots")
            out(f"x1 = {rp:.6f} + {abs(ip):.6f}i")
            out(f"x2 = {rp:.6f} - {abs(ip):.6f}i")
            out()
        elif abs(delta) <= EPS:
            out("Type: One double root")
            out(f"x = {-b / (2 * a)}")
            out()
        else:
            sd = math.sqrt(delta)
            out("Type: Two distinct real roots")
            out(f"x1 = {(-b + sd) / (2 * a)}")
            out(f"x2 = {(-b - sd) / (2 * a)}")
            out()
        return True

    # Degree 3 and 4
    labels = ["a", "b", "c", "d", "e"]
    coeffs = []
    EPS = 1e-9
    for i in range(degree + 1):
        raw = input(f"Enter {labels[i]}: ").strip()
        history.append(f"Enter {labels[i]}: {raw}")
        coeffs.append(float(raw))

    if abs(coeffs[0]) < EPS:
        out("Error: leading coefficient cannot be zero")
        out()
        return True

    if all(c == 0 for c in coeffs):
        out("Error: all coefficients are zero")
        out()
        return True

    roots         = np.roots(coeffs)
    real_roots    = [float(round(r.real, 6)) for r in roots if abs(r.imag) < 1e-6]
    complex_roots = [r for r in roots if abs(r.imag) >= 1e-6]

    def count_mult(vals):
        d = {}
        for v in vals:
            d[v] = d.get(v, 0) + 1
        return d

    rc = count_mult(real_roots)
    out("--- Result ---")

    if degree == 3:
        if len(real_roots) == 3:
            out("Type: 3 distinct real roots" if len(rc) == 3
                else "Type: One real triple root" if 3 in rc.values()
                else "Type: One real root and one double root")
        elif len(real_roots) == 1:
            out("Type: One real root and two complex conjugate roots")

    if degree == 4:
        if len(real_roots) == 4:
            out("Type: 4 distinct real roots" if len(rc) == 4
                else "Type: One triple root and one single root" if 3 in rc.values()
                else "Type: Two double real roots" if list(rc.values()).count(2) == 2
                else "Type: Real roots with multiplicities")
        elif len(real_roots) == 2:
            out("Type: 2 distinct real roots" if len(rc) == 2 else "Type: One double real root")
            out("Plus 2 complex conjugate roots")
        elif len(real_roots) == 0:
            out("Type: All roots are complex (two conjugate pairs)")

    if real_roots:
        out("Real roots:")
        for r in rc:
            out(f"  x = {r} (multiplicity {rc[r]})")
        if not complex_roots:
            out()

    if complex_roots:
        out("Complex roots:")
        for r in complex_roots:
            sign = "+" if r.imag >= 0 else "-"
            out(f"  x = {round(r.real,6)} {sign} {round(abs(r.imag),6)}i")
        out()

    return True

def poly_eqn():
    _clear()
    history = []

    # Show banner once
    print("--- POLYNOMIAL EQUATION ---")
    print("Press Enter to start")
    print("Enter 0 to exit")

    confirm = input().strip()
    if confirm == "0":
        _clear()
        return
    
    if confirm == "":
        _clear()
        pass

    if confirm != "":
        _clear()
        print("Error: Invalid syntax")
        return

    first = True
    while True:
        if not first:
            # Reprint all previous equations before starting next one
            _clear()
            for line in history:
                print(line)
            # blank separator before new equation

        first = False

        # Check for exit before asking degree
        cmd = input("Press Enter for new equation, '0' to exit: ").strip()

        if cmd == "0":
            _clear()
            return
        
        if cmd == "":
            print("\033[F\033[K", end="")
            pass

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
            print("=> Return to main menu.")
            return
