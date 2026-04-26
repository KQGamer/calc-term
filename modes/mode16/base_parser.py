# base_parser.py
# --------------
# Tokenizer and Parser for Mode 16 — Base-N Calculator.
#
# Responsibilities:
#   1. Tokenizer: Read input string → list of Tokens
#   2. Parser:    List of Tokens → AST (expression tree)
#
# Rules:
#   - Integers only — decimal points are rejected
#   - A-F only valid in HEX base (or with h prefix)
#   - Base prefixes: d=decimal, h=hex, b=binary, o=octal
#   - 32-bit word size, 2's complement for negatives

import re
from enum import Enum, auto
from dataclasses import dataclass
from typing import Optional


# ================================================================
# PART 1 — TOKEN TYPES
# ================================================================

class TT(Enum):
    NUMBER   = auto()   # integer literal (already parsed to int)

    # Arithmetic
    PLUS     = auto()   # +
    MINUS    = auto()   # -
    MUL      = auto()   # *
    DIV      = auto()   # /

    # Bitwise / logical
    AND      = auto()   # and
    OR       = auto()   # or
    XOR      = auto()   # xor
    XNOR     = auto()   # xnor
    NOT      = auto()   # not  (unary prefix)
    NEG      = auto()   # neg  (unary prefix — 2's complement)

    # Punctuation
    LPAREN   = auto()   # (
    RPAREN   = auto()   # )

    EOF      = auto()


# ================================================================
# PART 2 — TOKEN DATACLASS
# ================================================================

@dataclass
class Token:
    type : TT
    value: Optional[int] = None   # Only for NUMBER
    raw  : str           = ""

    def __repr__(self):
        if self.value is not None:
            return f"Token({self.type.name}, {self.value})"
        return f"Token({self.type.name})"


# ================================================================
# PART 3 — AST NODES
# ================================================================

@dataclass
class Num:
    """Integer literal."""
    value: int

@dataclass
class BinOp:
    """Binary operation: left OP right."""
    op   : TT
    left : object
    right: object

@dataclass
class UnaryOp:
    """Unary operation: OP operand."""
    op     : TT     # NOT or NEG
    operand: object


# ================================================================
# PART 4 — TOKENIZER
# ================================================================

# Valid digits per base
_BASE_DIGITS = {
    "DEC": set("0123456789"),
    "HEX": set("0123456789ABCDEF"),
    "BIN": set("01"),
    "OCT": set("01234567"),
}

# Keyword → token type
_KEYWORDS = {
    "and" : TT.AND,
    "or"  : TT.OR,
    "xor" : TT.XOR,
    "xnor": TT.XNOR,
    "not" : TT.NOT,
    "neg" : TT.NEG,
}


