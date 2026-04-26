# calc_eval.py
# ------------
# Evaluator for Mode 9 — Expression Calculator.
# Receives AST from calc_parser.py → computes → returns float.
#
# Conventions:
#   - All results are Python float.
#   - Math errors   → raise ValueError("Math ERROR: <reason>")
#   - Syntax errors → already caught by parser, not re-handled here.

import math
import random

from .calc_parser import (
    parse,
    TT,
    Num, Const, Var, BinOp, UnaryOp, FuncCall,
    MixedNumber, DivR, Percent, EngPrefix,
    Deriv, Integ, Sigma, Prod, ConvOp,
    _ENG_PREFIXES,
)
from .conv_table  import convert_by_name
from .const_table import CONST_VALUES


# ================================================================
# PART 1 — CALCULATOR STATE
# ================================================================

class CalcState:
    """
    Holds shared calculator state across expressions.
    Persisted angle_mode is loaded/saved by ui_menu.py.
    """

    def __init__(self, angle_mode: str = "DEG"):
        self.angle_mode: str   = angle_mode   # "DEG", "RAD", "GRA"
        self.ans        : float = 0.0
        self.pre_ans    : float = 0.0

    def to_rad(self, angle: float) -> float:
        """Convert angle to radians according to current mode."""
        if self.angle_mode == "DEG":
            return math.radians(angle)
        if self.angle_mode == "GRA":
            return angle * math.pi / 200.0
        return angle   # RAD

    def from_rad(self, rad: float) -> float:
        """Convert radians to current angle unit."""
        if self.angle_mode == "DEG":
            return math.degrees(rad)
        if self.angle_mode == "GRA":
            return rad * 200.0 / math.pi
        return rad   # RAD

    def update_ans(self, value: float) -> None:
        """Shift Ans → PreAns, then store new value as Ans."""
        self.pre_ans = self.ans
        self.ans     = value


# Default state — ui_menu.py will create its own instance
default_state = CalcState()


# ================================================================
# PART 2 — SPECIAL RESULT TYPE
# ================================================================

class DivRResult:
    """
    Result of ÷R operation — carries both quotient and remainder.
    calc_format.py will display it as  "Q=<q>  R=<r>".
    """
    def __init__(self, quotient: int, remainder: int):
        self.quotient  = quotient
        self.remainder = remainder

    def __repr__(self) -> str:
        return f"DivRResult(Q={self.quotient}, R={self.remainder})"


# ================================================================
# PART 3 — CORE EVALUATOR
# ================================================================

def _eval(node: object, state: CalcState) -> float:
    """
    Recursively evaluate an AST node → float.
    Raises ValueError for all math errors.
    """

    # ── Literals ──────────────────────────────────────────────────
    if isinstance(node, Num):
        return node.value

    if isinstance(node, Const):
        if node.name == "pi":
            return math.pi
        if node.name == "e":
            return math.e
        raise ValueError(f"Math ERROR: unknown constant '{node.name}'")

    if isinstance(node, Var):
        # Check scientific constants first (e.g. NA, mp, c0)
        if node.name in CONST_VALUES:
            return CONST_VALUES[node.name]
        # Var should only appear inside calculus nodes (substituted before eval)
        raise ValueError("Math ERROR: variable 'x' used outside calculus context")

    # ── Binary operations ──────────────────────────────────────────
    if isinstance(node, BinOp):
        return _eval_binop(node, state)

    # ── Unary operations ───────────────────────────────────────────
    if isinstance(node, UnaryOp):
        return _eval_unaryop(node, state)

    # ── Function calls ─────────────────────────────────────────────
    if isinstance(node, FuncCall):
        return _eval_func(node, state)

    # ── Mixed number ───────────────────────────────────────────────
    if isinstance(node, MixedNumber):
        return _eval_mixed(node, state)

    # ── Integer division with remainder ───────────────────────────
    if isinstance(node, DivR):
        return _eval_divr(node, state)

    # ── Percent ────────────────────────────────────────────────────
    if isinstance(node, Percent):
        return _eval_percent(node, state)

    # ── Engineering prefix ─────────────────────────────────────────
    if isinstance(node, EngPrefix):
        value = _eval(node.value, state)
        exp   = _ENG_PREFIXES[node.prefix]
        return value * (10 ** exp)

    # ── Unit conversion postfix ──────────────────────────────────
    if isinstance(node, ConvOp):
        # If operand is a bare Var (unit name without a value),
        # it means user typed 'oz->g' without a number — Math ERROR
        if isinstance(node.operand, Var):
            raise ValueError(
                f"Math ERROR: missing value before '{node.operand.name}->{node.func_name}'"
            )
        value = _eval(node.operand, state)
        return convert_by_name(value, node.func_name)

    # ── Calculus nodes ─────────────────────────────────────────────
    if isinstance(node, Deriv):
        return _eval_deriv(node, state)

    if isinstance(node, Integ):
        return _eval_integ(node, state)

    if isinstance(node, Sigma):
        return _eval_sigma(node, state)

    if isinstance(node, Prod):
        return _eval_prod(node, state)

    raise ValueError("Math ERROR: unknown AST node")


