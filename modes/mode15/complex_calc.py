#complex_calc.py

#Receives AST from complex_parser.py → computes → returns a complex number.
#
#Conventions:
# - All intermediate results use Python's built-in complex type.
# - Math errors → raise ValueError("Math ERROR")
# - Syntax errors are caught by the parser and not re-handled here.

import math
import cmath

from .complex_parser import (
    parse,
    TT,
    Num, ImagUnit, Const, BinOp, UnaryOp, FuncCall, ConvertOp,
)


# ==============================================================
# PART 1 — CONFIGURATION
# Instead of passing angle_mode as a parameter to every function,
# a CalcState object holds the shared state.
# To change the angle mode, main.py simply updates state.angle_mode.
# ==============================================================

class CalcState:
    """
    Holds calculator state for the current session.
    Separated so main.py can share state with complex_calc.
    """
    def __init__(self):
        self.angle_mode: str = "DEG"    # "DEG" or "RAD"
        self.ans: complex   = complex(0) # Result of the previous calculation (Ans)

    def to_rad(self, angle: float) -> float:
        """Convert an angle to radians according to the current mode."""
        if self.angle_mode == "DEG":
            return math.radians(angle)
        return angle

    def from_rad(self, rad: float) -> float:
        """Convert radians back to the current angle unit."""
        if self.angle_mode == "DEG":
            return math.degrees(rad)
        return rad


# Default state — can be imported and modified by main.py
default_state = CalcState()


# ==============================================================
# PART 2 — EVALUATOR
# Traverses the AST recursively (tree-walk interpreter).
# ==============================================================

def _eval(node: object, state: CalcState) -> complex:
    """
    Main recursive function — receives an AST node, returns a complex value.
    Each node type is handled separately.
    """

    # --- Real number → convert to complex ---
    if isinstance(node, Num):
        return complex(node.value)

    # --- Imaginary unit i ---
    if isinstance(node, ImagUnit):
        return complex(0, 1)

    # --- Constants pi, e ---
    if isinstance(node, Const):
        if node.name == "pi":
            return complex(math.pi)
        if node.name == "e":
            return complex(math.e)

    # --- Binary operation ---
    if isinstance(node, BinOp):
        return _eval_binop(node, state)

    # --- Unary operation (negation, factorial) ---
    if isinstance(node, UnaryOp):
        return _eval_unaryop(node, state)

    # --- Function call ---
    if isinstance(node, FuncCall):
        return _eval_func(node, state)

    # --- Conversion operator ▶ ---
    if isinstance(node, ConvertOp):
        return _eval_convert(node, state)

    raise ValueError(f"Math ERROR")


def _eval_binop(node: BinOp, state: CalcState) -> complex:
    """Handle binary operations."""

    # Polar form r∠θ — special handling before evaluating both sides
    if node.op == TT.ANGLE:
        r_val   = _eval(node.left,  state)
        th_val  = _eval(node.right, state)

        # r and θ must be real numbers
        if abs(r_val.imag) > 1e-12 or abs(th_val.imag) > 1e-12:
            raise ValueError("r and θ in r∠θ must be real numbers")

        r  = r_val.real
        th = state.to_rad(th_val.real)   # Respect current DEG/RAD mode
        return cmath.rect(r, th)          # r * (cos θ + i sin θ)

    left  = _eval(node.left,  state)
    right = _eval(node.right, state)

    if node.op == TT.PLUS:
        return left + right

    if node.op == TT.MINUS:
        return left - right

    if node.op == TT.MUL:
        return left * right

    if node.op == TT.DIV:
        # Division by zero complex → Math ERROR
        if abs(right) < 1e-300:
            raise ValueError("division by zero")
        return left / right

    if node.op == TT.POW:
        # 0^0 → Math ERROR (Casio behavior)
        if abs(left) < 1e-300 and abs(right) < 1e-300:
            raise ValueError("0^0 is undefined")
        return left ** right

    raise ValueError("Math ERROR")


