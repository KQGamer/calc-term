# matrix_engine.py
# -----------------
# Mode 18 — Matrix Parser & Evaluator (Casio fx-580VN X simulator)
#
# Architecture:
#   Manual Tokenizer  → char-by-char, no regex
#   Recursive Descent Parser → builds AST (class-based nodes)
#   MatrixParser.evaluate() → float | Matrix
#
# Public API:
#   parser = MatrixParser(state_path, matrix_path)
#   result = parser.evaluate(expression)
#   # result is float or Matrix (list[list[float]])
#   # raises SyntaxERROR, DimensionERROR, MathERROR, UndefinedERROR
#
# Supported:
#   Named matrices : MatA, MatB, MatC, MatD  (up to 4×4)
#   MatAns         : persisted to matrix_value.json (like VctAns)
#   Scalar Ans     : shared with state.json
#   Operators      : +, -, *, scalar*matrix, matrix*scalar, matrix*matrix
#                    ^ (integer power), unary -
#   Functions      : Det(M), Inv(M), Trn(M), Abs(M|s)
#   Identity       : Identity(n)   — n×n identity matrix (n = 1..4)
#   Scalar funcs   : sqrt, abs, sin, cos, tan, asin, acos, atan,
#                    ln, log10, log, exp, nCr, nPr, gcd, lcm,
#                    factorial, Rnd, Ran#, RanInt

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Union

# ================================================================
# RESULT TYPES
# ================================================================

Scalar = float
Matrix = list[list[float]]   # row-major: Matrix[row][col]
Result = Union[Scalar, Matrix]


def _is_mat(v) -> bool:
    return isinstance(v, list) and len(v) > 0 and isinstance(v[0], list)


# ================================================================
# CUSTOM EXCEPTIONS
# ================================================================

class SyntaxERROR(Exception):
    pass

class DimensionERROR(Exception):
    pass

class MathERROR(Exception):
    pass

class UndefinedERROR(Exception):
    pass


# ================================================================
# TOKENS
# ================================================================

# fmt: off
TK_NUM     = "NUM"
TK_PLUS    = "PLUS"
TK_MINUS   = "MINUS"
TK_MUL     = "MUL"
TK_DIV     = "DIV"
TK_POW     = "POW"
TK_LPAREN  = "LPAREN"
TK_RPAREN  = "RPAREN"
TK_COMMA   = "COMMA"
TK_PERCENT = "PERCENT"
TK_BANG    = "BANG"
TK_IDENT   = "IDENT"
TK_EOF     = "EOF"
# fmt: on


class Token:
    __slots__ = ("type", "value")

    def __init__(self, type_: str, value):
        self.type  = type_
        self.value = value

    def __repr__(self):
        return f"Token({self.type}, {self.value!r})"


# ================================================================
# TOKENIZER  (manual, char-by-char, no regex)
# ================================================================

_KNOWN_IDENTS = sorted([
    # matrix names
    "MatAns", "MatA", "MatB", "MatC", "MatD",
    # scalar state
    "Ans",
    # constants
    "pi", "e",
    # matrix functions
    "Identity", "Det", "Inv", "Trn", "Abs",
    # scalar functions (1-arg)
    "sqrt", "abs", "sin", "cos", "tan",
    "asin", "acos", "atan",
    "ln", "log10", "exp",
    "factorial", "Rnd",
    # scalar functions (2-arg)
    "log", "nCr", "nPr", "gcd", "lcm", "RanInt",
    # 0-arg
    "Ran",   # "Ran#" — '#' consumed separately
], key=lambda s: -len(s))   # longest first → greedy match


