# complex_parser.py
# ------------------
# Tokenizer and Parser for Complex mode of the Casio fx-580 VN X calculator.
#
# Responsibilities:
#   1. Tokenizer: Read input string → list of Tokens
#   2. Parser:    List of Tokens → expression tree (AST)
#
# This file does NOT perform calculations — it only understands expression structure.
# Actual computation is handled in complex_calc.py.

import re
from enum import Enum, auto
from dataclasses import dataclass
from typing import Optional


# ==============================================================
# PART 1 — TOKEN
# Each Token is the smallest unit in an expression.
# Example: "3+4i" → [NUM(3), PLUS, NUM(4), MUL, I]
# ==============================================================

class TT(Enum):
    """Token Type — enumerates all possible token types."""
    # Numbers and constants
    NUMBER  = auto()   # 3, 1.5, 1.5E-2
    PI      = auto()   # pi
    E_CONST = auto()   # e (Euler's number)
    I       = auto()   # i (imaginary unit)

    # Binary operators
    PLUS    = auto()   # +
    MINUS   = auto()   # -
    MUL     = auto()   # *
    DIV     = auto()   # /
    POW     = auto()   # ^

    # Punctuation
    LPAREN  = auto()   # (
    RPAREN  = auto()   # )
    COMMA   = auto()   # , (used in nCr, gcd, etc.)
    ANGLE   = auto()   # ∠ (used in polar form r∠θ)

    # Conversion operators (postfix — placed after expression)
    TO_POLAR = auto()  # ▶ r∠θ
    TO_RECT  = auto()  # ▶ a+bi

    # Factorial (postfix operator)
    FACT    = auto()   # !

    # Single-argument functions
    SIN     = auto()
    COS     = auto()
    TAN     = auto()
    ASIN    = auto()
    ACOS    = auto()
    ATAN    = auto()
    LN      = auto()
    LOG     = auto()   # log(x, base) — two arguments
    LOG10   = auto()   # log10(x)
    EXP     = auto()   # exp(x)
    SQRT    = auto()   # sqrt(x) — accepts negative input → returns complex
    ABS     = auto()   # abs(z)
    ARG     = auto()   # Arg(z) — argument angle
    CONJG   = auto()   # Conjg(z) — complex conjugate
    REP     = auto()   # ReP(z) — real part
    IMP     = auto()   # ImP(z) — imaginary part

    # Two-argument functions
    NCR     = auto()   # nCr(n, r)
    NPR     = auto()   # nPr(n, r)
    GCD     = auto()   # gcd(a, b)
    LCM     = auto()   # lcm(a, b)

    EOF     = auto()   # End of input


@dataclass
class Token:
    """A token consisting of a type and an optional value."""
    type: TT
    value: Optional[float] = None   # Only used for NUMBER tokens

    def __repr__(self):
        if self.value is not None:
            return f"Token({self.type.name}, {self.value})"
        return f"Token({self.type.name})"


# ==============================================================
# PART 2 — AST NODES
# Abstract Syntax Tree — represents expression structure hierarchically.

#
# Example: "2 + 3*i" is represented as:
#          BinOp(PLUS,
#            Num(2),
#            BinOp(MUL, Num(3), ImagUnit()))
# ==============================================================

@dataclass
class Num:
    """A real number (e.g. 3, -1.5, 1.5E2)"""
    value: float

@dataclass
class ImagUnit:
    """The imaginary unit i (= sqrt(-1))"""
    pass

@dataclass
class Const:
    """A mathematical constant: pi or e"""
    name: str   # "pi" or "e"

@dataclass
class BinOp:
    """Binary operation: left OP right"""
    op: TT      # PLUS, MINUS, MUL, DIV, POW, ANGLE
    left: object
    right: object

@dataclass
class UnaryOp:
    """Unary operation: OP operand"""
    op: TT      # MINUS (negation), FACT (factorial)
    operand: object

@dataclass
class FuncCall:
    """Function call: func_name(arg1, arg2, ...)"""
    func: TT            # Function type (SIN, COS, ARG, CONJG...)
    args: list          # List of argument nodes

@dataclass
class ConvertOp:
    """Postfix conversion: expr ▶ r∠θ or expr ▶ a+bi"""
    op: TT              # TO_POLAR or TO_RECT
    operand: object


# ==============================================================
# PART 3 — TOKENIZER
# Reads a character string → list of Tokens.
# ==============================================================

