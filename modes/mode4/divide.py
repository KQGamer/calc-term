# division.py
# -----------
# Division operation for Mode 4.

def divide(a: float,b: float) -> float:
    """Return the quotient of a and b."""
    if b==0:
        return "Error: Cannot divide by zero"
    return a/b