# ================================================================
# PART 4 — BINARY OPERATIONS
# ================================================================

def _eval_binop(node: BinOp, state: CalcState) -> float:
    # Special case: BinOp(MUL, value, ConvOp(Var(unit), right_unit))
    # This happens when user writes: 10in->cm
    # Parser produces: BinOp(MUL, Num(10), ConvOp(Var('in'), 'cm'))
    # We reconstruct func_name as 'in->cm' and apply to Num(10)
    if (node.op == TT.MUL
            and isinstance(node.right, ConvOp)
            and isinstance(node.right.operand, Var)):
        value     = _eval(node.left, state)
        func_name = f"{node.right.operand.name}->{node.right.func_name}"
        return convert_by_name(value, func_name)

    left  = _eval(node.left,  state)
    right = _eval(node.right, state)

    if node.op == TT.PLUS:
        return left + right

    if node.op == TT.MINUS:
        return left - right

    if node.op == TT.MUL:
        return left * right

    if node.op == TT.DIV:
        if right == 0:
            raise ValueError("Math ERROR: division by zero")
        return left / right

    if node.op == TT.POW:
        # 0^0 → Math ERROR
        if left == 0 and right == 0:
            raise ValueError("Math ERROR: 0^0 is undefined")
        # Negative base with non-integer exponent → Math ERROR
        if left < 0 and right != int(right):
            raise ValueError(
                "Math ERROR: negative base with non-integer exponent"
            )
        try:
            return left ** right
        except OverflowError:
            raise ValueError("Math ERROR: overflow")

    raise ValueError(f"Math ERROR: unknown binary operator {node.op}")


# ================================================================
# PART 5 — UNARY OPERATIONS
# ================================================================

def _eval_unaryop(node: UnaryOp, state: CalcState) -> float:
    val = _eval(node.operand, state)

    if node.op == TT.MINUS:
        return -val

    if node.op == TT.FACT:
        if val < 0 or val != int(val):
            raise ValueError(
                "Math ERROR: factorial requires a non-negative integer"
            )
        n = int(val)
        if n > 69:
            raise ValueError(
                "Math ERROR: factorial argument too large (max 69)"
            )
        return float(math.factorial(n))

    raise ValueError(f"Math ERROR: unknown unary operator {node.op}")


# ================================================================
# PART 6 — FUNCTION CALLS
# ================================================================