def _eval_unaryop(node: UnaryOp, state: CalcState) -> complex:
    """Handle unary operations."""
    val = _eval(node.operand, state)

    # Negation: -z
    if node.op == TT.MINUS:
        return -val

    # Factorial: n! — only valid for non-negative real integers
    if node.op == TT.FACT:
        if abs(val.imag) > 1e-9:
            raise ValueError("factorial is not defined for complex numbers")
        n = val.real
        if n < 0 or abs(n - round(n)) > 1e-9:
            raise ValueError("factorial requires a non-negative integer")
        return complex(math.factorial(int(round(n))))

    raise ValueError("Math ERROR")


def _eval_func(node: FuncCall, state: CalcState) -> complex:
    """Handle function calls."""

    # Evaluate all arguments first
    args = [_eval(a, state) for a in node.args]

    f = node.func

    # --- Trigonometric functions (argument is an angle → convert to radians) ---
    if f == TT.SIN:
        return cmath.sin(complex(0, 0) + _angle_to_rad(args[0], state))
    if f == TT.COS:
        return cmath.cos(_angle_to_rad(args[0], state))
    if f == TT.TAN:
        z = _angle_to_rad(args[0], state)
        # Check for undefined tan (cos = 0)
        c = cmath.cos(z)
        if abs(c) < 1e-12:
            raise ValueError("tan is undefined at this angle")
        return cmath.sin(z) / c

    # --- Inverse trigonometric functions (return angle → convert from radians) ---
    if f == TT.ASIN:
        _check_real_domain_asin(args[0])
        return complex(state.from_rad(cmath.asin(args[0]).real))
    if f == TT.ACOS:
        _check_real_domain_acos(args[0])
        return complex(state.from_rad(cmath.acos(args[0]).real))
    if f == TT.ATAN:
        # atan is always defined for real inputs
        if abs(args[0].imag) > 1e-9:
            raise ValueError("atan is only defined for real numbers")
        return complex(state.from_rad(math.atan(args[0].real)))

    # --- Logarithm ---
    if f == TT.LN:
        if abs(args[0]) < 1e-300:
            raise ValueError("ln(0) is undefined")
        return cmath.log(args[0])
    if f == TT.LOG10:
        if abs(args[0]) < 1e-300:
            raise ValueError("log(0) is undefined")
        return cmath.log10(args[0])
    if f == TT.LOG:
        x, base = args[0], args[1]
        if abs(x) < 1e-300:
            raise ValueError("log(0,...) is undefined")
        if abs(base) < 1e-300 or abs(base - 1) < 1e-9:
            raise ValueError("invalid logarithm base")
        return cmath.log(x) / cmath.log(base)

    # --- Exponential ---
    if f == TT.EXP:
        return cmath.exp(args[0])

    # --- Square root (accepts negative input → returns complex) ---
    if f == TT.SQRT:
        # Normalize -0j → +0j before taking sqrt
        # because cmath.sqrt(-4-0j) = -2j but cmath.sqrt(-4+0j) = 2j
        z = args[0]
        z = complex(z.real, 0.0 if z.imag == 0 else z.imag)
        return cmath.sqrt(z)

    # --- Absolute value (modulus) ---
    if f == TT.ABS:
        return complex(abs(args[0]))   # Result is a real number

    # --- Arg(z): argument angle ---
    if f == TT.ARG:
        z = args[0]
        if abs(z) < 1e-300:
            raise ValueError("Arg(0) is undefined")
        # cmath.phase returns radians → convert according to angle_mode
        return complex(state.from_rad(cmath.phase(z)))

    # --- Conjg(z): complex conjugate ---
    if f == TT.CONJG:
        z = args[0]
        return complex(z.real, -z.imag)

    # --- ReP(z): real part ---
    if f == TT.REP:
        return complex(args[0].real)

    # --- ImP(z): imaginary part ---
    if f == TT.IMP:
        return complex(args[0].imag)

    # --- nCr, nPr, gcd, lcm — integers only ---
    if f in (TT.NCR, TT.NPR, TT.GCD, TT.LCM):
        return _eval_integer_func(f, args)

    raise ValueError("Math ERROR")


