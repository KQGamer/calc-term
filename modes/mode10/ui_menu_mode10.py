# ui_menu_mode10.py
# ------------------
# UI loop for Mode 10 — Random Integer.

import os
import random


def _clear():
    os.system("cls" if os.name == "nt" else "clear")


def _input_ab(history: list):
    """
    Prompt user for a and b. Returns (a, b) or None on error/exit.
    Appends all output to history.
    """
    def out(line=""):
        print(line)
        history.append(line)

    a_raw = input("Enter a: ").strip()
    history.append(f"Enter a: {a_raw}")

    if a_raw == "back":
        return "back"

    b_raw = input("Enter b: ").strip()
    history.append(f"Enter b: {b_raw}")

    if b_raw == "back":
        return "back"

    try:
        a = int(a_raw)
        b = int(b_raw)
    except ValueError:
        out("Error: Please enter valid integers")
        out()
        return None

    LIMIT = 10 ** 9
    if abs(a) > LIMIT or abs(b) > LIMIT:
        out(f"Error: Values must be between -{LIMIT} and {LIMIT}")
        out()
        return None

    if b < a:
        out("Error: b must be greater than or equal to a")
        out()
        return None

    return (a, b)


def ran_int_mode():
    _clear()
    history = []

    def out(line=""):
        print(line)
        history.append(line)

    # Banner — shown once
    print("--- RANDOM INTEGER MODE ---")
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

    while True:
        # Input a, b
        result = _input_ab(history)

        if result == "back":
            _clear()
            return

        if result is None:
            # Error already printed and appended — reprint and retry
            _clear()
            for line in history:
                print(line)
            continue

        a, b = result
        out(f"Random integers from {a} to {b}")

        # Generate loop
        while True:
            cmd = input("Press Enter to generate, '0' to change range, 'back' to exit: ").strip().lower()
            print("\033[F\033[K", end="")

            if cmd == "back":
                _clear()
                return

            if cmd == "0":
                out()
                break

            if cmd == "":
                num = random.randint(a, b)
                out(f"-> {num}")
                continue

            # Invalid key
            print("\033[F\033[K", end="")

        # Reprint before next a, b input
        _clear()
        for line in history:
            print(line)