def _eval_func(node: FuncCall, state: CalcState) -> float:
    f = node.func

    # ── Ran# ──────────────────────────────────────────────────────
    if f == TT.RANNUM:
        # Returns random float in [0, 1) with 3 decimal places
        return round(random.random(), 3)

    # Evaluate all arguments
    args = [_eval(a, state) for a in node.args]

    # ── Trigonometric ─────────────────────────────────────────────
    if f == TT.SIN:
        return _clean(math.sin(state.to_rad(args[0])))
    if f == TT.COS:
        return _clean(math.cos(state.to_rad(args[0])))
    if f == TT.TAN:
        rad = state.to_rad(args[0])
        c   = math.cos(rad)
        if abs(c) < 1e-12:
            raise ValueError("Math ERROR: tan is undefined at this angle")
        return _clean(math.sin(rad) / c)

    # ── Inverse trigonometric ─────────────────────────────────────
    if f == TT.ASIN:
        if abs(args[0]) > 1 + 1e-9:
            raise ValueError("Math ERROR: asin domain is [-1, 1]")
        return state.from_rad(math.asin(max(-1.0, min(1.0, args[0]))))
    if f == TT.ACOS:
        if abs(args[0]) > 1 + 1e-9:
            raise ValueError("Math ERROR: acos domain is [-1, 1]")
        return state.from_rad(math.acos(max(-1.0, min(1.0, args[0]))))
    if f == TT.ATAN:
        return state.from_rad(math.atan(args[0]))

    # ── Hyperbolic ────────────────────────────────────────────────
    if f == TT.SINH:
        return math.sinh(args[0])
    if f == TT.COSH:
        return math.cosh(args[0])
    if f == TT.TANH:
        return math.tanh(args[0])

    # ── Inverse hyperbolic ────────────────────────────────────────
    if f == TT.ASINH:
        return math.asinh(args[0])
    if f == TT.ACOSH:
        if args[0] < 1 - 1e-9:
            raise ValueError("Math ERROR: acosh domain is [1, ∞)")
        return math.acosh(max(1.0, args[0]))
    if f == TT.ATANH:
        if abs(args[0]) >= 1 - 1e-9:
            raise ValueError("Math ERROR: atanh domain is (-1, 1)")
        return math.atanh(args[0])

    # ── Roots ─────────────────────────────────────────────────────
    if f == TT.SQRT:
        if args[0] < 0:
            raise ValueError("Math ERROR: sqrt of negative number")
        return math.sqrt(args[0])
    if f == TT.CBRT:
        # Correct handling of negative: cbrt(-8) = -2
        x = args[0]
        return math.copysign(abs(x) ** (1/3), x)
    if f == TT.NRT:
        n, x = args[0], args[1]
        if n == 0:
            raise ValueError("Math ERROR: root degree cannot be zero")
        if x < 0 and n != int(n):
            raise ValueError(
                "Math ERROR: negative radicand with non-integer degree"
            )
        if x < 0:
            return -abs(x) ** (1 / n)
        return x ** (1 / n)

    # ── Exponential & logarithm ───────────────────────────────────
    if f == TT.EXP:
        try:
            return math.exp(args[0])
        except OverflowError:
            raise ValueError("Math ERROR: overflow in exp")
    if f == TT.LN:
        if args[0] <= 0:
            raise ValueError("Math ERROR: ln domain is (0, ∞)")
        return math.log(args[0])
    if f == TT.LOG10:
        if args[0] <= 0:
            raise ValueError("Math ERROR: log domain is (0, ∞)")
        return math.log10(args[0])
    if f == TT.LOG:
        x, base = args[0], args[1]
        if x <= 0:
            raise ValueError("Math ERROR: log domain is (0, ∞)")
        if base <= 0 or abs(base - 1) < 1e-9:
            raise ValueError("Math ERROR: invalid logarithm base")
        return math.log(x) / math.log(base)

    # ── Misc ──────────────────────────────────────────────────────
    if f == TT.ABS:
        return abs(args[0])
    if f == TT.INT:
        # Truncate toward zero (like C trunc)
        return math.trunc(args[0])
    if f == TT.INTG:
        # Floor function
        return math.floor(args[0])
    if f == TT.RND:
        # Round to 10 significant digits (Casio display precision)
        x = args[0]
        if x == 0:
            return 0.0
        from math import log10, floor
        digits = 10 - 1 - floor(log10(abs(x)))
        return round(x, int(digits))

    # ── Combinatorics ─────────────────────────────────────────────
    if f in (TT.NCR, TT.NPR, TT.GCD, TT.LCM):
        return _eval_integer_func(f, args)

    # ── Random integer ────────────────────────────────────────────
    if f == TT.RANINT:
        a, b = int(round(args[0])), int(round(args[1]))
        if a > b:
            raise ValueError("Math ERROR: RanInt requires a ≤ b")
        LIMIT = 10 ** 9
        if abs(a) > LIMIT or abs(b) > LIMIT:
            raise ValueError("Math ERROR: values must be between -1e9 and 1e9")
        return float(random.randint(a, b))

    # ── Polar / Rectangular conversion ───────────────────────────
    if f == TT.POL:
        x, y  = args[0], args[1]
        r     = math.hypot(x, y)
        theta = state.from_rad(math.atan2(y, x))
        # Returns r; theta stored as side effect (Casio stores in variable)
        # We return r and print theta as secondary output in format layer
        return _PolResult(r, theta)
    if f == TT.REC:
        r, theta = args[0], args[1]
        rad = state.to_rad(theta)
        x   = r * math.cos(rad)
        y   = r * math.sin(rad)
        return _RecResult(x, y)

    raise ValueError(f"Math ERROR: unknown function {f.name}")