def _eval_convert(node: ConvertOp, state: CalcState) -> complex:
    """
    Handle ▶ r∠θ and ▶ a+bi conversion operators.
    Result is still complex — formatting is handled in complex_format.py.
    Uses a tag so complex_format.py knows which form to display.
    """
    z = _eval(node.operand, state)
    # Tag the result with display format info via wrapper
    if node.op == TT.TO_POLAR:
        return _PolarTagged(z, state)
    if node.op == TT.TO_RECT:
        return z   # Already in rectangular form


def _angle_to_rad(z: complex, state: CalcState) -> complex:
    """
    Convert an angle argument to radians.
    If z is real → apply to_rad.
    If z is complex → leave unchanged (complex trig does not need conversion).
    """
    if abs(z.imag) < 1e-12:
        return complex(state.to_rad(z.real))
    return z


def _check_real_domain_asin(z: complex):
    """asin/acos of a real number is only valid in [-1, 1]."""
    if abs(z.imag) < 1e-9 and (z.real < -1 - 1e-9 or z.real > 1 + 1e-9):
        raise ValueError("asin/acos input out of domain [-1, 1]")


def _check_real_domain_acos(z: complex):
    _check_real_domain_asin(z)


def _eval_integer_func(f: TT, args: list[complex]) -> complex:
    """Handle functions that only accept real integers: nCr, nPr, gcd, lcm."""
    int_args = []
    for a in args:
        if abs(a.imag) > 1e-9:
            raise ValueError(f"{f.name} is not defined for complex numbers")
        if abs(a.real - round(a.real)) > 1e-9:
            raise ValueError(f"{f.name} requires integer arguments")
        int_args.append(int(round(a.real)))

    n, r = int_args[0], int_args[1]

    if f == TT.NCR:
        if r < 0 or n < r:
            raise ValueError("invalid nCr (n < r or r < 0)")
        return complex(math.comb(n, r))

    if f == TT.NPR:
        if r < 0 or n < r:
            raise ValueError("invalid nPr (n < r or r < 0)")
        return complex(math.perm(n, r))

    if f == TT.GCD:
        return complex(math.gcd(abs(n), abs(r)))

    if f == TT.LCM:
        return complex(math.lcm(abs(n), abs(r)))


# ==============================================================
# Wrapper to tag a result for polar display
# ==============================================================

class _PolarTagged:
    """
    Internal wrapper — marks a complex number to be formatted as r∠θ.
    complex_format.py checks isinstance to decide the display format.
    """
    def __init__(self, z: complex, state: CalcState):
        self.z     = z
        self.state = state


# ==============================================================
# PART 3 — PUBLIC API
# The only function that main.py needs to call.
# ==============================================================

def evaluate(expr: str, state: CalcState = None) -> object:
    """
    Parse and evaluate a complex number expression.

    Args:
        expr:  Expression string entered by the user.
               Examples: "2+3i", "(1+i)^2", "Arg(3+4i)", "3∠45 ▶ a+bi"
        state: CalcState — holds angle_mode and Ans.
               If None, uses default_state (DEG).

    Returns:
        - complex: standard complex result
        - _PolarTagged: result to be displayed as r∠θ
          (complex_format.py handles the distinction)

    Raises:
        SyntaxError: Expression has invalid syntax.
        ValueError:  Math error (division by zero, out of domain, etc.).
    """
    if state is None:
        state = default_state

    ast = parse(expr)
    result = _eval(ast, state)

    # Update Ans if result is a standard complex number
    if isinstance(result, complex):
        state.ans = result
    elif isinstance(result, _PolarTagged):
        state.ans = result.z

    return result