def tokenize(src: str) -> list[Token]:
    """Convert source string to Token list. Raises SyntaxERROR on bad input."""
    tokens: list[Token] = []
    i = 0
    n = len(src)

    while i < n:
        c = src[i]

        # ── Whitespace ───────────────────────────────────────────
        if c in " \t\r\n":
            i += 1
            continue

        # ── Numeric literal ──────────────────────────────────────
        if c.isdigit() or (c == '.' and i + 1 < n and src[i+1].isdigit()):
            j = i
            while j < n and src[j].isdigit():
                j += 1
            if j < n and src[j] == '.':
                j += 1
                while j < n and src[j].isdigit():
                    j += 1
            if j < n and src[j] == 'E' and j + 1 < n and (
                    src[j+1].isdigit() or src[j+1] in ('+', '-')):
                j += 1
                if src[j] in ('+', '-'):
                    j += 1
                while j < n and src[j].isdigit():
                    j += 1
            num = float(src[i:j])
            if math.isinf(num):
                raise MathERROR("Math ERROR: Result Overflow")
            tokens.append(Token(TK_NUM, num))
            i = j
            continue

        # ── Two-char ** ──────────────────────────────────────────
        if c == '*' and i + 1 < n and src[i+1] == '*':
            tokens.append(Token(TK_POW, '**'))
            i += 2
            continue

        # ── Single-char operators ────────────────────────────────
        _SINGLE = {
            '+': TK_PLUS,   '-': TK_MINUS,  '*': TK_MUL,   '/': TK_DIV,
            '^': TK_POW,    '(': TK_LPAREN, ')': TK_RPAREN, ',': TK_COMMA,
            '%': TK_PERCENT, '!': TK_BANG,
        }
        if c in _SINGLE:
            tokens.append(Token(_SINGLE[c], c))
            i += 1
            continue

        # ── Identifiers (greedy longest match) ───────────────────
        if c.isalpha() or c == '_':
            matched = None
            for kw in _KNOWN_IDENTS:
                end = i + len(kw)
                if src[i:end] == kw:
                    next_ch = src[end] if end < n else ""
                    would_extend = next_ch.isalnum() or next_ch == '_'
                    if would_extend:
                        starts_known = any(
                            src[end:end+len(k)] == k for k in _KNOWN_IDENTS
                        )
                        if not starts_known:
                            continue
                    matched = kw
                    break
            if matched:
                end = i + len(matched)
                if matched == "Ran" and end < n and src[end] == '#':
                    tokens.append(Token(TK_IDENT, "Ran#"))
                    i = end + 1
                else:
                    tokens.append(Token(TK_IDENT, matched))
                    i = end
                continue

            j = i
            while j < n and (src[j].isalnum() or src[j] == '_'):
                j += 1
            raise SyntaxERROR(f"Syntax ERROR: Unknown identifier '{src[i:j]}'")

        raise SyntaxERROR(f"Syntax ERROR: Unexpected character '{c}'")

    tokens.append(Token(TK_EOF, None))
    return tokens


# ================================================================
# AST NODES
# ================================================================

class Node:
    pass

class NumberNode(Node):
    def __init__(self, value: float):
        self.value = value

class IdentNode(Node):
    def __init__(self, name: str):
        self.name = name

class UnaryNode(Node):
    def __init__(self, op: str, operand: Node):
        self.op      = op
        self.operand = operand

class BinOpNode(Node):
    def __init__(self, op: str, left: Node, right: Node):
        self.op    = op
        self.left  = left
        self.right = right

class FuncNode(Node):
    def __init__(self, name: str, args: list[Node]):
        self.name = name
        self.args = args

class FactorialNode(Node):
    def __init__(self, operand: Node):
        self.operand = operand

class PercentNode(Node):
    def __init__(self, operand: Node):
        self.operand = operand


# ================================================================
# RECURSIVE DESCENT PARSER
# ================================================================
#
# Grammar (precedence low → high):
#   expr         ::= additive
#   additive     ::= multiplicative ( ('+' | '-') multiplicative )*
#   multiplicative ::= unary ( ('*' | '/' | implicit) unary )*
#   unary        ::= '-' unary | postfix
#   postfix      ::= power ( '!' | '%' )*
#   power        ::= primary ( '^' unary )?        right-assoc
#   primary      ::= NUMBER | IDENT | func_call | '(' expr ')'

_MAX_DEPTH = 20


