# vector_engine.py
# -----------------
# Mode 17 — Vector Parser & Evaluator (Casio fx-580VN X simulator)
#
# Architecture:
#   Manual Tokenizer  → char-by-char, no regex
#   Recursive Descent Parser → builds AST (class-based nodes)
#   VectorParser.evaluate() → float | list[float]
#
# Public API:
#   parser = VectorParser(state_path, vector_path)
#   result = parser.evaluate(expression, angle_mode)
#   # result is float or list[float]
#   # raises SyntaxError, DimensionError, MathError, UndefinedError

from __future__ import annotations

import json
import math
import os
import random
from pathlib import Path
from typing import Union

# ================================================================
# RESULT TYPE
# ================================================================

Scalar = float
Vector = list[float]
Result = Union[Scalar, Vector]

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
TK_NUM      = "NUM"       # numeric literal
TK_PLUS     = "PLUS"      # +
TK_MINUS    = "MINUS"     # -
TK_MUL      = "MUL"       # *
TK_DIV      = "DIV"       # /
TK_POW      = "POW"       # ^ or **
TK_LPAREN   = "LPAREN"    # (
TK_RPAREN   = "RPAREN"    # )
TK_COMMA    = "COMMA"     # ,
TK_DOT      = "DOT"       # • (dot product)
TK_CROSS    = "CROSS"     # × (cross product)
TK_PERCENT  = "PERCENT"   # %
TK_BANG     = "BANG"      # ! (factorial)
TK_IDENT    = "IDENT"     # any identifier: sin, VctA, Ans, pi, ...
TK_EOF      = "EOF"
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

# Identifiers that the tokenizer must recognise as single tokens
# (checked longest-match first via the sorted list built once at
#  module load time).
_KNOWN_IDENTS = sorted([
    # vector names
    "VctAns", "VctA", "VctB", "VctC", "VctD",
    # scalars / state
    "Ans",
    # constants
    "pi", "e",
    # 1-arg functions
    "sqrt", "abs", "sin", "cos", "tan",
    "asin", "acos", "atan",
    "ln", "log10", "exp",
    "factorial", "Rnd",
    # 2-arg functions
    "log", "nCr", "nPr", "gcd", "lcm", "RanInt",
    # 0-arg functions
    "Ran",          # "Ran#" — the '#' is consumed separately
    # vector ops (function form)
    "Dot", "Cross", "Angle", "UnitV", "Abs",
], key=lambda s: -len(s))   # longest first → greedy match


