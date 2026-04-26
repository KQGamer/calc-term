# calc_parser.py
# --------------
# Tokenizer and Parser for Mode 9 — Expression Calculator.
#
# Responsibilities:
#   1. Tokenizer : Read input string → list of Tokens
#   2. Parser    : List of Tokens → AST (expression tree)
#
# This file does NOT evaluate — it only understands structure.
# Actual computation is handled in calc_eval.py.

import re
from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Optional


# ================================================================
# PART 1 — TOKEN TYPES
# ================================================================

class TT(Enum):
    # Literals
    NUMBER   = auto()   # 3, 1.5, 1.5E3
    VAR      = auto()   # x (used inside sigma, prod, deriv, integ)

    # Constants
    PI       = auto()   # pi
    E_CONST  = auto()   # e

    # Operators
    PLUS      = auto()  # +
    MINUS     = auto()  # -
    MUL       = auto()  # *
    DIV       = auto()  # /
    POW       = auto()  # ^
    FACT      = auto()  # !
    PERCENT   = auto()  # %
    DIVR      = auto()  # ÷R

    # Punctuation
    LPAREN    = auto()  # (
    RPAREN    = auto()  # )
    COMMA     = auto()  # ,
    UNDERSCORE= auto()  # _ (mixed number separator: 2_1/3)

    # ── Single-argument functions ──
    SIN      = auto()
    COS      = auto()
    TAN      = auto()
    ASIN     = auto()
    ACOS     = auto()
    ATAN     = auto()
    SINH     = auto()
    COSH     = auto()
    TANH     = auto()
    ASINH    = auto()
    ACOSH    = auto()
    ATANH    = auto()
    SQRT     = auto()
    CBRT     = auto()
    ABS      = auto()
    EXP      = auto()
    LN       = auto()
    LOG10    = auto()
    INT      = auto()   # truncate toward zero
    INTG     = auto()   # floor
    RND      = auto()   # round to display digits
    RANNUM   = auto()   # Ran# — no arguments

    # ── Two-argument functions ──
    LOG      = auto()   # log(x, base)
    NRT      = auto()   # nrt(n, x) — nth root
    NCR      = auto()
    NPR      = auto()
    GCD      = auto()
    LCM      = auto()
    POL      = auto()   # Pol(x, y) → polar
    REC      = auto()   # Rec(r, θ) → rectangular

    # ── Three-argument functions ──
    RANINT   = auto()   # RanInt(a, b) — actually 2 args, kept here for clarity

    # ── Calculus / iterator functions ──
    DERIV    = auto()   # d/dx(f, point)
    INTEG    = auto()   # integ(f, a, b)
    SIGMA    = auto()   # sigma(f, var, a, b)
    PROD     = auto()   # prod(f, var, a, b)

    # ── Engineering prefix ──
    ENG      = auto()   # eng(value, prefix)

    CONV_OP  = auto()   # -> (unit conversion postfix operator, e.g. in->cm)
    EOF      = auto()


# ── Keyword → Token Type mapping ──
# Sorted longest-first so "asinh" matches before "asin", etc.
# Engineering prefix token (reuse VAR type, raw holds the prefix letter)
# These are recognized by the parser ONLY inside eng() — not as standalone tokens.
# We handle them by checking tok.raw directly in _parse_func_call.

