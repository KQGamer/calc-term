# nth_root.py
# ---------------
# Calculate the n-th root of a (a^(1/n)) for Mode 6.

def nth_root(a: float, n: float) -> float: 
    """Return the n-th root of a."""
    if a<0:
        return "Error: Cannot take square root of negative number"
    elif n==0:
        return "Root degree zero is undefined"
    else:
        result=a**(1/n)
        return f"{result}"