class Tokenizer:
    """
    Converts input string → list of Tokens.
    Validates digits against the current base.
    """

    def __init__(self, text: str, base: str):
        self.text = text.strip()
        self.base = base
        self.pos  = 0
        self.tokens: list[Token] = []

    def tokenize(self) -> list[Token]:
        """Run full tokenization and return token list."""
        while self.pos < len(self.text):
            self._skip_spaces()
            if self.pos >= len(self.text):
                break

            ch   = self.text[self.pos]
            rest = self.text[self.pos:]

            # ── Base-prefixed numbers: hFF, d10, b1010, o17 ──
            if ch.lower() in "hdbo" and self.pos + 1 < len(self.text):
                next_ch = self.text[self.pos + 1]
                if next_ch in "0123456789ABCDEFabcdef":
                    self._read_prefixed_number()
                    continue

            # ── Keywords: and, or, xor, xnor, not, neg ──
            if ch.isalpha():
                self._read_keyword()
                continue

            # ── Numbers ──
            if ch.isdigit():
                self._read_number()
                continue

            # ── Single-character operators ──
            _SIMPLE = {
                "+": TT.PLUS,
                "-": TT.MINUS,
                "*": TT.MUL,
                "/": TT.DIV,
                "(": TT.LPAREN,
                ")": TT.RPAREN,
            }
            if ch in _SIMPLE:
                self.tokens.append(Token(_SIMPLE[ch], raw=ch))
                self.pos += 1
                continue

            # ── Decimal point — not allowed ──
            if ch == ".":
                raise SyntaxError(
                    "Syntax ERROR: decimal numbers not allowed in Base-N mode"
                )

            raise SyntaxError(f"Syntax ERROR: invalid character '{ch}'")

        self.tokens.append(Token(TT.EOF, raw=""))
        return self.tokens

    # ── Helpers ──────────────────────────────────────────────────

    def _skip_spaces(self):
        while self.pos < len(self.text) and self.text[self.pos] == " ":
            self.pos += 1

    def _read_number(self):
        """
        Read a plain integer in the current base.
        Validates each digit against the base.
        Rejects decimal points.
        """
        start = self.pos
        valid = _BASE_DIGITS[self.base]

        while self.pos < len(self.text):
            ch = self.text[self.pos]

            # Decimal point not allowed
            if ch == ".":
                raise SyntaxError(
                    "Syntax ERROR: decimal numbers not allowed in Base-N mode"
                )

            # Stop at non-digit
            if not ch.isalnum():
                break

            # Uppercase for comparison
            ch_up = ch.upper()

            # A-F only valid in HEX
            if ch_up in "ABCDEF" and self.base != "HEX":
                raise SyntaxError(
                    f"Syntax ERROR: '{ch_up}' is not valid in {self.base} mode"
                )

            # Check digit is valid for this base
            if ch_up not in valid:
                raise SyntaxError(
                    f"Syntax ERROR: '{ch}' is not a valid {self.base} digit"
                )

            self.pos += 1

        raw = self.text[start:self.pos]
        if not raw:
            raise SyntaxError("Syntax ERROR: expected number")

        value = int(raw.upper(), self._base_radix())
        self.tokens.append(Token(TT.NUMBER, value, raw=raw))

    def _read_prefixed_number(self):
        """
        Read a base-prefixed number: hFF, d10, b1010, o17.
        The prefix always overrides the current base.
        Lowercase a-f in hex prefix are accepted and uppercased.
        """
        prefix = self.text[self.pos].lower()
        self.pos += 1   # skip prefix

        prefix_base = {"h": 16, "d": 10, "b": 2, "o": 8}[prefix]
        prefix_name = {"h": "HEX", "d": "DEC", "b": "BIN", "o": "OCT"}[prefix]
        valid = _BASE_DIGITS[prefix_name]

        start = self.pos
        while self.pos < len(self.text):
            ch = self.text[self.pos]
            if ch == ".":
                raise SyntaxError(
                    "Syntax ERROR: decimal numbers not allowed in Base-N mode"
                )
            if not ch.isalnum():
                break
            if ch.upper() not in valid:
                raise SyntaxError(
                    f"Syntax ERROR: '{ch}' is not a valid {prefix_name} digit"
                )
            self.pos += 1

        raw = self.text[start:self.pos]
        if not raw:
            raise SyntaxError(
                f"Syntax ERROR: expected number after '{prefix}' prefix"
            )

        value = int(raw.upper(), prefix_base)
        self.tokens.append(Token(TT.NUMBER, value, raw=f"{prefix}{raw}"))

    def _read_keyword(self):
        """
        Read a keyword (and, or, xor, xnor, not, neg) or hex digit (A-F).
        Keywords are checked FIRST to avoid 'and' being read as 'A...' in HEX.
        A-F as standalone tokens are only valid in HEX mode.
        """
        # Try keywords first (longest first to avoid xor matching before xnor)
        for kw in sorted(_KEYWORDS.keys(), key=len, reverse=True):
            if self.text[self.pos:].lower().startswith(kw):
                end = self.pos + len(kw)
                # Make sure not a prefix of a longer identifier
                next_ch = self.text[end] if end < len(self.text) else ""
                if next_ch.isalnum():
                    continue
                self.tokens.append(Token(_KEYWORDS[kw], raw=kw))
                self.pos = end
                return

        # Not a keyword — check for A-F hex digit
        ch_up = self.text[self.pos].upper()
        if ch_up in "ABCDEF":
            if self.base != "HEX":
                raise SyntaxError(
                    f"Syntax ERROR: '{ch_up}' is not valid in {self.base} mode"
                )
            # Read as hex number (A-F followed by more hex digits)
            self._read_number()
            return

        # Unknown identifier
        m = re.match(r"[A-Za-z_]\w*", self.text[self.pos:])
        bad = m.group() if m else self.text[self.pos]
        raise SyntaxError(f"Syntax ERROR: '{bad}' is not allowed")

    def _base_radix(self) -> int:
        return {"DEC": 10, "HEX": 16, "BIN": 2, "OCT": 8}[self.base]