_KEYWORD_MAP: dict[str, TT] = {
    "asinh"  : TT.ASINH,
    "acosh"  : TT.ACOSH,
    "atanh"  : TT.ATANH,
    "asin"   : TT.ASIN,
    "acos"   : TT.ACOS,
    "atan"   : TT.ATAN,
    "sinh"   : TT.SINH,
    "cosh"   : TT.COSH,
    "tanh"   : TT.TANH,
    "sin"    : TT.SIN,
    "cos"    : TT.COS,
    "tan"    : TT.TAN,
    "log10"  : TT.LOG10,
    "log"    : TT.LOG,
    "ln"     : TT.LN,
    "exp"    : TT.EXP,
    "sqrt"   : TT.SQRT,
    "cbrt"   : TT.CBRT,
    "abs"    : TT.ABS,
    "nrt"    : TT.NRT,
    "nCr"    : TT.NCR,
    "nPr"    : TT.NPR,
    "gcd"    : TT.GCD,
    "lcm"    : TT.LCM,
    "Pol"    : TT.POL,
    "Rec"    : TT.REC,
    "RanInt" : TT.RANINT,
    "sigma"  : TT.SIGMA,
    "prod"   : TT.PROD,
    "eng"    : TT.ENG,
    "Intg"   : TT.INTG,
    "Int"    : TT.INT,
    "Rnd"    : TT.RND,
    "integ"  : TT.INTEG,
    "pi"     : TT.PI,
    "e"      : TT.E_CONST,
    "x"      : TT.VAR,
    # Engineering prefix letters — tokenized as VAR, validated inside eng()
    "f"      : TT.VAR,   # femto
    "p"      : TT.VAR,   # pico
    "n"      : TT.VAR,   # nano
    "u"      : TT.VAR,   # micro
    "m"      : TT.VAR,   # milli
    "k"      : TT.VAR,   # kilo
    "M"      : TT.VAR,   # mega
    "G"      : TT.VAR,   # giga
    "T"      : TT.VAR,   # tera
    "P"      : TT.VAR,   # peta
    "E"      : TT.VAR,   # exa (uppercase — distinct from e=Euler)
    # Unit names for CONV postfix operator (e.g. 10in->cm)
    "C"      : TT.VAR,
    "F"      : TT.VAR,
    "J"      : TT.VAR,
    "L"      : TT.VAR,
    "Pa"     : TT.VAR,
    "acre"   : TT.VAR,
    "atm"    : TT.VAR,
    "cal"    : TT.VAR,
    "cm"     : TT.VAR,
    "ft"     : TT.VAR,
    "galUK"  : TT.VAR,
    "galUS"  : TT.VAR,
    "hp"     : TT.VAR,
    "in"     : TT.VAR,
    "kPa"    : TT.VAR,
    "kW"     : TT.VAR,
    "kg"     : TT.VAR,
    "kgcm2"  : TT.VAR,
    "kgm"    : TT.VAR,
    "km"     : TT.VAR,
    "kmh"    : TT.VAR,
    "lb"     : TT.VAR,
    "m2"     : TT.VAR,
    "mile"   : TT.VAR,
    "mmHg"   : TT.VAR,
    "ms"     : TT.VAR,
    "nmi"    : TT.VAR,
    "oz"     : TT.VAR,
    "g"      : TT.VAR,
    "pc"     : TT.VAR,
    "psi"    : TT.VAR,
    "yd"     : TT.VAR,
    # Scientific constant names — resolved in calc_eval via CONST_VALUES
    # Universal
    "h"      : TT.VAR,
    "hbar"   : TT.VAR,
    "c0"     : TT.VAR,
    "eps0"   : TT.VAR,
    "mu0"    : TT.VAR,
    "Z0"     : TT.VAR,
    "lP"     : TT.VAR,
    "tP"     : TT.VAR,
    # Electromagnetic
    "muN"    : TT.VAR,
    "muB"    : TT.VAR,
    "ec"     : TT.VAR,
    "phi0"   : TT.VAR,
    "G0"     : TT.VAR,
    "KJ"     : TT.VAR,
    "RK"     : TT.VAR,
    # Atomic & Nuclear
    "mp"     : TT.VAR,
    "mn"     : TT.VAR,
    "me"     : TT.VAR,
    "mmu"    : TT.VAR,
    "a0"     : TT.VAR,
    "alpha"  : TT.VAR,
    "re"     : TT.VAR,
    "lamc"   : TT.VAR,
    "gammap" : TT.VAR,
    "lamcp"  : TT.VAR,
    "lamcn"  : TT.VAR,
    "Rinf"   : TT.VAR,
    "mup"    : TT.VAR,
    "mue"    : TT.VAR,
    "mun"    : TT.VAR,
    "mumu"   : TT.VAR,
    "mtau"   : TT.VAR,
    # Physico-Chemical
    "u"      : TT.VAR,
    "NA"     : TT.VAR,
    "Vm"     : TT.VAR,
    "R"      : TT.VAR,
    "c1"     : TT.VAR,
    "c2"     : TT.VAR,
    "sSB"    : TT.VAR,
    # Adopted Values
    "gn"     : TT.VAR,
    "RK90"   : TT.VAR,
    "KJ90"   : TT.VAR,
    # Other
    "t0"     : TT.VAR,
}