def _eval_integer_func(f: TT, args: list[float]) -> float:
    """Handle functions that require integer arguments."""
    int_args = []
    for a in args:
        if abs(a - round(a)) > 1e-9:
            raise ValueError(
                f"Math ERROR: {f.name} requires integer arguments"
            )
        int_args.append(int(round(a)))

    n, r = int_args[0], int_args[1]

    if f == TT.NCR:
        if r < 0 or n < r:
            raise ValueError("Math ERROR: invalid nCr (n < r or r < 0)")
        return float(math.comb(n, r))
    if f == TT.NPR:
        if r < 0 or n < r:
            raise ValueError("Math ERROR: invalid nPr (n < r or r < 0)")
        return float(math.perm(n, r))
    if f == TT.GCD:
        return float(math.gcd(abs(n), abs(r)))
    if f == TT.LCM:
        return float(math.lcm(abs(n), abs(r)))


# ================================================================
# PART 7 — SPECIAL EVALUATORS
# ================================================================

def _eval_mixed(node: MixedNumber, state: CalcState) -> float:
    """
    Mixed number: whole_numer/denom
    Example: 2_1/3 → 2 + 1/3 = 7/3
    Sign of whole part propagates: -2_1/3 → -(2 + 1/3)
    """
    whole = _eval(node.whole, state)
    numer = _eval(node.numer, state)
    denom = _eval(node.denom, state)

    if denom == 0:
        raise ValueError("Math ERROR: division by zero in mixed number")

    sign = -1 if whole < 0 else 1
    return whole + sign * (numer / denom)


def _eval_divr(node: DivR, state: CalcState) -> "DivRResult":
    """
    Integer division with remainder: a ÷R b → DivRResult(Q, R)
    Example: 17 ÷R 3 → Q=5, R=2
    Sign follows the dividend (like Casio).
    """
    a = _eval(node.left,  state)
    b = _eval(node.right, state)

    if b == 0:
        raise ValueError("Math ERROR: division by zero in ÷R")
    if abs(a - round(a)) > 1e-9 or abs(b - round(b)) > 1e-9:
        raise ValueError("Math ERROR: ÷R requires integer operands")

    ia, ib  = int(round(a)), int(round(b))
    quotient  = int(ia / ib)   # truncate toward zero
    remainder = ia - quotient * ib
    return DivRResult(quotient, remainder)


def _eval_percent(node: Percent, state: CalcState) -> float:
    """
    Context-aware percent (Wolfram/Google behavior):
      200 + 5%  → context=200 → 200 × 0.05 = 10  (added to 200 = 210)
      200 - 5%  → context=200 → 200 × 0.05 = 10  (subtracted = 190)
      200 * 5%  → context=None → 5 × 0.01 = 0.05 (× 200 = 10)
      5%        → context=None → 0.05
    """
    operand = _eval(node.operand, state)

    if node.context is not None:
        context_val = _eval(node.context, state)
        return context_val * operand * 0.01

    return operand * 0.01


# ================================================================
# PART 8 — CALCULUS EVALUATORS
# ================================================================