# Mapping: function/constant name → corresponding token type
_KEYWORD_MAP = {
    "sin"  : TT.SIN,
    "cos"  : TT.COS,
    "tan"  : TT.TAN,
    "asin" : TT.ASIN,
    "acos" : TT.ACOS,
    "atan" : TT.ATAN,
    "ln"   : TT.LN,
    "log10": TT.LOG10,
    "log"  : TT.LOG,
    "exp"  : TT.EXP,
    "sqrt" : TT.SQRT,
    "abs"  : TT.ABS,
    "Arg"  : TT.ARG,
    "Conjg": TT.CONJG,
    "ReP"  : TT.REP,
    "ImP"  : TT.IMP,
    "nCr"  : TT.NCR,
    "nPr"  : TT.NPR,
    "gcd"  : TT.GCD,
    "lcm"  : TT.LCM,
    "pi"   : TT.PI,
    "e"    : TT.E_CONST,
    "i"    : TT.I,
}

# Tokens that represent functions (must be followed by '(')
_FUNC_TOKENS = {
    TT.SIN, TT.COS, TT.TAN, TT.ASIN, TT.ACOS, TT.ATAN,
    TT.LN, TT.LOG10, TT.LOG, TT.EXP, TT.SQRT, TT.ABS,
    TT.ARG, TT.CONJG, TT.REP, TT.IMP, TT.NCR, TT.NPR,
    TT.GCD, TT.LCM,
}


class Tokenizer:
    """
    Converts input string → list of Tokens.

    Usage:
        tokens = Tokenizer("2+3i").tokenize()
    """

    def __init__(self, text: str):
        self.text = text.strip()
        self.pos  = 0
        self.tokens: list[Token] = []

    def tokenize(self) -> list[Token]:
        """Run the full tokenization process and return the token list."""
        while self.pos < len(self.text):
            self._skip_spaces()
            if self.pos >= len(self.text):
                break

            ch = self.text[self.pos]

            # --- Check for ▶ r∠θ and ▶ a+bi ---
            # Use regex to allow optional whitespace between characters.
            # Accepts: "▶r∠θ", "▶ r∠θ", "▶ r ∠ θ", etc.
            if ch == "▶":
                import re
                rest = self.text[self.pos:]
                m_polar = re.match(r"▶\s*r\s*∠\s*θ", rest)
                m_rect  = re.match(r"▶\s*a\s*\+\s*bi", rest)
                if m_polar:
                    self.tokens.append(Token(TT.TO_POLAR))
                    self.pos += len(m_polar.group())
                    continue
                if m_rect:
                    self.tokens.append(Token(TT.TO_RECT))
                    self.pos += len(m_rect.group())
                    continue
                raise SyntaxError("invalid character '▶'")

            # --- Angle symbol ∠ (used in polar form r∠θ) ---
            if ch == "∠":
                self.tokens.append(Token(TT.ANGLE))
                self.pos += 1
                continue

            # --- Number: starts with a digit or decimal point ---
            if ch.isdigit() or ch == ".":
                self._read_number()
                continue

            # --- Keyword / function / constant ---
            if ch.isalpha() or ch == "_":
                self._read_keyword()
                continue

            # --- Single-character operators and punctuation ---
            simple = {
                "+": TT.PLUS,
                "-": TT.MINUS,
                "*": TT.MUL,
                "/": TT.DIV,
                "^": TT.POW,
                "(": TT.LPAREN,
                ")": TT.RPAREN,
                ",": TT.COMMA,
                "!": TT.FACT,
            }
            if ch in simple:
                self.tokens.append(Token(simple[ch]))
                self.pos += 1
                continue

            # --- Invalid character ---
            raise SyntaxError(f"invalid character '{ch}'")

        self.tokens.append(Token(TT.EOF))
        return self.tokens

    # ----------------------------------------------------------
    # Tokenizer helper methods
    # ----------------------------------------------------------

    def _skip_spaces(self):
        """Skip whitespace characters."""
        while self.pos < len(self.text) and self.text[self.pos] == " ":
            self.pos += 1

    def _read_number(self):
        """
        Read a real number, including scientific notation (1.5E-3, 2E10).
        Regex: optional decimal part followed by optional exponent part.
        """
        pattern = re.compile(r"\d+\.?\d*([Ee][+\-]?\d+)?")
        m = pattern.match(self.text, self.pos)
        if not m:
            raise SyntaxError("invalid number")
        self.tokens.append(Token(TT.NUMBER, float(m.group())))
        self.pos = m.end()

    def _read_keyword(self):
        """
        Read a keyword (function name, constant, or 'i').
        Order matters: "log10" must be checked before "log".
        """
        # Keywords are sorted by length descending to prioritize longer matches.
        for keyword in sorted(_KEYWORD_MAP.keys(), key=len, reverse=True):
            if self.text[self.pos:].startswith(keyword):
                # Make sure this is not a prefix of a longer identifier
                end = self.pos + len(keyword)
                next_ch = self.text[end] if end < len(self.text) else ""
                if next_ch.isalnum() or next_ch == "_":
                    continue  # More characters follow — not this keyword
                self.tokens.append(Token(_KEYWORD_MAP[keyword]))
                self.pos = end
                return

        # No keyword matched — invalid identifier
        m = re.match(r"[A-Za-z_]\w*", self.text[self.pos:])
        bad = m.group() if m else self.text[self.pos]
        raise SyntaxError(f"'{bad}' is not allowed")