def tokenize(src: str) -> list[Token]:
    """
    Convert source string to a flat list of Tokens.
    Raises SyntaxERROR on unrecognised characters.
    """
    tokens: list[Token] = []
    i = 0
    n = len(src)

    while i < n:
        c = src[i]

        # ── Whitespace ───────────────────────────────────────────
        if c in " \t\r\n":
            i += 1
            continue

        # ── Numeric literal (integer / decimal / scientific) ─────
        # Pattern: [0-9]+(.[0-9]*)?(E[+-]?[0-9]+)?
        if c.isdigit() or (c == '.' and i + 1 < n and src[i+1].isdigit()):
            j = i
            while j < n and src[j].isdigit():
                j += 1
            if j < n and src[j] == '.':
                j += 1
                while j < n and src[j].isdigit():
                    j += 1
            # Scientific notation: e.g. 1.5E10, 2E-3
            # Use uppercase E only here to avoid ambiguity with Euler's e
            if j < n and src[j] in ('E',) and j + 1 < n and (
                    src[j+1].isdigit() or src[j+1] in ('+', '-')):
                j += 1  # skip 'E'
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

        # ── Two-char operator: ** ────────────────────────────────
        if c == '*' and i + 1 < n and src[i+1] == '*':
            tokens.append(Token(TK_POW, '**'))
            i += 2
            continue

        # ── Single-char operators ────────────────────────────────
        _SINGLE = {
            '+': TK_PLUS,  '-': TK_MINUS, '*': TK_MUL,  '/': TK_DIV,
            '^': TK_POW,   '(': TK_LPAREN, ')': TK_RPAREN, ',': TK_COMMA,
            '•': TK_DOT,   '×': TK_CROSS, '%': TK_PERCENT, '!': TK_BANG,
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
                    # Only reject if the NEXT char continues the SAME token
                    # (i.e. would extend this exact keyword into a longer unknown word).
                    # Two known keywords concatenated (AnsVctA) are fine — each
                    # is a separate token, implicit mul is handled by the parser.
                    next_ch = src[end] if end < n else ""
                    # Check: is the remainder another known keyword prefix or alpha?
                    # Simple rule: reject only if next char makes it a longer unknown ident
                    # that is NOT itself a known keyword starting at `end`.
                    would_extend = next_ch.isalnum() or next_ch == '_'
                    if would_extend:
                        # Is there a known keyword starting at `end`?
                        starts_known = any(src[end:end+len(k)] == k for k in _KNOWN_IDENTS)
                        if not starts_known:
                            continue   # skip: would merge into unknown ident
                    matched = kw
                    break
            if matched:
                # Special case: "Ran#" — consume the '#'
                end = i + len(matched)
                if matched == "Ran" and end < n and src[end] == '#':
                    tokens.append(Token(TK_IDENT, "Ran#"))
                    i = end + 1
                else:
                    tokens.append(Token(TK_IDENT, matched))
                    i = end
                continue

            # Unknown identifier — collect and raise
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
    """Variable / constant reference: pi, e, Ans, VctA, VctAns …"""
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
    """x%  — meaning depends on context; here: x / 100"""
    def __init__(self, operand: Node):
        self.operand = operand


# ================================================================
# RECURSIVE DESCENT PARSER
# ================================================================
# Grammar (simplified, precedence low→high):
#
#   expr     ::= additive
#   additive ::= multiplicative ( ('+' | '-') multiplicative )*
#   multiplicative ::= dot_cross ( ('*' | '/' | implicit) dot_cross )*
#   dot_cross ::= unary ( ('•' | '×') unary )*
#   unary    ::= '-' unary | postfix
#   postfix  ::= primary ( '!' | '%' )*
#   primary  ::= NUMBER | IDENT | func_call | '(' expr ')'
#   func_call ::= IDENT '(' args ')'
#
# Implicit multiplication is inserted between two primaries when:
#   right token is LPAREN, or IDENT (function/variable/vector),
#   and left token is a completed primary (number, rparen, ident).

_MAX_DEPTH = 20   # max recursive nesting


class Parser:
    def __init__(self, tokens: list[Token]):
        self._tokens = tokens
        self._pos    = 0
        self._depth  = 0

    # ── Token helpers ────────────────────────────────────────────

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

    # ── Entry point ──────────────────────────────────────────────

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
            op   = self._consume().value
            right = self._multiplicative()
            left  = BinOpNode(op, left, right)
        return left

    def _multiplicative(self) -> Node:
        left = self._dot_cross()
        while True:
            tok = self._peek()
            # Explicit * /
            if tok.type in (TK_MUL, TK_DIV):
                op    = self._consume().value
                right = self._dot_cross()
                left  = BinOpNode(op, left, right)
            # Implicit multiplication: left is done, next can start a new primary
            elif self._implicit_mul_follows():
                right = self._dot_cross()
                left  = BinOpNode('*', left, right)
            else:
                break
        return left

    def _implicit_mul_follows(self) -> bool:
        """
        True when the next token can begin a new primary AND the
        previous token was a completed expression (number, rparen,
        ident — not an operator).
        """
        tok = self._peek()
        return tok.type in (TK_NUM, TK_IDENT, TK_LPAREN)

    def _dot_cross(self) -> Node:
        left = self._unary()
        while self._match(TK_DOT, TK_CROSS):
            op    = self._consume().type   # "DOT" or "CROSS"
            right = self._unary()
            left  = BinOpNode(op, left, right)
        return left

    def _unary(self) -> Node:
        if self._match(TK_MINUS):
            self._consume()
            operand = self._unary()
            return UnaryNode('-', operand)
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
        """Right-associative: 2^3^2 = 2^(3^2)"""
        base = self._primary()
        if self._match(TK_POW):
            self._consume()
            exp = self._unary()   # right-associative: recurse via unary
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

        # Number literal
        if tok.type == TK_NUM:
            self._consume()
            return NumberNode(tok.value)

        # Parenthesised expression
        if tok.type == TK_LPAREN:
            self._consume()
            node = self._expr()
            self._expect(TK_RPAREN)
            return node

        # Identifier: constant, variable, function call
        if tok.type == TK_IDENT:
            self._consume()
            name = tok.value

            # Function call: name followed by '('
            if self._match(TK_LPAREN):
                self._consume()   # consume '('
                args = []
                if not self._match(TK_RPAREN):
                    args.append(self._expr())
                    while self._match(TK_COMMA):
                        self._consume()
                        args.append(self._expr())
                self._expect(TK_RPAREN)
                return FuncNode(name, args)

            # 0-arg special: Ran#
            if name == "Ran#":
                return FuncNode("Ran#", [])

            # Plain identifier (constant or variable)
            return IdentNode(name)

        raise SyntaxERROR(
            f"Syntax ERROR: Unexpected token '{tok.value}' ({tok.type})"
        )


# ================================================================
# EVALUATOR
# ================================================================

class Evaluator:
    """
    Walks the AST produced by Parser and computes the result.
    Returns Scalar (float) or Vector (list[float]).
    """

    def __init__(
        self,
        angle_mode: str,
        scalar_ans: float,
        vct_ans: list | None,
        vectors: dict,          # {"VctA": [1,2,3] | None, ...}
    ):
        self._mode       = angle_mode.upper()
        self._scalar_ans = float(scalar_ans)
        self._vct_ans    = vct_ans
        self._vectors    = vectors

    # ── Angle helpers ────────────────────────────────────────────

    def _to_rad(self, val: float) -> float:
        if self._mode == "DEG":
            return math.radians(val)
        if self._mode == "GRA":
            return val * math.pi / 200
        return val   # RAD

    def _from_rad(self, val: float) -> float:
        if self._mode == "DEG":
            return math.degrees(val)
        if self._mode == "GRA":
            return val * 200 / math.pi
        return val

    # ── Vector math helpers ──────────────────────────────────────

    @staticmethod
    def _check_vec(a: Result, b: Result, op: str) -> None:
        if not (isinstance(a, list) and isinstance(b, list)):
            raise DimensionERROR(
                f"Dimension ERROR: '{op}' requires two vectors"
            )
        if len(a) != len(b):
            raise DimensionERROR(
                f"Dimension ERROR: '{op}' — vectors have different dimensions "
                f"({len(a)}D and {len(b)}D)"
            )

    @staticmethod
    def _clean(v: float) -> float:
        return round(v, 10)

    def _clean_vec(self, vec: list) -> list:
        return [self._clean(x) for x in vec]

    # ── Node dispatch ────────────────────────────────────────────

    def eval(self, node: Node) -> Result:
        name = type(node).__name__
        method = getattr(self, f"_eval_{name}", None)
        if method is None:
            raise SyntaxERROR(f"Syntax ERROR: Unknown node type {name}")
        return method(node)

    # ── Leaf nodes ───────────────────────────────────────────────

    def _eval_NumberNode(self, node: NumberNode) -> float:
        return node.value

    def _eval_IdentNode(self, node: IdentNode) -> Result:
        name = node.name

        # Constants
        if name == "pi":
            return math.pi
        if name == "e":
            return math.e

        # Scalar ans
        if name == "Ans":
            return self._scalar_ans

        # Vector ans (RAM-only)
        if name == "VctAns":
            if self._vct_ans is None:
                raise DimensionERROR(
                    "Dimension ERROR: VctAns is undefined (no previous vector result)"
                )
            return list(self._vct_ans)

        # Named vectors
        if name in ("VctA", "VctB", "VctC", "VctD"):
            vec = self._vectors.get(name)
            if vec is None:
                raise UndefinedERROR(
                    f"Undefined ERROR: {name} has not been defined"
                )
            return [float(x) for x in vec]

        raise SyntaxERROR(f"Syntax ERROR: Unknown identifier '{name}'")

    # ── Unary ─────────────────────────────────────────────────

    def _eval_UnaryNode(self, node: UnaryNode) -> Result:
        val = self.eval(node.operand)
        if node.op == '-':
            if isinstance(val, list):
                return [-x for x in val]
            return -val
        return val

    # ── Postfix ──────────────────────────────────────────────────

    def _eval_FactorialNode(self, node: FactorialNode) -> float:
        val = self.eval(node.operand)
        if isinstance(val, list):
            raise MathERROR("Math ERROR: Factorial of a vector is undefined")
        n = int(round(val))
        if n < 0 or abs(val - n) > 1e-9:
            raise MathERROR(
                "Math ERROR: Factorial requires a non-negative integer"
            )
        if n > 170:
            raise MathERROR("Math ERROR: Factorial overflow (n > 170)")
        return float(math.factorial(n))

    def _eval_PercentNode(self, node: PercentNode) -> float:
        val = self.eval(node.operand)
        if isinstance(val, list):
            raise MathERROR("Math ERROR: Percent of a vector is undefined")
        return val / 100.0

    # ── Binary ops ───────────────────────────────────────────────

    def _eval_BinOpNode(self, node: BinOpNode) -> Result:
        left  = self.eval(node.left)
        right = self.eval(node.right)
        op    = node.op

        # ── Vector dot product ────────────────────────────────────
        if op == "DOT":
            self._check_vec(left, right, "•")
            return self._clean(sum(a * b for a, b in zip(left, right)))

        # ── Vector cross product ──────────────────────────────────
        if op == "CROSS":
            self._check_vec(left, right, "×")
            if len(left) != 3:
                raise DimensionERROR(
                    f"Dimension ERROR: '×' requires 3D vectors (got {len(left)}D)"
                )
            a, b = left, right
            return self._clean_vec([
                a[1]*b[2] - a[2]*b[1],
                a[2]*b[0] - a[0]*b[2],
                a[0]*b[1] - a[1]*b[0],
            ])

        # ── Arithmetic: both scalars ──────────────────────────────
        ls, rs = isinstance(left, list), isinstance(right, list)

        if not ls and not rs:
            return self._arith_scalar(op, left, right)

        # ── Scalar * vector  or  vector * scalar ─────────────────
        if op == '*':
            if ls and not rs:
                return self._clean_vec([x * right for x in left])
            if rs and not ls:
                return self._clean_vec([left * x for x in right])

        # ── Vector + vector  /  vector - vector ──────────────────
        if op in ('+', '-'):
            if ls and rs:
                self._check_vec(left, right, op)
                if op == '+':
                    return self._clean_vec([a+b for a, b in zip(left, right)])
                return self._clean_vec([a-b for a, b in zip(left, right)])
            raise DimensionERROR(
                f"Dimension ERROR: Cannot {op!r} scalar and vector"
            )

        raise DimensionERROR(
            f"Dimension ERROR: Operator '{op}' not supported between scalar and vector"
        )

    def _arith_scalar(self, op: str, a: float, b: float) -> float:
        if op == '+':
            try:
                result = self._clean(a + b)
            except (OverflowError, MemoryError):
                raise MathERROR("Math ERROR: Result Overflow")
            if math.isinf(result):
                raise MathERROR("Math ERROR: Result Overflow")
            return result
        if op == '-':
            try:
                result = self._clean(a - b)
            except (OverflowError, MemoryError):
                raise MathERROR("Math ERROR: Result Overflow")
            if math.isinf(result):
                raise MathERROR("Math ERROR: Result Overflow")
            return result
        if op == '*':
            try:
                result = self._clean(a * b)
            except (OverflowError, MemoryError):
                raise MathERROR("Math ERROR: Result Overflow")
            if math.isinf(result):
                raise MathERROR("Math ERROR: Result Overflow")
            return result
        if op == '/':
            if self._clean(b) == 0:
                raise MathERROR("Math ERROR: Division by zero")
            try:
                result = self._clean(a / b)
            except (OverflowError, MemoryError):
                raise MathERROR("Math ERROR: Result Overflow")
            if math.isinf(result):
                raise MathERROR("Math ERROR: Result Overflow")
            return result
        if op == '^' or op == '**':
            try:
                result = a ** b
            except ZeroDivisionError:
                raise MathERROR("Math ERROR: 0 raised to negative power")
            except (OverflowError, MemoryError):
                raise MathERROR("Math ERROR: Result Overflow")
            if isinstance(result, complex):
                raise MathERROR("Math ERROR: Complex result from power")
            cleaned = self._clean(float(result))
            if math.isinf(cleaned):
                raise MathERROR("Math ERROR: Result Overflow")
            return cleaned
        raise SyntaxERROR(f"Syntax ERROR: Unknown operator '{op}'")

    # ── Function calls ───────────────────────────────────────────

    # Argument count table
    _ARGC = {
        # 0-arg
        "Ran#":       0,
        # 1-arg
        "sqrt":       1, "abs":      1, "sin":  1, "cos":    1,
        "tan":        1, "asin":     1, "acos": 1, "atan":   1,
        "ln":         1, "log10":    1, "exp":  1, "factorial": 1,
        "Rnd":        1,
        # 1-or-2-arg
        "log":     None,   # 1 or 2
        # 2-arg
        "nCr":        2, "nPr":    2, "gcd":    2, "lcm":  2,
        "RanInt":     2,
        # vector functions
        "Dot":        2, "Cross":  2,
        "Angle":      2, "UnitV":  1, "Abs":    1,
    }

    def _eval_FuncNode(self, node: FuncNode) -> Result:
        name = node.name
        argc = self._ARGC.get(name)

        # Validate arg count
        n_args = len(node.args)
        if argc is not None and argc != n_args:
            raise SyntaxERROR(
                f"Syntax ERROR: '{name}' expects {argc} argument(s), got {n_args}"
            )
        if name == "log" and n_args not in (1, 2):
            raise SyntaxERROR(
                f"Syntax ERROR: 'log' expects 1 or 2 arguments, got {n_args}"
            )

        # Evaluate args lazily when needed
        def arg(i: int) -> Result:
            return self.eval(node.args[i])

        def scalar(i: int, label: str = "") -> float:
            v = arg(i)
            if isinstance(v, list):
                raise MathERROR(
                    f"Math ERROR: '{name}' argument {label or i+1} must be scalar"
                )
            return v

        def vec(i: int) -> list:
            v = arg(i)
            if not isinstance(v, list):
                raise DimensionERROR(
                    f"Dimension ERROR: '{name}' argument {i+1} must be a vector"
                )
            return v

        # ── 0-arg ─────────────────────────────────────────────────
        if name == "Ran#":
            return self._clean(random.random())

        # ── 1-arg scalar ──────────────────────────────────────────
        if name == "sqrt":
            x = scalar(0)
            if x < 0:
                raise MathERROR("Math ERROR: sqrt of negative number")
            return self._clean(math.sqrt(x))

        if name == "abs":
            x = arg(0)
            if isinstance(x, list):
                return self._clean(math.sqrt(sum(v*v for v in x)))
            return self._clean(abs(x))

        if name == "exp":
            return self._clean(math.exp(scalar(0)))

        if name == "ln":
            x = scalar(0)
            if x <= 0:
                raise MathERROR("Math ERROR: ln of non-positive number")
            return self._clean(math.log(x))

        if name == "log10":
            x = scalar(0)
            if x <= 0:
                raise MathERROR("Math ERROR: log10 of non-positive number")
            return self._clean(math.log10(x))

        if name == "Rnd":
            return self._clean(round(scalar(0), 10))

        if name == "factorial":
            return self._eval_FactorialNode(FactorialNode(node.args[0]))

        # ── Trig (angle-mode aware) ──────────────────────────────
        if name == "sin":
            return self._clean(math.sin(self._to_rad(scalar(0))))
        if name == "cos":
            return self._clean(math.cos(self._to_rad(scalar(0))))
        if name == "tan":
            x = self._to_rad(scalar(0))
            c = math.cos(x)
            if abs(c) < 1e-15:
                raise MathERROR("Math ERROR: tan undefined at this angle")
            return self._clean(math.sin(x) / c)
        if name == "asin":
            x = scalar(0)
            if not (-1 <= x <= 1):
                raise MathERROR("Math ERROR: asin domain error (|x| > 1)")
            return self._clean(self._from_rad(math.asin(x)))
        if name == "acos":
            x = scalar(0)
            if not (-1 <= x <= 1):
                raise MathERROR("Math ERROR: acos domain error (|x| > 1)")
            return self._clean(self._from_rad(math.acos(x)))
        if name == "atan":
            return self._clean(self._from_rad(math.atan(scalar(0))))

        # ── 2-arg scalar ─────────────────────────────────────────
        if name == "log":
            x = scalar(0, "x")
            if x <= 0:
                raise MathERROR("Math ERROR: log of non-positive number")
            if n_args == 1:
                return self._clean(math.log10(x))
            base = scalar(1, "base")
            if base <= 0 or abs(base - 1) < 1e-15:
                raise MathERROR("Math ERROR: log base must be positive and ≠ 1")
            return self._clean(math.log(x, base))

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
                raise MathERROR(
                    "Math ERROR: RanInt(a, b) requires a ≤ b"
                )
            return float(random.randint(a_, b_))

        # ── Vector functions ──────────────────────────────────────
        if name == "Abs":
            v = arg(0)
            if isinstance(v, list):
                return self._clean(math.sqrt(sum(x*x for x in v)))
            return self._clean(abs(v))

        if name == "UnitV":
            v = vec(0)
            norm = math.sqrt(sum(x*x for x in v))
            if self._clean(norm) == 0:
                raise MathERROR(
                    "Math ERROR: UnitV of zero vector (division by zero)"
                )
            return self._clean_vec([x / norm for x in v])

        if name == "Dot":
            a_, b_ = vec(0), vec(1)
            self._check_vec(a_, b_, "Dot")
            return self._clean(sum(x*y for x, y in zip(a_, b_)))

        if name == "Cross":
            a_, b_ = vec(0), vec(1)
            self._check_vec(a_, b_, "Cross")
            if len(a_) != 3:
                raise DimensionERROR(
                    f"Dimension ERROR: 'Cross' requires 3D vectors (got {len(a_)}D)"
                )
            return self._clean_vec([
                a_[1]*b_[2] - a_[2]*b_[1],
                a_[2]*b_[0] - a_[0]*b_[2],
                a_[0]*b_[1] - a_[1]*b_[0],
            ])

        if name == "Angle":
            a_, b_ = vec(0), vec(1)
            self._check_vec(a_, b_, "Angle")
            na_ = math.sqrt(sum(x*x for x in a_))
            nb_ = math.sqrt(sum(x*x for x in b_))
            if self._clean(na_) == 0 or self._clean(nb_) == 0:
                raise MathERROR("Math ERROR: Angle with zero vector")
            dot = sum(x*y for x, y in zip(a_, b_))
            cos_theta = max(-1.0, min(1.0, dot / (na_ * nb_)))
            return self._clean(self._from_rad(math.acos(cos_theta)))

        raise SyntaxERROR(f"Syntax ERROR: Unknown function '{name}'")


# ================================================================
# STATE MANAGER
# ================================================================

class StateManager:
    """Handles reading/writing state.json and vector_value.json."""

    _VECTOR_NAMES = ("VctA", "VctB", "VctC", "VctD")

    def __init__(self, state_path: Path, vector_path: Path):
        self._sp = Path(state_path)
        self._vp = Path(vector_path)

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

    def load_vectors(self) -> dict:
        try:
            data = json.loads(self._vp.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        return {name: data.get(name) for name in self._VECTOR_NAMES}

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

    def save_vector(self, name: str, vec: list) -> None:
        try:
            data = {}
            if self._vp.exists():
                data = json.loads(self._vp.read_text(encoding="utf-8"))
            data[name] = vec
            self._vp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def load_vct_ans(self) -> list | None:
        """Load VctAns from vector_value.json. Returns list[float] or None."""
        try:
            data = json.loads(self._vp.read_text(encoding="utf-8"))
            val = data.get("VctAns")
            if isinstance(val, list) and len(val) > 0:
                return [float(x) for x in val]
            return None
        except Exception:
            return None

    def save_vct_ans(self, vec: list) -> None:
        """Save VctAns into vector_value.json alongside VctA/B/C/D."""
        try:
            data = {}
            if self._vp.exists():
                data = json.loads(self._vp.read_text(encoding="utf-8"))
            data["VctAns"] = vec
            self._vp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass


# ================================================================
# PUBLIC API — VectorParser
# ================================================================

class VectorParser:
    """
    Public façade for Mode 17 expression evaluation.

    Usage:
        parser = VectorParser()                        # default paths
        parser = VectorParser(state_path, vector_path) # custom paths

        result = parser.evaluate("2VctA + VctB", "DEG")
        # → list[float]  or  float

        # VctAns is persisted to vector_value.json automatically:
        result = parser.evaluate("VctAns • VctA", "DEG")

    After evaluation:
        parser.last_scalar_ans  → float (Ans)
        parser.last_vct_ans     → list[float] | None (VctAns)
        # scalar Ans is persisted to state.json automatically.
        # VctAns is persisted to vector_value.json automatically.
        # VctAns is loaded from disk on __init__ (survives restarts).
    """

    def __init__(
        self,
        state_path:  str | Path | None = None,
        vector_path: str | Path | None = None,
    ):
        _base = Path(__file__).parent
        self._state = StateManager(
            state_path  or _base / "state.json",
            vector_path or _base / "vector_value.json",
        )
        self.last_scalar_ans: float       = self._state.load_scalar_ans()
        self.last_vct_ans:    list | None = self._state.load_vct_ans()  # persisted

    def evaluate(
        self,
        expression: str,
        angle_mode: str | None = None,
        *,
        vct_ans: list | None = None,   # caller passes RAM VctAns
    ) -> Result:
        """
        Tokenize, parse, and evaluate *expression*.
        angle_mode defaults to the value stored in state.json.
        vct_ans is the current RAM-only VctAns (not read from disk).

        Returns float or list[float].
        Raises SyntaxERROR | DimensionERROR | MathERROR | UndefinedERROR.

        Side-effects:
          - Updates self.last_scalar_ans and self.last_vct_ans.
          - Persists scalar Ans to state.json when result is scalar.
          - Does NOT persist VctAns to disk.
        """
        if angle_mode is None:
            angle_mode = self._state.load_angle_mode()

        vectors    = self._state.load_vectors()
        scalar_ans = self._state.load_scalar_ans()
        vct_ans_in = vct_ans if vct_ans is not None else self.last_vct_ans

        # ── Tokenize ─────────────────────────────────────────────
        tokens = tokenize(expression)

        # ── Parse ─────────────────────────────────────────────────
        ast = Parser(tokens).parse()

        # ── Evaluate ──────────────────────────────────────────────
        ev = Evaluator(
            angle_mode  = angle_mode,
            scalar_ans  = scalar_ans,
            vct_ans     = vct_ans_in,
            vectors     = vectors,
        )
        result = ev.eval(ast)

        # ── Update state ──────────────────────────────────────────
        if isinstance(result, list):
            self.last_vct_ans = result
            self._state.save_vct_ans(result)   # persist to vector_value.json
            # VctAns does NOT update scalar Ans
        else:
            self.last_scalar_ans = float(result)
            self.last_vct_ans    = self.last_vct_ans   # unchanged
            self._state.save_scalar_ans(float(result))

        return result

    def fmt(self, result: Result) -> str:
        """Format a result for terminal display."""
        def _s(v: float) -> str:
            if math.isinf(v):
                return "-∞" if v < 0 else "∞"
            if math.isnan(v):
                return "NaN"
            c = round(v, 10)
            i = int(c)
            return str(i) if c == i else str(c)
        if isinstance(result, list):
            return "VctAns = [" + ", ".join(_s(x) for x in result) + "]"
        return "Result: " + _s(result)