# Functions that need a '(' after them
_FUNC_TOKENS: frozenset[TT] = frozenset({
    TT.SIN, TT.COS, TT.TAN, TT.ASIN, TT.ACOS, TT.ATAN,
    TT.SINH, TT.COSH, TT.TANH, TT.ASINH, TT.ACOSH, TT.ATANH,
    TT.SQRT, TT.CBRT, TT.ABS, TT.EXP, TT.LN, TT.LOG10,
    TT.INT, TT.INTG, TT.RND,
    TT.LOG, TT.NRT, TT.NCR, TT.NPR, TT.GCD, TT.LCM,
    TT.POL, TT.REC, TT.RANINT,
    TT.DERIV, TT.INTEG, TT.SIGMA, TT.PROD,
    TT.ENG,
})

# Engineering prefix symbols accepted inside eng()
_ENG_PREFIXES: dict[str, int] = {
    "f": -15,  # femto
    "p": -12,  # pico
    "n": -9,   # nano
    "u": -6,   # micro  (μ entered as u)
    "m": -3,   # milli
    "k":  3,   # kilo
    "M":  6,   # mega
    "G":  9,   # giga
    "T":  12,  # tera
    "P":  15,  # peta
    "E":  18,  # exa
}


# ================================================================
# PART 2 — TOKEN DATACLASS
# ================================================================

@dataclass
class Token:
    type : TT
    value: Optional[float] = None   # Only for NUMBER
    raw  : str             = ""     # Original text (debug / error messages)

    def __repr__(self) -> str:
        if self.value is not None:
            return f"Token({self.type.name}, {self.value})"
        return f"Token({self.type.name})"


# ================================================================
# PART 3 — AST NODES
# ================================================================

@dataclass
class Num:
    """Real number literal."""
    value: float

@dataclass
class Const:
    """Named constant: 'pi' or 'e'."""
    name: str

@dataclass
class Var:
    """Variable placeholder used inside calculus expressions."""
    name: str   # always "x" for now

@dataclass
class BinOp:
    """Binary operation: left OP right."""
    op   : TT
    left : object
    right: object

@dataclass
class UnaryOp:
    """Unary operation: OP operand."""
    op     : TT      # MINUS or FACT
    operand: object

@dataclass
class FuncCall:
    """Standard function call: func(arg1, arg2, ...)."""
    func: TT
    args: list

@dataclass
class MixedNumber:
    """
    Mixed number: whole_numer/denom.
    Example: 2_1/3 → whole=2, numer=1, denom=3 → value = 7/3
    """
    whole: object   # AST node for the whole part
    numer: object   # AST node for numerator
    denom: object   # AST node for denominator

@dataclass
class ConvOp:
    """
    Postfix unit conversion: value in->cm
    func_name is the conversion key, e.g. 'in->cm'
    """
    operand  : object
    func_name: str


@dataclass
class DivR:
    """
    Integer division with remainder: left ÷R right.
    Returns (quotient, remainder) tuple — formatted specially.
    """
    left : object
    right: object

@dataclass
class Percent:
    """
    Context-aware percent operator.
    context = left-hand side node if % follows +/-, else None.
    Example:
        200 + 5%  → Percent(Num(5), context=Num(200))  → 10
        5%        → Percent(Num(5), context=None)       → 0.05
    """
    operand: object
    context: object   # None when % stands alone or after * /

@dataclass
class EngPrefix:
    """Engineering prefix: eng(value, prefix_char)."""
    value : object   # AST node
    prefix: str      # one of the keys in _ENG_PREFIXES

@dataclass
class Deriv:
    """Numerical derivative: d/dx(f(x), point)."""
    func_ast: object   # AST of f(x) — contains Var("x")
    point   : object   # AST of evaluation point

@dataclass
class Integ:
    """Numerical definite integral: integ(f(x), lo, hi)."""
    func_ast: object   # AST of f(x)
    lo      : object
    hi      : object

@dataclass
class Sigma:
    """Summation: sigma(f(x), x, lo, hi)."""
    func_ast: object
    var     : str      # variable name (always "x")
    lo      : object
    hi      : object

@dataclass
class Prod:
    """Product: prod(f(x), x, lo, hi)."""
    func_ast: object
    var     : str
    lo      : object
    hi      : object


# ================================================================
# PART 4 — TOKENIZER
# ================================================================