class Parser:
    def __init__(self, tokens: list[Token]):
        self._tokens = tokens
        self._pos    = 0
        self._depth  = 0

    def _peek(self) -> Token:
        return self._tokens[self._pos]

    def _consume(self) -> Token:
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def _expect(self, type_: str) -> Token:
        tok = self._consume()
        if tok.type != type_:
            raise SyntaxERROR(
                f"Syntax ERROR: Expected '{type_}', got '{tok.type}' ({tok.value!r})"
            )
        return tok

    def _match(self, *types: str) -> bool:
        return self._peek().type in types

    # ── Entry ────────────────────────────────────────────────────

    def parse(self) -> Node:
        node = self._expr()
        if self._peek().type != TK_EOF:
            raise SyntaxERROR(
                f"Syntax ERROR: Unexpected token '{self._peek().value}'"
            )
        return node

    # ── Grammar rules ────────────────────────────────────────────

    def _expr(self) -> Node:
        return self._additive()

    def _additive(self) -> Node:
        left = self._multiplicative()
        while self._match(TK_PLUS, TK_MINUS):
            op    = self._consume().value
            right = self._multiplicative()
            left  = BinOpNode(op, left, right)
        return left

    def _multiplicative(self) -> Node:
        left = self._unary()
        while True:
            tok = self._peek()
            if tok.type in (TK_MUL, TK_DIV):
                op    = self._consume().value
                right = self._unary()
                left  = BinOpNode(op, left, right)
            elif self._implicit_mul_follows():
                right = self._unary()
                left  = BinOpNode('*', left, right)
            else:
                break
        return left

    def _implicit_mul_follows(self) -> bool:
        tok = self._peek()
        return tok.type in (TK_NUM, TK_IDENT, TK_LPAREN)

    def _unary(self) -> Node:
        if self._match(TK_MINUS):
            self._consume()
            return UnaryNode('-', self._unary())
        if self._match(TK_PLUS):
            self._consume()
            return self._unary()
        return self._postfix()

    def _postfix(self) -> Node:
        node = self._power()
        while self._match(TK_BANG, TK_PERCENT):
            op = self._consume().type
            if op == TK_BANG:
                node = FactorialNode(node)
            else:
                node = PercentNode(node)
        return node

    def _power(self) -> Node:
        base = self._primary()
        if self._match(TK_POW):
            self._consume()
            exp = self._unary()   # right-associative
            return BinOpNode('^', base, exp)
        return base

    def _primary(self) -> Node:
        self._depth += 1
        if self._depth > _MAX_DEPTH:
            raise SyntaxERROR(
                f"Syntax ERROR: Exceeded maximum nesting depth ({_MAX_DEPTH})"
            )
        node = self._primary_inner()
        self._depth -= 1
        return node

    def _primary_inner(self) -> Node:
        tok = self._peek()

        if tok.type == TK_NUM:
            self._consume()
            return NumberNode(tok.value)

        if tok.type == TK_LPAREN:
            self._consume()
            node = self._expr()
            self._expect(TK_RPAREN)
            return node

        if tok.type == TK_IDENT:
            self._consume()
            name = tok.value
            if self._match(TK_LPAREN):
                self._consume()
                args = []
                if not self._match(TK_RPAREN):
                    args.append(self._expr())
                    while self._match(TK_COMMA):
                        self._consume()
                        args.append(self._expr())
                self._expect(TK_RPAREN)
                return FuncNode(name, args)
            if name == "Ran#":
                return FuncNode("Ran#", [])
            return IdentNode(name)

        raise SyntaxERROR(
            f"Syntax ERROR: Unexpected token '{tok.value}' ({tok.type})"
        )


# ================================================================
# MATRIX MATH HELPERS  (pure functions, no class state)
# ================================================================

def _rows(m: Matrix) -> int:
    return len(m)

def _cols(m: Matrix) -> int:
    return len(m[0]) if m else 0

def _clean(v: float) -> float:
    if math.isinf(v) or math.isnan(v):
        raise MathERROR("Math ERROR: Result Overflow")
    return round(v, 10)

def _clean_mat(m: Matrix) -> Matrix:
    return [[_clean(v) for v in row] for row in m]

def _check_same_dim(a: Matrix, b: Matrix, op: str) -> None:
    if _rows(a) != _rows(b) or _cols(a) != _cols(b):
        raise DimensionERROR(
            f"Dimension ERROR: '{op}' requires matrices of the same size "
            f"({_rows(a)}×{_cols(a)} vs {_rows(b)}×{_cols(b)})"
        )

def _mat_add(a: Matrix, b: Matrix) -> Matrix:
    _check_same_dim(a, b, '+')
    return _clean_mat([
        [a[r][c] + b[r][c] for c in range(_cols(a))]
        for r in range(_rows(a))
    ])

def _mat_sub(a: Matrix, b: Matrix) -> Matrix:
    _check_same_dim(a, b, '-')
    return _clean_mat([
        [a[r][c] - b[r][c] for c in range(_cols(a))]
        for r in range(_rows(a))
    ])

def _mat_mul(a: Matrix, b: Matrix) -> Matrix:
    if _cols(a) != _rows(b):
        raise DimensionERROR(
            f"Dimension ERROR: '*' — inner dimensions mismatch "
            f"({_rows(a)}×{_cols(a)} × {_rows(b)}×{_cols(b)})"
        )
    R, K, C = _rows(a), _cols(a), _cols(b)
    result = [[0.0]*C for _ in range(R)]
    for r in range(R):
        for c in range(C):
            s = sum(a[r][k] * b[k][c] for k in range(K))
            result[r][c] = s
    return _clean_mat(result)

def _scalar_mul_mat(s: float, m: Matrix) -> Matrix:
    return _clean_mat([[s * v for v in row] for row in m])

def _mat_neg(m: Matrix) -> Matrix:
    return [[-v for v in row] for row in m]

