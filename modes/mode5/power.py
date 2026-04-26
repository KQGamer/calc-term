# power.py
# -----------
# Power operation for Mode 5.

def power(a: float,b: float) -> float:
    """Return a raised to the power of b."""
    if a==0 and b==0:
        return "Error: 0^0 is undefined"
    return a**b