class Tokenizer:
    """
    Converts an input string → list of Tokens.

    Special handling:
    - 'Ran#'  → RANNUM token (no parentheses)
    - 'd/dx'  → DERIV token (spans 4 characters: d / d x)
    - '÷R'    → DIVR token
    - '1.5E3' → NUMBER(1500)  [scientific notation, E is NOT exa here]
    - '_'     → UNDERSCORE (mixed number separator)
    """

    def __init__(self, text: str):
        self.text  = text.strip()
        self.pos   = 0
        self.tokens: list[Token] = []

    def tokenize(self) -> list[Token]:
        """Run full tokenization and return token list."""
        while self.pos < len(self.text):
            self._skip_spaces()
            if self.pos >= len(self.text):
                break

            ch   = self.text[self.pos]
            rest = self.text[self.pos:]

            # ── d/dx — derivative operator ──
            # Matches: d/dx  (case-sensitive, no spaces inside)
            if rest.startswith("d/dx"):
                self.tokens.append(Token(TT.DERIV, raw="d/dx"))
                self.pos += 4
                continue

            # ── Ran# — random number, no arguments ──
            if rest.startswith("Ran#"):
                self.tokens.append(Token(TT.RANNUM, raw="Ran#"))
                self.pos += 4
                continue

            # ── -> — unit conversion postfix operator ──
            if rest.startswith("->"):
                self.tokens.append(Token(TT.CONV_OP, raw="->"))
                self.pos += 2
                continue

            # ── ÷R or /R — integer division with remainder ──
            if rest.startswith("÷R") or rest.startswith("/R"):
                length = 2
                raw    = rest[:length]
                self.tokens.append(Token(TT.DIVR, raw=raw))
                self.pos += length
                continue

            # ── Number (including scientific notation 1.5E3) ──
            if ch.isdigit() or ch == ".":
                self._read_number()
                continue

            # ── Keyword / function / constant / variable ──
            if ch.isalpha() or ch == "_":
                self._read_keyword()
                continue

            # ── Single-character operators and punctuation ──
            _SIMPLE: dict[str, TT] = {
                "+": TT.PLUS,
                "-": TT.MINUS,
                "*": TT.MUL,
                "/": TT.DIV,
                "^": TT.POW,
                "!": TT.FACT,
                "%": TT.PERCENT,
                "(": TT.LPAREN,
                ")": TT.RPAREN,
                ",": TT.COMMA,
            }
            if ch in _SIMPLE:
                self.tokens.append(Token(_SIMPLE[ch], raw=ch))
                self.pos += 1
                continue

            raise SyntaxError(f"Syntax ERROR: invalid character '{ch}'")

        self.tokens.append(Token(TT.EOF, raw=""))
        return self.tokens

    # ── Tokenizer helpers ────────────────────────────────────────

    def _skip_spaces(self) -> None:
        while self.pos < len(self.text) and self.text[self.pos] == " ":
            self.pos += 1

    def _read_number(self) -> None:
        """
        Read a real number, including scientific notation (1.5E3, 2E-4).
        Note: 'E' here means *10^, NOT the exa prefix.
        The exa prefix is only valid inside eng(value, E).
        """
        m = re.match(r"\d+\.?\d*([Ee][+\-]?\d+)?", self.text[self.pos:])
        if not m:
            raise SyntaxError("Syntax ERROR: malformed number")
        raw = m.group()
        self.tokens.append(Token(TT.NUMBER, float(raw), raw=raw))
        self.pos += len(raw)

    def _read_keyword(self) -> None:
        """
        Read a keyword, function name, constant, or variable.
        Underscore alone (not starting an identifier) is UNDERSCORE token.
        Keywords sorted longest-first to avoid prefix clashes.
        """
        # Bare underscore — mixed number separator
        if self.text[self.pos] == "_":
            self.tokens.append(Token(TT.UNDERSCORE, raw="_"))
            self.pos += 1
            return

        for keyword in sorted(_KEYWORD_MAP.keys(), key=len, reverse=True):
            if self.text[self.pos:].startswith(keyword):
                end    = self.pos + len(keyword)
                next_ch = self.text[end] if end < len(self.text) else ""
                # Make sure keyword is not a prefix of a longer identifier
                if next_ch.isalnum() or next_ch == "_":
                    continue
                self.tokens.append(Token(_KEYWORD_MAP[keyword], raw=keyword))
                self.pos = end
                return

        # Unknown identifier
        m = re.match(r"[A-Za-z_]\w*", self.text[self.pos:])
        bad = m.group() if m else self.text[self.pos]
        raise SyntaxError(f"Syntax ERROR: '{bad}' is not allowed")