def _eval_deriv(node: Deriv, state: CalcState) -> float:
    """
    Numerical derivative using symmetric difference quotient:
      f'(x) ≈ (f(x+h) - f(x-h)) / (2h)
    h is chosen adaptively for best accuracy.
    """
    point = _eval(node.point, state)
    h     = max(1e-5, abs(point) * 1e-5)   # adaptive step

    def f(x: float) -> float:
        return _eval_with_var(node.func_ast, "x", x, state)

    try:
        result = (f(point + h) - f(point - h)) / (2 * h)
    except Exception:
        raise ValueError("Math ERROR: derivative computation failed")

    return _clean(result)


def _eval_integ(node: Integ, state: CalcState) -> float:
    """
    Numerical definite integral using 5-point Gaussian quadrature
    applied over multiple sub-intervals for accuracy.
    ∫(f(x), lo, hi)
    """
    lo = _eval(node.lo, state)
    hi = _eval(node.hi, state)

    if lo == hi:
        return 0.0

    # Gauss-Legendre 5-point nodes and weights on [-1, 1]
    _GL_NODES = [
        -0.9061798459, -0.5384693101, 0.0,
         0.5384693101,  0.9061798459,
    ]
    _GL_WEIGHTS = [
        0.2369268851, 0.4786286705, 0.5688888889,
        0.4786286705, 0.2369268851,
    ]

    N_INTERVALS = 100   # sub-intervals for accuracy

    def f(x: float) -> float:
        return _eval_with_var(node.func_ast, "x", x, state)

    dx     = (hi - lo) / N_INTERVALS
    result = 0.0

    for i in range(N_INTERVALS):
        a = lo + i * dx
        b = a  + dx
        mid  = (a + b) / 2
        half = (b - a) / 2
        segment = sum(
            w * f(mid + half * t)
            for t, w in zip(_GL_NODES, _GL_WEIGHTS)
        )
        result += half * segment

    return result


def _eval_sigma(node: Sigma, state: CalcState) -> float:
    """
    Summation: Σ f(x) for x = lo to hi (inclusive, integer steps).
    """
    lo = _eval(node.lo, state)
    hi = _eval(node.hi, state)

    if abs(lo - round(lo)) > 1e-9 or abs(hi - round(hi)) > 1e-9:
        raise ValueError("Math ERROR: sigma bounds must be integers")

    ilo, ihi = int(round(lo)), int(round(hi))
    if ilo > ihi:
        raise ValueError("Math ERROR: sigma lower bound > upper bound")
    if ihi - ilo > 10_000:
        raise ValueError("Math ERROR: sigma range too large (max 10000)")

    total = 0.0
    for k in range(ilo, ihi + 1):
        total += _eval_with_var(node.func_ast, node.var, float(k), state)
    return total


def _eval_prod(node: Prod, state: CalcState) -> float:
    """
    Product: Π f(x) for x = lo to hi (inclusive, integer steps).
    """
    lo = _eval(node.lo, state)
    hi = _eval(node.hi, state)

    if abs(lo - round(lo)) > 1e-9 or abs(hi - round(hi)) > 1e-9:
        raise ValueError("Math ERROR: prod bounds must be integers")

    ilo, ihi = int(round(lo)), int(round(hi))
    if ilo > ihi:
        raise ValueError("Math ERROR: prod lower bound > upper bound")
    if ihi - ilo > 10_000:
        raise ValueError("Math ERROR: prod range too large (max 10000)")

    result = 1.0
    for k in range(ilo, ihi + 1):
        result *= _eval_with_var(node.func_ast, node.var, float(k), state)
    return result


def _eval_with_var(
    func_ast: object, var_name: str, value: float, state: CalcState
) -> float:
    """
    Evaluate func_ast with variable var_name substituted by value.
    Uses a lightweight AST substitution visitor.
    """
    substituted = _substitute(func_ast, var_name, value)
    return _eval(substituted, state)