def _mat_pow(m: Matrix, n: int) -> Matrix:
    if _rows(m) != _cols(m):
        raise DimensionERROR(
            "Dimension ERROR: '^' requires a square matrix"
        )
    if n == 0:
        size = _rows(m)
        return [[1.0 if r == c else 0.0 for c in range(size)] for r in range(size)]
    if n < 0:
        m = _mat_inv(m)
        n = -n
    result = None
    base   = [row[:] for row in m]
    while n > 0:
        if n % 2 == 1:
            result = base if result is None else _mat_mul(result, base)
        base = _mat_mul(base, base)
        n //= 2
    return result   # type: ignore[return-value]

def _mat_trn(m: Matrix) -> Matrix:
    """Transpose."""
    R, C = _rows(m), _cols(m)
    return [[m[r][c] for r in range(R)] for c in range(C)]

def _mat_det(m: Matrix) -> float:
    """Determinant via LU decomposition (in-place on copy)."""
    n = _rows(m)
    if n != _cols(m):
        raise DimensionERROR(
            "Dimension ERROR: Det() requires a square matrix"
        )
    # Copy to avoid mutating original
    a = [row[:] for row in m]
    sign = 1
    for col in range(n):
        # Partial pivot
        pivot_row = max(range(col, n), key=lambda r: abs(a[r][col]))
        if col != pivot_row:
            a[col], a[pivot_row] = a[pivot_row], a[col]
            sign *= -1
        if a[col][col] == 0:
            return 0.0
        for row in range(col + 1, n):
            factor = a[row][col] / a[col][col]
            for k in range(col, n):
                a[row][k] -= factor * a[col][k]
    det = sign * 1.0
    for i in range(n):
        det *= a[i][i]
    return _clean(det)

def _mat_inv(m: Matrix) -> Matrix:
    """Inverse via Gauss-Jordan elimination."""
    n = _rows(m)
    if n != _cols(m):
        raise DimensionERROR(
            "Dimension ERROR: Inv() requires a square matrix"
        )
    # Augment [m | I]
    a = [row[:] + [1.0 if r == c else 0.0 for c in range(n)]
         for r, row in enumerate(m)]
    for col in range(n):
        # Partial pivot
        pivot_row = max(range(col, n), key=lambda r: abs(a[r][col]))
        if col != pivot_row:
            a[col], a[pivot_row] = a[pivot_row], a[col]
        pivot = a[col][col]
        if abs(pivot) < 1e-12:
            raise MathERROR("Math ERROR: Matrix is singular (no inverse)")
        # Scale pivot row
        a[col] = [v / pivot for v in a[col]]
        # Eliminate column
        for row in range(n):
            if row == col:
                continue
            factor = a[row][col]
            a[row] = [a[row][k] - factor * a[col][k] for k in range(2*n)]
    inv = [row[n:] for row in a]
    return _clean_mat(inv)

def _identity(n: int) -> Matrix:
    if not (1 <= n <= 4):
        raise MathERROR("Math ERROR: Identity(n) — n must be 1 to 4")
    return [[1.0 if r == c else 0.0 for c in range(n)] for r in range(n)]

def _mat_abs(m: Matrix) -> float:
    """Frobenius norm (||M||_F)."""
    return _clean(math.sqrt(sum(v*v for row in m for v in row)))


# ================================================================
# EVALUATOR
# ================================================================

