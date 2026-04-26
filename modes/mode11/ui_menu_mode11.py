# ui_menu_mode11.py
# ------------------
# UI loop for Mode 11 — Simultaneous Equation (2 - 4 Variables).

import os
import numpy as np


def _clear():
    os.system("cls" if os.name == "nt" else "clear")


def _solve_once(history: list) -> bool:
    """
    Run one simultaneous equation calculation.
    Appends all printed lines to history for reprint.
    Returns False if user wants to exit.
    """

    def out(line=""):
        print(line)
        history.append(line)

    n_raw = input("Choose number of variables (2 - 4): ").strip()
    history.append(f"Choose number of variables (2 - 4): {n_raw}")

    if n_raw == "0":
        return False

    try:
        n = int(n_raw)
    except ValueError:
        out("Error: Invalid input")
        out()
        return True

    if n < 2 or n > 4:
        out("Error: Number of variables must be between 2 and 4")
        out()
        return True

    variables = ["x", "y", "z", "t"][:n]
    A = []
    B = []

    for i in range(n):
        out(f"Equation {i + 1}:")
        row = []
        for v in variables:
            raw = input(f"  Coefficient of {v}: ").strip()
            history.append(f"  Coefficient of {v}: {raw}")
            if raw == "0" and v == variables[0] and i == 0:
                # allow 0 as coefficient — not exit
                pass
            try:
                row.append(float(raw))
            except ValueError:
                out("Error: Invalid coefficient")
                out()
                return True

        const_raw = input(f"  Constant term: ").strip()
        history.append(f"  Constant term: {const_raw}")
        try:
            B.append(float(const_raw))
        except ValueError:
            out("Error: Invalid constant term")
            out()
            return True

        A.append(row)

    A_np  = np.array(A, dtype=float)
    B_np  = np.array(B, dtype=float)
    aug   = np.hstack([A_np, B_np.reshape(-1, 1)])

    rank_A   = np.linalg.matrix_rank(A_np)
    rank_aug = np.linalg.matrix_rank(aug)

    out("--- Result ---")

    if rank_A < rank_aug:
        out("No solution")
        out()
        return True

    if rank_A < n:
        out("Infinite solutions")
        out()
        return True

    # Unique solution
    try:
        sol = np.linalg.solve(A_np, B_np)
    except np.linalg.LinAlgError:
        out("Error: Singular matrix")
        out()
        return True

    for i, v in enumerate(variables):
        val = round(sol[i], 9)
        val = int(val) if val == int(val) else val
        out(f"{v} = {val}")
    out()

    return True


def simul_eqn_mode():
    """Entry point for Mode 11. Called by menu.py."""
    _clear()
    history = []

    print("--- SIMULTANEOUS EQUATION ---")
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

        cmd = input("Press Enter for new equation, '0' to exit: ").strip()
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