def _substitute(node: object, var_name: str, value: float) -> object:
    """
    Recursively substitute Var(var_name) with Num(value) in the AST.
    Returns a new AST with all occurrences replaced.
    """
    if isinstance(node, Var):
        if node.name == var_name:
            return Num(value)
        return node

    if isinstance(node, Num) or isinstance(node, Const):
        return node

    if isinstance(node, BinOp):
        return BinOp(
            op    = node.op,
            left  = _substitute(node.left,  var_name, value),
            right = _substitute(node.right, var_name, value),
        )
    if isinstance(node, UnaryOp):
        return UnaryOp(
            op      = node.op,
            operand = _substitute(node.operand, var_name, value),
        )
    if isinstance(node, FuncCall):
        return FuncCall(
            func = node.func,
            args = [_substitute(a, var_name, value) for a in node.args],
        )
    if isinstance(node, Percent):
        return Percent(
            operand = _substitute(node.operand, var_name, value),
            context = _substitute(node.context, var_name, value)
                      if node.context is not None else None,
        )
    if isinstance(node, EngPrefix):
        return EngPrefix(
            value  = _substitute(node.value, var_name, value),
            prefix = node.prefix,
        )
    if isinstance(node, ConvOp):
        return ConvOp(
            operand   = _substitute(node.operand, var_name, value),
            func_name = node.func_name,
        )
    # Calculus nodes inside calculus nodes (rare but valid)
    if isinstance(node, Deriv):
        return Deriv(
            func_ast = _substitute(node.func_ast, var_name, value),
            point    = _substitute(node.point,    var_name, value),
        )
    if isinstance(node, Integ):
        return Integ(
            func_ast = _substitute(node.func_ast, var_name, value),
            lo       = _substitute(node.lo, var_name, value),
            hi       = _substitute(node.hi, var_name, value),
        )
    if isinstance(node, Sigma):
        return Sigma(
            func_ast = _substitute(node.func_ast, var_name, value),
            var      = node.var,
            lo       = _substitute(node.lo, var_name, value),
            hi       = _substitute(node.hi, var_name, value),
        )
    if isinstance(node, Prod):
        return Prod(
            func_ast = _substitute(node.func_ast, var_name, value),
            var      = node.var,
            lo       = _substitute(node.lo, var_name, value),
            hi       = _substitute(node.hi, var_name, value),
        )
    return node


# ================================================================
# PART 9 — POLAR / RECTANGULAR RESULT TYPES
# ================================================================

class _PolResult:
    """Result of Pol(x,y) — carries r and theta for display."""
    def __init__(self, r: float, theta: float):
        self.r     = r
        self.theta = theta


class _RecResult:
    """Result of Rec(r,θ) — carries x and y for display."""
    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y


# ================================================================
# PART 10 — HELPER
# ================================================================

_EPSILON = 1e-9

def _clean(x: float) -> float:
    """
    Remove floating-point noise near zero or near integers.
    Example: sin(180°) = 1.2246e-16 → 0
             cos(60°)  = 0.49999999 → 0.5
    """
    if abs(x) < _EPSILON:
        return 0.0
    rounded = round(x, 10)
    if abs(rounded - round(rounded)) < _EPSILON:
        return float(round(rounded))
    return rounded


# ================================================================
# PART 11 — PUBLIC API
# ================================================================

def evaluate(expr: str, state: CalcState = None) -> object:
    """
    Parse and evaluate an expression string.

    Args:
        expr:  Expression string (Ans/PreAns already substituted
               by ui_menu.py before calling here).
               Examples: "2+3", "sin(30)", "sigma(x^2,x,1,5)"
        state: CalcState instance. Uses default_state if None.

    Returns:
        float        — standard numeric result
        DivRResult   — from ÷R operation
        _PolResult   — from Pol(x,y)
        _RecResult   — from Rec(r,θ)

    Raises:
        SyntaxError: Expression has invalid syntax.
        ValueError:  Math error (division by zero, domain, etc.).
    """
    if state is None:
        state = default_state

    ast    = parse(expr)
    result = _eval(ast, state)

    # Update Ans / PreAns for standard float results
    if isinstance(result, float):
        state.update_ans(result)

    return result