# ================================================================
# PART 5 — PARSER
# ================================================================
#
# Operator precedence (lowest → highest):
#   1. ÷R
#   2. + -  (also handles % context)
#   3. * /
#   4. unary -
#   5. ^  (right-associative)
#   6. !  (postfix)
#   7. primary  (numbers, constants, functions, parentheses)
#
# Mixed numbers (2_1/3) are resolved inside _parse_primary.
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
        node = self._parse_divr()
        if self.tokens[self.pos].type != TT.EOF:
            raise SyntaxError("Syntax ERROR: unexpected token after expression")
        return node

    # ── Precedence levels ─────────────────────────────────────────

    def _parse_divr(self) -> object:
        """÷R — integer division with remainder (lowest precedence)."""
        node = self._parse_additive()
        while self.tokens[self.pos].type == TT.DIVR:
            self.pos += 1
            right = self._parse_additive()
            node  = DivR(left=node, right=right)
        return node

    def _parse_additive(self) -> object:
        """
        Addition and subtraction.
        Percent (%) is context-aware:
          200 + 5%  → the % node receives 200 as context
          200 - 5%  → same
          Other positions: context = None
        """
        node = self._parse_multiplicative()

        while self.tokens[self.pos].type in (TT.PLUS, TT.MINUS):
            op    = self.tokens[self.pos].type
            self.pos += 1
            right = self._parse_multiplicative()

            # If right side ends with a bare % operand, inject context
            if isinstance(right, Percent) and right.context is None:
                right = Percent(operand=right.operand, context=node)

            node = BinOp(op=op, left=node, right=right)

        return node

    def _parse_multiplicative(self) -> object:
        """
        Multiplication, division, and implicit multiplication.
        % after * or / has no context (means ÷100).
        """
        node = self._parse_unary()

        while True:
            tt = self.tokens[self.pos].type

            # Explicit * or /
            if tt in (TT.MUL, TT.DIV):
                op = tt
                self.pos += 1
                right = self._parse_unary()
                # % after * / has no left-context
                if isinstance(right, Percent) and right.context is None:
                    pass   # keep context=None
                node = BinOp(op=op, left=node, right=right)

            # Implicit multiplication:
            # number/constant/var/lparen immediately after a primary
            elif tt in (TT.NUMBER, TT.PI, TT.E_CONST, TT.VAR, TT.LPAREN):
                right = self._parse_unary()
                node  = BinOp(op=TT.MUL, left=node, right=right)

            # Implicit multiplication before a function: 2sin(x) → 2*sin(x)
            elif tt in _FUNC_TOKENS:
                right = self._parse_unary()
                node  = BinOp(op=TT.MUL, left=node, right=right)

            else:
                break

        return node

    def _parse_unary(self) -> object:
        """Unary negation: -x, -(expr)."""
        if self.tokens[self.pos].type == TT.MINUS:
            self.pos += 1
            operand = self._parse_unary()   # recursive for --x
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
            exp  = self._parse_unary()   # right-associative
            return BinOp(op=TT.POW, left=base, right=exp)
        return base

    def _parse_factorial(self) -> object:
        """Postfix factorial, percent, and CONV operator."""
        node = self._parse_primary()

        while self.tokens[self.pos].type in (TT.FACT, TT.PERCENT, TT.CONV_OP):
            tt = self.tokens[self.pos].type
            self.pos += 1
            if tt == TT.FACT:
                node = UnaryOp(op=TT.FACT, operand=node)
            elif tt == TT.PERCENT:
                node = Percent(operand=node, context=None)
            else:
                # CONV_OP '->': node at this point is the VALUE (e.g. Num(10))
                # OR: if node is Var (a unit name), the real value is the
                # expression BEFORE the implicit mul that produced this Var.
                # Read right-hand unit name and build ConvOp(value, func_name)
                right_name = self._read_unit_name()
                # If node is Var, it means 'in' from '10in' was parsed as
                # implicit mul: BinOp(MUL, Num(10), Var('in'))
                # We reconstruct: ConvOp wraps the whole expression
                node = ConvOp(operand=node, func_name=right_name)

        return node

    def _read_unit_name(self) -> str:
        """
        Read right-hand unit identifier after '->'.
        Examples: cm, kPa, galUS, m2, kgcm2
        """
        tok = self.tokens[self.pos]
        if tok.type != TT.VAR:
            raise SyntaxError(
                f"Syntax ERROR: expected unit name after '->'"
            )
        self.pos += 1
        return tok.raw

    def _parse_primary(self) -> object:
        """
        Highest precedence: literals, constants, variables,
        parenthesized expressions, function calls, mixed numbers.
        """
        tok = self.tokens[self.pos]

        # ── Number ──
        if tok.type == TT.NUMBER:
            self.pos += 1
            num_node = Num(tok.value)

            # Mixed number: 2_1/3
            # Pattern: NUMBER UNDERSCORE NUMBER DIV NUMBER
            if self.tokens[self.pos].type == TT.UNDERSCORE:
                return self._parse_mixed_number(num_node)

            return num_node

        # ── Constants ──
        if tok.type == TT.PI:
            self.pos += 1
            return Const("pi")

        if tok.type == TT.E_CONST:
            self.pos += 1
            return Const("e")

        # ── Variable x ──
        if tok.type == TT.VAR:
            self.pos += 1
            return Var(tok.raw)

        # ── Ran# — no parentheses ──
        if tok.type == TT.RANNUM:
            self.pos += 1
            return FuncCall(func=TT.RANNUM, args=[])

        # ── Parenthesized expression ──
        if tok.type == TT.LPAREN:
            self.pos += 1
            node = self._parse_additive()
            self._expect(TT.RPAREN)
            return node

        # ── d/dx — derivative ──
        if tok.type == TT.DERIV:
            return self._parse_deriv()

        # ── Function calls ──
        if tok.type in _FUNC_TOKENS:
            return self._parse_func_call(tok.type)

        raise SyntaxError(
            f"Syntax ERROR: unexpected '{tok.raw or tok.type.name}'"
        )

    # ── Special parse methods ─────────────────────────────────────

    def _parse_mixed_number(self, whole_node: Num) -> MixedNumber:
        """
        Parse mixed number after whole part is already consumed.
        Pattern: <whole> _ <numer> / <denom>
        Example: 2_1/3 → MixedNumber(Num(2), Num(1), Num(3))
        """
        self._expect(TT.UNDERSCORE)

        # Numerator must be a plain number
        if self.tokens[self.pos].type != TT.NUMBER:
            raise SyntaxError(
                "Syntax ERROR: expected numerator after '_' in mixed number"
            )
        numer_node = Num(self.tokens[self.pos].value)
        self.pos += 1

        self._expect(TT.DIV)

        # Denominator must be a plain number
        if self.tokens[self.pos].type != TT.NUMBER:
            raise SyntaxError(
                "Syntax ERROR: expected denominator in mixed number"
            )
        denom_node = Num(self.tokens[self.pos].value)
        self.pos += 1

        return MixedNumber(whole=whole_node, numer=numer_node, denom=denom_node)

    def _parse_deriv(self) -> Deriv:
        """
        Parse derivative: d/dx(f(x), point)
        Token DERIV is already matched; consume it then parse args.
        """
        self.pos += 1   # consume DERIV token
        self._expect(TT.LPAREN)

        func_ast = self._parse_additive()   # f(x) — may contain Var("x")
        self._expect(TT.COMMA)
        point    = self._parse_additive()   # evaluation point

        self._expect(TT.RPAREN)
        return Deriv(func_ast=func_ast, point=point)

    def _parse_func_call(self, func_type: TT) -> object:
        """
        Parse a function call: funcName(arg1, arg2, ...).
        Special handling for:
          - eng(value, prefix)  — second arg is a prefix char, not an expression
          - sigma / prod        — second arg is variable name, not an expression
          - integ               — implicit variable x
        """
        self.pos += 1           # consume function name token
        self._expect(TT.LPAREN)

        # ── eng(value, prefix) ──
        if func_type == TT.ENG:
            value_node = self._parse_additive()
            self._expect(TT.COMMA)

            # Second arg is a raw prefix char — accept any token whose
            # raw text is a valid engineering prefix (f,p,n,u,m,k,M,G,T,P,E)
            tok = self.tokens[self.pos]
            if tok.raw not in _ENG_PREFIXES:
                raise SyntaxError(
                    f"Syntax ERROR: unknown engineering prefix '{tok.raw}'"
                )
            prefix = tok.raw
            self.pos += 1   # consume the prefix token (whatever its TT is)
            self._expect(TT.RPAREN)
            return EngPrefix(value=value_node, prefix=prefix)

        # ── sigma(f, var, lo, hi) ──
        if func_type == TT.SIGMA:
            func_ast = self._parse_additive()
            self._expect(TT.COMMA)
            var = self._parse_var_name()
            self._expect(TT.COMMA)
            lo = self._parse_additive()
            self._expect(TT.COMMA)
            hi = self._parse_additive()
            self._expect(TT.RPAREN)
            return Sigma(func_ast=func_ast, var=var, lo=lo, hi=hi)

        # ── prod(f, var, lo, hi) ──
        if func_type == TT.PROD:
            func_ast = self._parse_additive()
            self._expect(TT.COMMA)
            var = self._parse_var_name()
            self._expect(TT.COMMA)
            lo = self._parse_additive()
            self._expect(TT.COMMA)
            hi = self._parse_additive()
            self._expect(TT.RPAREN)
            return Prod(func_ast=func_ast, var=var, lo=lo, hi=hi)

        # ── integ(f, lo, hi) ── variable x is implicit
        if func_type == TT.INTEG:
            func_ast = self._parse_additive()
            self._expect(TT.COMMA)
            lo = self._parse_additive()
            self._expect(TT.COMMA)
            hi = self._parse_additive()
            self._expect(TT.RPAREN)
            return Integ(func_ast=func_ast, lo=lo, hi=hi)

        # ── Standard function: collect all comma-separated args ──
        args = [self._parse_additive()]
        while self.tokens[self.pos].type == TT.COMMA:
            self.pos += 1
            args.append(self._parse_additive())
        self._expect(TT.RPAREN)

        # Validate argument count
        _ARG_COUNT: dict[TT, int] = {
            # 1-arg
            TT.SIN: 1, TT.COS: 1, TT.TAN: 1,
            TT.ASIN: 1, TT.ACOS: 1, TT.ATAN: 1,
            TT.SINH: 1, TT.COSH: 1, TT.TANH: 1,
            TT.ASINH: 1, TT.ACOSH: 1, TT.ATANH: 1,
            TT.SQRT: 1, TT.CBRT: 1, TT.ABS: 1,
            TT.EXP: 1, TT.LN: 1, TT.LOG10: 1,
            TT.INT: 1, TT.INTG: 1, TT.RND: 1,
            # 2-arg
            TT.LOG: 2, TT.NRT: 2,
            TT.NCR: 2, TT.NPR: 2,
            TT.GCD: 2, TT.LCM: 2,
            TT.POL: 2, TT.REC: 2,
            TT.RANINT: 2,
        }
        expected = _ARG_COUNT.get(func_type)
        if expected is not None and len(args) != expected:
            raise SyntaxError(
                f"Syntax ERROR: {func_type.name} expects {expected} "
                f"argument(s), got {len(args)}"
            )

        return FuncCall(func=func_type, args=args)

    def _parse_var_name(self) -> str:
        """
        Consume a VAR token and return its name.
        Used for sigma/prod variable argument.
        """
        tok = self.tokens[self.pos]
        if tok.type != TT.VAR:
            raise SyntaxError(
                f"Syntax ERROR: expected variable name, got '{tok.raw}'"
            )
        self.pos += 1
        return tok.raw

    def _expect(self, expected: TT) -> None:
        """Consume the next token; raise SyntaxError if type doesn't match."""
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

def parse(expr: str) -> object:
    """
    Convert an expression string → AST root node.

    Args:
        expr: Expression string (Ans/PreAns already substituted).
              Examples: "2+3", "sin(30)", "sigma(x^2,x,1,5)"

    Returns:
        Root AST node — pass to calc_eval.evaluate() to compute.

    Raises:
        SyntaxError: Expression has invalid syntax.
    """
    tokens = Tokenizer(expr).tokenize()
    return Parser(tokens).parse()