# ================================================================
# PART 5 — PARSER
# ================================================================
#
# Operator precedence (lowest → highest):
#   1. or, xnor
#   2. xor
#   3. and
#   4. + -
#   5. * /
#   6. unary: not, neg, unary minus
#   7. primary: number, (expr)
#
# All operations are on 32-bit integers.
# ================================================================

class Parser:
    """
    Accepts a token list → returns root AST node.

    Usage:
        ast = Parser(tokens).parse()
    """

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos    = 0

    def parse(self) -> object:
        """Entry point — parse full expression."""
        node = self._parse_or_xnor()
        if self.tokens[self.pos].type != TT.EOF:
            raise SyntaxError("Syntax ERROR: unexpected token after expression")
        return node

    # ── Precedence levels ─────────────────────────────────────────

    def _parse_or_xnor(self) -> object:
        """OR and XNOR — lowest precedence."""
        node = self._parse_xor()
        while self.tokens[self.pos].type in (TT.OR, TT.XNOR):
            op = self.tokens[self.pos].type
            self.pos += 1
            node = BinOp(op=op, left=node, right=self._parse_xor())
        return node

    def _parse_xor(self) -> object:
        """XOR."""
        node = self._parse_and()
        while self.tokens[self.pos].type == TT.XOR:
            self.pos += 1
            node = BinOp(op=TT.XOR, left=node, right=self._parse_and())
        return node

    def _parse_and(self) -> object:
        """AND."""
        node = self._parse_additive()
        while self.tokens[self.pos].type == TT.AND:
            self.pos += 1
            node = BinOp(op=TT.AND, left=node, right=self._parse_additive())
        return node

    def _parse_additive(self) -> object:
        """Addition and subtraction."""
        node = self._parse_multiplicative()
        while self.tokens[self.pos].type in (TT.PLUS, TT.MINUS):
            op = self.tokens[self.pos].type
            self.pos += 1
            node = BinOp(op=op, left=node, right=self._parse_multiplicative())
        return node

    def _parse_multiplicative(self) -> object:
        """Multiplication and integer division."""
        node = self._parse_unary()
        while self.tokens[self.pos].type in (TT.MUL, TT.DIV):
            op = self.tokens[self.pos].type
            self.pos += 1
            node = BinOp(op=op, left=node, right=self._parse_unary())
        return node

    def _parse_unary(self) -> object:
        """Unary: not, neg, unary minus."""
        tt = self.tokens[self.pos].type

        if tt == TT.NOT:
            self.pos += 1
            return UnaryOp(op=TT.NOT, operand=self._parse_unary())

        if tt == TT.NEG:
            self.pos += 1
            return UnaryOp(op=TT.NEG, operand=self._parse_unary())

        if tt == TT.MINUS:
            self.pos += 1
            return UnaryOp(op=TT.MINUS, operand=self._parse_unary())

        return self._parse_primary()

    def _parse_primary(self) -> object:
        """Number or parenthesized expression."""
        tok = self.tokens[self.pos]

        if tok.type == TT.NUMBER:
            self.pos += 1
            return Num(tok.value)

        if tok.type == TT.LPAREN:
            self.pos += 1
            node = self._parse_or_xnor()
            self._expect(TT.RPAREN)
            return node

        raise SyntaxError(
            f"Syntax ERROR: unexpected '{tok.raw or tok.type.name}'"
        )

    def _expect(self, expected: TT) -> None:
        """Consume next token; raise if type doesn't match."""
        tok = self.tokens[self.pos]
        if tok.type != expected:
            raise SyntaxError(
                f"Syntax ERROR: expected '{expected.name}', "
                f"got '{tok.raw or tok.type.name}'"
            )
        self.pos += 1


# ================================================================
# PART 6 — PUBLIC API
# ================================================================

def parse(expr: str, base: str) -> object:
    """
    Convert an expression string → AST root node.

    Args:
        expr: Expression string (Ans already substituted).
              Examples: "FF + 1", "1010 and 1100", "neg 5"
        base: Current base — "DEC", "HEX", "BIN", "OCT".

    Returns:
        Root AST node — pass to base_eval.evaluate() to compute.

    Raises:
        SyntaxError: Expression has invalid syntax or invalid digits.
    """
    tokens = Tokenizer(expr, base).tokenize()
    return Parser(tokens).parse()