class Evaluator:
    """
    Walks the AST and computes the result.
    Returns Scalar (float) or Matrix (list[list[float]]).
    """

    def __init__(
        self,
        angle_mode: str,
        scalar_ans: float,
        mat_ans:    Matrix | None,
        matrices:   dict,         # {"MatA": Matrix | None, ...}
    ):
        self._mode       = angle_mode.upper()
        self._scalar_ans = float(scalar_ans)
        self._mat_ans    = mat_ans
        self._matrices   = matrices

    # ── Angle helpers ────────────────────────────────────────────

    def _to_rad(self, val: float) -> float:
        if self._mode == "DEG":
            return math.radians(val)
        if self._mode == "GRA":
            return val * math.pi / 200
        return val

    def _from_rad(self, val: float) -> float:
        if self._mode == "DEG":
            return math.degrees(val)
        if self._mode == "GRA":
            return val * 200 / math.pi
        return val

    # ── Node dispatch ────────────────────────────────────────────

    def eval(self, node: Node) -> Result:
        method = getattr(self, f"_eval_{type(node).__name__}", None)
        if method is None:
            raise SyntaxERROR(f"Syntax ERROR: Unknown node type {type(node).__name__}")
        return method(node)

    # ── Leaf nodes ───────────────────────────────────────────────

    def _eval_NumberNode(self, node: NumberNode) -> float:
        return node.value

    def _eval_IdentNode(self, node: IdentNode) -> Result:
        name = node.name
        if name == "pi":
            return math.pi
        if name == "e":
            return math.e
        if name == "Ans":
            return self._scalar_ans
        if name == "MatAns":
            if self._mat_ans is None:
                raise UndefinedERROR(
                    "Undefined ERROR: MatAns is undefined (no previous matrix result)"
                )
            return [row[:] for row in self._mat_ans]
        if name in ("MatA", "MatB", "MatC", "MatD"):
            mat = self._matrices.get(name)
            if mat is None:
                raise UndefinedERROR(
                    f"Undefined ERROR: {name} has not been defined"
                )
            return [[float(v) for v in row] for row in mat]
        raise SyntaxERROR(f"Syntax ERROR: Unknown identifier '{name}'")

    # ── Unary ────────────────────────────────────────────────────

    def _eval_UnaryNode(self, node: UnaryNode) -> Result:
        val = self.eval(node.operand)
        if node.op == '-':
            if _is_mat(val):
                return _mat_neg(val)   # type: ignore[arg-type]
            return -val   # type: ignore[operator]
        return val

    # ── Postfix ──────────────────────────────────────────────────

    def _eval_FactorialNode(self, node: FactorialNode) -> float:
        val = self.eval(node.operand)
        if _is_mat(val):
            raise MathERROR("Math ERROR: Factorial of a matrix is undefined")
        n = int(round(val))   # type: ignore[arg-type]
        if n < 0 or abs(val - n) > 1e-9:   # type: ignore[operator]
            raise MathERROR("Math ERROR: Factorial requires a non-negative integer")
        if n > 170:
            raise MathERROR("Math ERROR: Factorial overflow (n > 170)")
        return float(math.factorial(n))

    def _eval_PercentNode(self, node: PercentNode) -> float:
        val = self.eval(node.operand)
        if _is_mat(val):
            raise MathERROR("Math ERROR: Percent of a matrix is undefined")
        return val / 100.0   # type: ignore[operator]

    # ── Binary ops ───────────────────────────────────────────────

    def _eval_BinOpNode(self, node: BinOpNode) -> Result:
        left  = self.eval(node.left)
        right = self.eval(node.right)
        op    = node.op
        lm, rm = _is_mat(left), _is_mat(right)

        # ── Matrix + Matrix  /  Matrix - Matrix ──────────────────
        if op == '+':
            if lm and rm:
                return _mat_add(left, right)   # type: ignore[arg-type]
            if not lm and not rm:
                return self._arith_scalar(op, left, right)   # type: ignore[arg-type]
            raise DimensionERROR(
                "Dimension ERROR: Cannot add scalar and matrix"
            )

        if op == '-':
            if lm and rm:
                return _mat_sub(left, right)   # type: ignore[arg-type]
            if not lm and not rm:
                return self._arith_scalar(op, left, right)   # type: ignore[arg-type]
            raise DimensionERROR(
                "Dimension ERROR: Cannot subtract scalar and matrix"
            )

        # ── Multiplication ───────────────────────────────────────
        if op == '*':
            if lm and rm:
                return _mat_mul(left, right)       # type: ignore[arg-type]
            if lm and not rm:
                return _scalar_mul_mat(right, left)   # type: ignore[arg-type]
            if rm and not lm:
                return _scalar_mul_mat(left, right)   # type: ignore[arg-type]
            return self._arith_scalar(op, left, right)   # type: ignore[arg-type]

        # ── Division: scalar only ─────────────────────────────────
        if op == '/':
            if lm or rm:
                raise DimensionERROR(
                    "Dimension ERROR: '/' not supported for matrices — use inv()"
                )
            return self._arith_scalar(op, left, right)   # type: ignore[arg-type]

        # ── Power ────────────────────────────────────────────────
        if op in ('^', '**'):
            if lm:
                if rm:
                    raise DimensionERROR(
                        "Dimension ERROR: Matrix exponent must be a scalar integer"
                    )
                exp = right   # type: ignore[assignment]
                if abs(exp - round(exp)) > 1e-9:   # type: ignore[operator]
                    raise MathERROR(
                        "Math ERROR: Matrix power requires an integer exponent"
                    )
                return _mat_pow(left, int(round(exp)))   # type: ignore[arg-type]
            if not rm:
                return self._arith_scalar(op, left, right)   # type: ignore[arg-type]
            raise DimensionERROR(
                "Dimension ERROR: Scalar cannot be raised to a matrix power"
            )

        raise SyntaxERROR(f"Syntax ERROR: Unknown operator '{op}'")

    # ── Scalar arithmetic (with overflow protection) ─────────────

    def _arith_scalar(self, op: str, a: float, b: float) -> float:
        try:
            if op == '+':
                result = _clean(a + b)
            elif op == '-':
                result = _clean(a - b)
            elif op == '*':
                result = _clean(a * b)
            elif op == '/':
                if _clean(b) == 0:
                    raise MathERROR("Math ERROR: Division by zero")
                result = _clean(a / b)
            elif op in ('^', '**'):
                try:
                    raw = a ** b
                except ZeroDivisionError:
                    raise MathERROR("Math ERROR: 0 raised to negative power")
                if isinstance(raw, complex):
                    raise MathERROR("Math ERROR: Complex result from power")
                result = _clean(float(raw))
            else:
                raise SyntaxERROR(f"Syntax ERROR: Unknown operator '{op}'")
        except (OverflowError, MemoryError):
            raise MathERROR("Math ERROR: Result Overflow")
        return result

    # ── Function calls ───────────────────────────────────────────

    _ARGC: dict[str, int | None] = {
        # 0-arg
        "Ran#":      0,
        # 1-arg
        "sqrt":      1, "abs":       1, "sin":    1, "cos":  1,
        "tan":       1, "asin":      1, "acos":   1, "atan": 1,
        "ln":        1, "log10":     1, "exp":    1,
        "factorial": 1, "Rnd":       1,
        "Det":       1, "Inv":       1, "Trn":    1,
        "Abs":    1,
        # 1-or-2-arg
        "log":       None,
        # 2-arg
        "nCr":       2, "nPr":       2, "gcd":    2, "lcm":    2,
        "RanInt":    2,
        # 1-arg (n = 1..4)
        "Identity":  1,
    }

    def _eval_FuncNode(self, node: FuncNode) -> Result:
        name   = node.name
        argc   = self._ARGC.get(name)
        n_args = len(node.args)

        if argc is not None and argc != n_args:
            raise SyntaxERROR(
                f"Syntax ERROR: '{name}' expects {argc} argument(s), got {n_args}"
            )
        if name == "log" and n_args not in (1, 2):
            raise SyntaxERROR(
                f"Syntax ERROR: 'log' expects 1 or 2 arguments, got {n_args}"
            )

        def arg(i: int) -> Result:
            return self.eval(node.args[i])

        def scalar(i: int, label: str = "") -> float:
            v = arg(i)
            if _is_mat(v):
                raise MathERROR(
                    f"Math ERROR: '{name}' argument {label or i+1} must be scalar"
                )
            return v   # type: ignore[return-value]

        def mat(i: int) -> Matrix:
            v = arg(i)
            if not _is_mat(v):
                raise DimensionERROR(
                    f"Dimension ERROR: '{name}' argument {i+1} must be a matrix"
                )
            return v   # type: ignore[return-value]

        # ── 0-arg ─────────────────────────────────────────────────
        if name == "Ran#":
            return random.random()

        # ── Matrix functions ──────────────────────────────────────
        if name == "Det":
            return _mat_det(mat(0))

        if name == "Inv":
            return _mat_inv(mat(0))

        if name == "Trn":
            return _mat_trn(mat(0))

        if name == "Identity":
            n = int(round(scalar(0)))
            return _identity(n)

        if name == "Abs":
            v = arg(0)
            if _is_mat(v):
                return _mat_abs(v)   # type: ignore[arg-type]
            return _clean(abs(v))   # type: ignore[arg-type]

        # ── Scalar functions ──────────────────────────────────────
        if name == "sqrt":
            x = scalar(0)
            if x < 0:
                raise MathERROR("Math ERROR: sqrt of negative number")
            return _clean(math.sqrt(x))

        if name == "abs":
            return _clean(abs(scalar(0)))

        if name == "sin":
            return _clean(math.sin(self._to_rad(scalar(0))))

        if name == "cos":
            return _clean(math.cos(self._to_rad(scalar(0))))

        if name == "tan":
            x = self._to_rad(scalar(0))
            if abs(math.cos(x)) < 1e-12:
                raise MathERROR("Math ERROR: tan undefined at this angle")
            return _clean(math.tan(x))

        if name == "asin":
            x = scalar(0)
            if not (-1 <= x <= 1):
                raise MathERROR("Math ERROR: asin domain error (|x| > 1)")
            return _clean(self._from_rad(math.asin(x)))

        if name == "acos":
            x = scalar(0)
            if not (-1 <= x <= 1):
                raise MathERROR("Math ERROR: acos domain error (|x| > 1)")
            return _clean(self._from_rad(math.acos(x)))

        if name == "atan":
            return _clean(self._from_rad(math.atan(scalar(0))))

        if name == "ln":
            x = scalar(0)
            if x <= 0:
                raise MathERROR("Math ERROR: ln domain error (x ≤ 0)")
            return _clean(math.log(x))

        if name == "log10":
            x = scalar(0)
            if x <= 0:
                raise MathERROR("Math ERROR: log10 domain error (x ≤ 0)")
            return _clean(math.log10(x))

        if name == "log":
            if n_args == 1:
                x = scalar(0)
                if x <= 0:
                    raise MathERROR("Math ERROR: log domain error (x ≤ 0)")
                return _clean(math.log10(x))
            base_ = scalar(0)
            x     = scalar(1)
            if base_ <= 0 or base_ == 1:
                raise MathERROR("Math ERROR: log base must be > 0 and ≠ 1")
            if x <= 0:
                raise MathERROR("Math ERROR: log domain error (x ≤ 0)")
            return _clean(math.log(x, base_))

        if name == "exp":
            try:
                return _clean(math.exp(scalar(0)))
            except OverflowError:
                raise MathERROR("Math ERROR: Result Overflow")

        if name == "factorial":
            x = scalar(0)
            n_ = int(round(x))
            if n_ < 0 or abs(x - n_) > 1e-9:
                raise MathERROR("Math ERROR: Factorial requires a non-negative integer")
            if n_ > 170:
                raise MathERROR("Math ERROR: Factorial overflow (n > 170)")
            return float(math.factorial(n_))

        if name == "Rnd":
            x = scalar(0)
            return _clean(round(x, 10))

        if name == "nCr":
            n_, r_ = int(round(scalar(0))), int(round(scalar(1)))
            if n_ < 0 or r_ < 0 or r_ > n_:
                raise MathERROR("Math ERROR: nCr domain error")
            return float(math.comb(n_, r_))

        if name == "nPr":
            n_, r_ = int(round(scalar(0))), int(round(scalar(1)))
            if n_ < 0 or r_ < 0 or r_ > n_:
                raise MathERROR("Math ERROR: nPr domain error")
            return float(math.perm(n_, r_))

        if name == "gcd":
            a_, b_ = int(round(scalar(0))), int(round(scalar(1)))
            return float(math.gcd(abs(a_), abs(b_)))

        if name == "lcm":
            a_, b_ = int(round(scalar(0))), int(round(scalar(1)))
            if a_ == 0 or b_ == 0:
                return 0.0
            return float(abs(a_ * b_) // math.gcd(abs(a_), abs(b_)))

        if name == "RanInt":
            a_, b_ = int(round(scalar(0))), int(round(scalar(1)))
            if a_ > b_:
                raise MathERROR("Math ERROR: RanInt(a, b) requires a ≤ b")
            return float(random.randint(a_, b_))

        raise SyntaxERROR(f"Syntax ERROR: Unknown function '{name}'")


# ================================================================
# STATE MANAGER
# ================================================================

class StateManager:
    """Handles reading/writing state.json and matrix_value.json."""

    _MATRIX_NAMES = ("MatA", "MatB", "MatC", "MatD")

    def __init__(self, state_path: Path, matrix_path: Path):
        self._sp = Path(state_path)
        self._mp = Path(matrix_path)

    # ── Readers ──────────────────────────────────────────────────

    def load_scalar_ans(self) -> float:
        try:
            data = json.loads(self._sp.read_text(encoding="utf-8"))
            return float(data.get("ans", 0.0))
        except Exception:
            return 0.0

    def load_angle_mode(self) -> str:
        try:
            data = json.loads(self._sp.read_text(encoding="utf-8"))
            m = data.get("angle_mode", "DEG").upper()
            return m if m in ("DEG", "RAD", "GRA") else "DEG"
        except Exception:
            return "DEG"

    def load_matrices(self) -> dict:
        try:
            data = json.loads(self._mp.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        return {name: data.get(name) for name in self._MATRIX_NAMES}

    def load_mat_ans(self) -> Matrix | None:
        """Load MatAns from matrix_value.json."""
        try:
            data = json.loads(self._mp.read_text(encoding="utf-8"))
            val = data.get("MatAns")
            if (isinstance(val, list) and len(val) > 0
                    and isinstance(val[0], list)):
                return [[float(v) for v in row] for row in val]
            return None
        except Exception:
            return None

    # ── Writers ──────────────────────────────────────────────────

    def save_scalar_ans(self, value: float) -> None:
        try:
            data = {}
            if self._sp.exists():
                data = json.loads(self._sp.read_text(encoding="utf-8"))
            data["ans"] = value
            self._sp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def save_matrix(self, name: str, mat: Matrix) -> None:
        """Save a named matrix (MatA/B/C/D) to matrix_value.json."""
        try:
            data = {}
            if self._mp.exists():
                data = json.loads(self._mp.read_text(encoding="utf-8"))
            data[name] = mat
            self._mp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def save_mat_ans(self, mat: Matrix) -> None:
        """Save MatAns into matrix_value.json alongside MatA/B/C/D."""
        try:
            data = {}
            if self._mp.exists():
                data = json.loads(self._mp.read_text(encoding="utf-8"))
            data["MatAns"] = mat
            self._mp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass


# ================================================================
# PUBLIC API — MatrixParser
# ================================================================

class MatrixParser:
    """
    Public façade for Mode 18 matrix expression evaluation.

    Usage:
        parser = MatrixParser()                          # default paths
        parser = MatrixParser(state_path, matrix_path)  # custom paths

        result = parser.evaluate("MatA * MatB")
        # → Matrix (list[list[float]])  or  float

    Supported expressions:
        MatA + MatB          matrix addition
        MatA - MatB          matrix subtraction
        MatA * MatB          matrix multiplication
        3 * MatA             scalar × matrix
        MatA ^ 2             matrix integer power (^ -1 = inverse)
        Det(MatA)            determinant  → float
        Inv(MatA)            inverse      → Matrix
        Trn(MatA)            transpose    → Matrix
        Abs(MatA)            Frobenius norm → float
        Identity(3)          3×3 identity matrix
        MatAns               last matrix result (persisted)
        Ans                  last scalar result

    After evaluation:
        parser.last_scalar_ans  → float
        parser.last_mat_ans     → Matrix | None
        # Scalar Ans  → persisted to state.json
        # MatAns      → persisted to matrix_value.json (survives restarts)
    """

    def __init__(
        self,
        state_path:  str | Path | None = None,
        matrix_path: str | Path | None = None,
    ):
        _base = Path(__file__).parent
        self._state = StateManager(
            state_path  or _base / "state.json",
            matrix_path or _base / "matrix_value.json",
        )
        self.last_scalar_ans: float        = self._state.load_scalar_ans()
        self.last_mat_ans:    Matrix | None = self._state.load_mat_ans()

    def evaluate(
        self,
        expression: str,
        angle_mode: str | None = None,
    ) -> Result:
        """
        Tokenize, parse, and evaluate *expression*.
        angle_mode defaults to the value stored in state.json.

        Returns float or Matrix (list[list[float]]).
        Raises SyntaxERROR | DimensionERROR | MathERROR | UndefinedERROR.

        Side-effects:
          - Updates self.last_scalar_ans and self.last_mat_ans.
          - Persists scalar Ans to state.json when result is scalar.
          - Persists MatAns to matrix_value.json when result is matrix.
        """
        if angle_mode is None:
            angle_mode = self._state.load_angle_mode()

        matrices   = self._state.load_matrices()
        scalar_ans = self._state.load_scalar_ans()
        mat_ans_in = self.last_mat_ans

        tokens = tokenize(expression)
        ast    = Parser(tokens).parse()

        ev = Evaluator(
            angle_mode = angle_mode,
            scalar_ans = scalar_ans,
            mat_ans    = mat_ans_in,
            matrices   = matrices,
        )
        result = ev.eval(ast)

        # ── Update state ──────────────────────────────────────────
        if _is_mat(result):
            self.last_mat_ans = result   # type: ignore[assignment]
            self._state.save_mat_ans(result)   # type: ignore[arg-type]
            # MatAns does NOT update scalar Ans
        else:
            self.last_scalar_ans = float(result)   # type: ignore[arg-type]
            self._state.save_scalar_ans(float(result))   # type: ignore[arg-type]

        return result

    # ── Formatting ───────────────────────────────────────────────

    @staticmethod
    def _fmt_scalar(v: float) -> str:
        if math.isinf(v):
            return "-∞" if v < 0 else "∞"
        if math.isnan(v):
            return "NaN"
        c = round(v, 10)
        i = int(c)
        return str(i) if c == i else str(c)

    def fmt(self, result: Result) -> str:
        """Format a result for terminal display."""
        s = self._fmt_scalar
        if _is_mat(result):
            rows = result   # type: ignore[assignment]
            R, C = len(rows), len(rows[0])
            lines = []
            for r in range(R):
                row_str = "[ " + "  ".join(s(rows[r][c]) for c in range(C)) + " ]"
                lines.append(row_str)
            header = f"MatAns ({R}×{C}):"
            return header +"\n"+"\n".join(lines)
        return "Result: "+ s(result)   # type: ignore[arg-type]