# ==============================================================
# PART 4 — PARSER
# Converts a list of Tokens → AST (expression tree).
#
# Uses Recursive Descent Parsing with operator precedence levels:
#   Lowest → Highest:
#   ConvertOp (▶) > Add/Sub > Mul/Div > Unary (-) > Pow > Fact > Primary
# ==============================================================

class Parser:
    """
    Accepts a list of Tokens → returns the root AST node.

    Usage:
        ast = Parser(tokens).parse()
    """

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos    = 0

    def parse(self) -> object:
        """Entry point — parse the full expression."""
        node = self._parse_convert()          # Lowest precedence level
        if self.tokens[self.pos].type != TT.EOF:
            raise SyntaxError("invalid expression")
        return node

    # ----------------------------------------------------------
    # Parse levels ordered by precedence (lowest → highest)
    # ----------------------------------------------------------

    def _parse_convert(self) -> object:
        """
        Lowest level: handles ▶ r∠θ and ▶ a+bi (postfix operators).
        Example: (3+4i) ▶ r∠θ
        """
        node = self._parse_additive()
        while self.tokens[self.pos].type in (TT.TO_POLAR, TT.TO_RECT):
            op = self.tokens[self.pos].type
            self.pos += 1
            node = ConvertOp(op=op, operand=node)
        return node

    def _parse_additive(self) -> object:
        """
        Addition, subtraction, and polar form r∠θ.
        ANGLE has the same precedence as +/- to handle: 3∠45, r∠(θ+10), etc.
        """
        node = self._parse_multiplicative()
        while self.tokens[self.pos].type in (TT.PLUS, TT.MINUS, TT.ANGLE):
            op = self.tokens[self.pos].type
            self.pos += 1
            right = self._parse_multiplicative()
            node = BinOp(op=op, left=node, right=right)
        return node

    def _parse_multiplicative(self) -> object:
        """
        Multiplication, division, and implicit multiplication.
        Implicit multiplication: 2i, 3(1+i), (2+i)(1-i) → inserts MUL automatically.
        """
        node = self._parse_unary()

        while True:
            tt = self.tokens[self.pos].type

            # Explicit multiplication or division
            if tt in (TT.MUL, TT.DIV):
                op = tt
                self.pos += 1
                right = self._parse_unary()
                node = BinOp(op=op, left=node, right=right)

            # Implicit multiplication: NUMBER/PI/E/I/LPAREN following a node
            # Example: 2i → 2*i, 3pi → 3*pi, (1+i)(2-i) → (1+i)*(2-i)
            elif tt in (TT.NUMBER, TT.PI, TT.E_CONST, TT.I, TT.LPAREN):
                right = self._parse_unary()
                node = BinOp(op=TT.MUL, left=node, right=right)

            # Implicit multiplication before a function: 2sin(x) → 2*sin(x)
            elif tt in _FUNC_TOKENS:
                right = self._parse_unary()
                node = BinOp(op=TT.MUL, left=node, right=right)

            else:
                break

        return node

    def _parse_unary(self) -> object:
        """Unary negation: -3, -(1+2i)"""
        if self.tokens[self.pos].type == TT.MINUS:
            self.pos += 1
            operand = self._parse_unary()   # Recursive to handle --x
            return UnaryOp(op=TT.MINUS, operand=operand)
        return self._parse_power()

    def _parse_power(self) -> object:
        """
        Exponentiation: a^b.
        Right-associative: 2^3^2 = 2^(3^2).
        """
        base = self._parse_factorial()
        if self.tokens[self.pos].type == TT.POW:
            self.pos += 1
            exp = self._parse_unary()       # Right-associative → calls _parse_unary
            return BinOp(op=TT.POW, left=base, right=exp)
        return base

    def _parse_factorial(self) -> object:
        """Postfix factorial: 5! → UnaryOp(FACT, Num(5))"""
        node = self._parse_primary()
        while self.tokens[self.pos].type == TT.FACT:
            self.pos += 1
            node = UnaryOp(op=TT.FACT, operand=node)
        return node

    def _parse_primary(self) -> object:
        """
        Highest level: numbers, constants, i, functions, parenthesized expressions.
        """
        tok = self.tokens[self.pos]

        # --- Real number ---
        if tok.type == TT.NUMBER:
            self.pos += 1
            return Num(tok.value)

        # --- Constant pi ---
        if tok.type == TT.PI:
            self.pos += 1
            return Const("pi")

        # --- Constant e ---
        if tok.type == TT.E_CONST:
            self.pos += 1
            return Const("e")

        # --- Imaginary unit i ---
        if tok.type == TT.I:
            self.pos += 1
            return ImagUnit()

        # --- Parenthesized expression: (expr) ---
        if tok.type == TT.LPAREN:
            self.pos += 1                       # Skip '('
            node = self._parse_additive()
            self._expect(TT.RPAREN)             # Closing ')' required
            return node

        # --- Polar form r∠θ: parsed as BinOp with op=ANGLE ---
        # If ANGLE appears here, it means r is missing
        if tok.type == TT.ANGLE:
            raise SyntaxError("missing r before ∠")

        # --- Function call: sin(x), Arg(z), nCr(n,r), etc. ---
        if tok.type in _FUNC_TOKENS:
            return self._parse_func_call(tok.type)

        raise SyntaxError(f"unexpected '{tok.type.name}'")

    def _parse_func_call(self, func_type: TT) -> FuncCall:
        """
        Parse a function call: funcName(arg1, arg2, ...).
        Argument count is validated here.
        """
        self.pos += 1                   # Skip function name

        

        self._expect(TT.LPAREN)         # Opening '(' required

        # Parse arguments separated by ','
        args = [self._parse_additive()]
        while self.tokens[self.pos].type == TT.COMMA:
            self.pos += 1               # Skip ','
            args.append(self._parse_additive())

        self._expect(TT.RPAREN)         # Closing ')' required

        # Validate argument count
        expected_args = {
            TT.SIN: 1, TT.COS: 1, TT.TAN: 1,
            TT.ASIN: 1, TT.ACOS: 1, TT.ATAN: 1,
            TT.LN: 1, TT.LOG10: 1, TT.EXP: 1,
            TT.SQRT: 1, TT.ABS: 1,
            TT.ARG: 1, TT.CONJG: 1, TT.REP: 1, TT.IMP: 1,
            TT.LOG: 2,      # log(x, base)
            TT.NCR: 2, TT.NPR: 2,
            TT.GCD: 2, TT.LCM: 2,
        }
        n_expected = expected_args.get(func_type, 1)
        if len(args) != n_expected:
            raise SyntaxError(
                f"{func_type.name} expects {n_expected} "
                f"argument(s), got {len(args)}"
            )

        return FuncCall(func=func_type, args=args)

    # ----------------------------------------------------------
    # Helper
    # ----------------------------------------------------------

    def _expect(self, expected_type: TT):
        """
        Consume the next token, raising an error if it doesn't match.
        """
        tok = self.tokens[self.pos]
        if tok.type != expected_type:
            raise SyntaxError(
                f"expected '{expected_type.name}', "
                f"got '{tok.type.name}'"
            )
        self.pos += 1


# ==============================================================
# PART 5 — PUBLIC API
# The only function that complex_calc.py needs to import.
# ==============================================================

def parse(expr: str) -> object:
    """
    Convert an expression string → AST.

    Args:
        expr: Expression string entered by the user.
              Examples: "2+3i", "(1+i)^2", "Arg(3+4i)"

    Returns:
        Root AST node — pass to complex_calc.evaluate() to compute.

    Raises:
        SyntaxError: Expression has invalid syntax.
    """
    tokens = Tokenizer(expr).tokenize()
    return Parser(tokens).parse()
