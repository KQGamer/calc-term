# base_eval.py
# ------------
# Evaluator for Mode 16 — Base-N Calculator.
# Receives AST from base_parser.py → computes → returns int.
#
# Conventions:
#   - All results are Python int, masked to 32-bit signed range.
#   - Math errors  → raise ValueError("Math ERROR: <reason>")
#   - Syntax errors → already caught by parser.

from .base_parser import parse, TT, Num, BinOp, UnaryOp

# ================================================================
# PART 1 — 32-BIT HELPERS
# ================================================================

_MASK32  = 0xFFFFFFFF          # 32-bit unsigned mask
_MAX32   =  2_147_483_647      # 2^31 - 1
_MIN32   = -2_147_483_648      # -2^31


def _mask(value: int) -> int:
    """
    Mask result to 32-bit 2's complement signed integer.
    Example: 0x100000000 → 0, 0xFFFFFFFF → -1
    """
    value = value & _MASK32
    if value > _MAX32:
        value -= (_MASK32 + 1)
    return value


# ================================================================
# PART 2 — EVALUATOR
# ================================================================

def _eval(node: object) -> int:
    """Recursively evaluate an AST node → int."""

    # ── Number ────────────────────────────────────────────────────
    if isinstance(node, Num):
        return _mask(node.value)

    # ── Binary operations ──────────────────────────────────────────
    if isinstance(node, BinOp):
        return _eval_binop(node)

    # ── Unary operations ───────────────────────────────────────────
    if isinstance(node, UnaryOp):
        return _eval_unaryop(node)

    raise ValueError("Math ERROR: unknown AST node")


def _eval_binop(node: BinOp) -> int:
    left  = _eval(node.left)
    right = _eval(node.right)

    if node.op == TT.PLUS:
        return _mask(left + right)

    if node.op == TT.MINUS:
        return _mask(left - right)

    if node.op == TT.MUL:
        return _mask(left * right)

    if node.op == TT.DIV:
        if right == 0:
            raise ValueError("Math ERROR: division by zero")
        # Integer division — truncate toward zero
        result = int(left / right)
        return _mask(result)

    if node.op == TT.AND:
        return _mask(left & right)

    if node.op == TT.OR:
        return _mask(left | right)

    if node.op == TT.XOR:
        return _mask(left ^ right)

    if node.op == TT.XNOR:
        return _mask(~(left ^ right))

    raise ValueError(f"Math ERROR: unknown operator {node.op}")


def _eval_unaryop(node: UnaryOp) -> int:
    val = _eval(node.operand)

    # Unary minus
    if node.op == TT.MINUS:
        return _mask(-val)

    # neg — 2's complement negation
    if node.op == TT.NEG:
        return _mask(-val)

    # not — bitwise NOT (32-bit)
    if node.op == TT.NOT:
        return _mask(~val)

    raise ValueError(f"Math ERROR: unknown unary operator {node.op}")


# ================================================================
# PART 3 — PUBLIC API
# ================================================================

def evaluate(expr: str, base: str) -> int:
    """
    Parse and evaluate a Base-N expression.

    Args:
        expr: Expression string (Ans already substituted).
              Examples: "FF + 1", "1010 and 1100", "neg 5"
        base: Current base — "DEC", "HEX", "BIN", "OCT".

    Returns:
        32-bit signed integer result.

    Raises:
        SyntaxError: Expression has invalid syntax.
        ValueError:  Math error (division by zero, overflow, etc.).
    """
    ast = parse(expr, base)
    return _eval(ast)
