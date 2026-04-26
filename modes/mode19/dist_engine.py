# dist_engine.py
# ---------------
# Mode 19 — Distribution (Casio fx-580VN X simulator)
#
# Supported distributions (Casio menu order):
#   Normal PD       normalPD(x, σ, μ)              → f(x)
#   Normal CD       normalCD(lower, upper, σ, μ)   → p
#   Inverse Normal  invNormal(area, σ, μ)           → x  (left-tail)
#   Binomial PD     binomialPD(x, n, p)             → P(X = x)
#   Binomial CD     binomialCD(x, n, p)             → P(X ≤ x)
#   Poisson PD      poissonPD(x, λ)                 → P(X = x)
#   Poisson CD      poissonCD(x, λ)                 → P(X ≤ x)
#
# All computation delegates to scipy.stats.
# Results rounded to 10 significant digits (Casio convention).
#
# Public API:
#   engine = DistEngine()
#   result = engine.compute(dist_key, params)  → DistResult
#   # dist_key: one of DIST_KEYS
#   # params: dict of field_name → float
#
# DistResult:
#   .value   float  — primary answer
#   .label   str    — "p", "f(x)", "x"
#   .inputs  dict   — echoed inputs
#   .dist    str    — dist_key

from __future__ import annotations

import math
import json
from dataclasses import dataclass
from pathlib import Path

from scipy import stats as _st

# ================================================================
# CUSTOM EXCEPTIONS
# ================================================================

class DistInputERROR(Exception):
    """Invalid parameter value (domain / type error)."""
    pass

class DistMathERROR(Exception):
    """Computation failed (overflow, undefined, etc.)."""
    pass


# ================================================================
# DISTRIBUTION REGISTRY
# ================================================================
# Each entry defines:
#   label     — display name
#   fields    — ordered list of (param_key, display_label, unit_hint)
#   result_label — what the output represents
#   validator — callable(params) → None  (raises DistInputERROR)
#   compute   — callable(params) → float

def _req_sigma(p: dict) -> None:
    if p["sigma"] <= 0:
        raise DistInputERROR("σ must be > 0")

def _req_sigma_mu(p: dict) -> None:
    _req_sigma(p)

def _req_area(p: dict) -> None:
    if not (0 < p["area"] < 1):
        raise DistInputERROR("area must be in (0, 1)")

def _req_binomial(p: dict) -> None:
    n = p["n"]
    prob = p["p"]
    x = p["x"]
    if n < 1 or n != int(n):
        raise DistInputERROR("n must be a positive integer")
    if not (0 <= prob <= 1):
        raise DistInputERROR("p must be in [0, 1]")
    if x < 0 or x != int(x):
        raise DistInputERROR("x must be a non-negative integer")
    if x > n:
        raise DistInputERROR("x must be ≤ n")

def _req_poisson(p: dict) -> None:
    lam = p["lambda"]
    x   = p["x"]
    if lam <= 0:
        raise DistInputERROR("λ must be > 0")
    if x < 0 or x != int(x):
        raise DistInputERROR("x must be a non-negative integer")

def _compute_normal_pd(p: dict) -> float:
    return float(_st.norm.pdf(p["x"], loc=p["mu"], scale=p["sigma"]))

def _compute_normal_cd(p: dict) -> float:
    lo, hi = p["lower"], p["upper"]
    if lo > hi:
        raise DistInputERROR("lower must be ≤ upper")
    dist = _st.norm(loc=p["mu"], scale=p["sigma"])
    return float(dist.cdf(hi) - dist.cdf(lo))

def _compute_inv_normal(p: dict) -> float:
    _req_area(p)
    return float(_st.norm.ppf(p["area"], loc=p["mu"], scale=p["sigma"]))

def _compute_binomial_pd(p: dict) -> float:
    return float(_st.binom.pmf(int(p["x"]), int(p["n"]), p["p"]))

def _compute_binomial_cd(p: dict) -> float:
    return float(_st.binom.cdf(int(p["x"]), int(p["n"]), p["p"]))

def _compute_poisson_pd(p: dict) -> float:
    return float(_st.poisson.pmf(int(p["x"]), p["lambda"]))

def _compute_poisson_cd(p: dict) -> float:
    return float(_st.poisson.cdf(int(p["x"]), p["lambda"]))


# ── Field spec: (key, display_label) ────────────────────────────
# display_label shown in the input form, e.g. "x =" or "σ ="

_FIELDS_NORMAL_PD  = [("x", "x"), ("sigma", "σ"), ("mu", "μ")]
_FIELDS_NORMAL_CD  = [("lower", "Lower"), ("upper", "Upper"), ("sigma", "σ"), ("mu", "μ")]
_FIELDS_INV_NORMAL = [("area", "Area"), ("sigma", "σ"), ("mu", "μ")]
_FIELDS_BINOM      = [("x", "x"), ("n", "n"), ("p", "p")]
_FIELDS_POISSON    = [("x", "x"), ("lambda", "λ")]


# dist_key → (display_name, fields, result_label, validator, compute_fn)
DIST_REGISTRY: dict[str, dict] = {
    "normalPD": {
        "name":         "Normal PD",
        "fields":       _FIELDS_NORMAL_PD,
        "result_label": "f(x)",
        "validator":    lambda p: _req_sigma_mu(p),
        "compute":      _compute_normal_pd,
    },
    "normalCD": {
        "name":         "Normal CD",
        "fields":       _FIELDS_NORMAL_CD,
        "result_label": "p",
        "validator":    lambda p: (_req_sigma_mu(p)),
        "compute":      _compute_normal_cd,
    },
    "invNormal": {
        "name":         "Inverse Normal",
        "fields":       _FIELDS_INV_NORMAL,
        "result_label": "x",
        "validator":    lambda p: (_req_area(p), _req_sigma_mu(p)),
        "compute":      _compute_inv_normal,
    },
    "binomialPD": {
        "name":         "Binomial PD",
        "fields":       _FIELDS_BINOM,
        "result_label": "P(X=x)",
        "validator":    _req_binomial,
        "compute":      _compute_binomial_pd,
    },
    "binomialCD": {
        "name":         "Binomial CD",
        "fields":       _FIELDS_BINOM,
        "result_label": "P(X≤x)",
        "validator":    _req_binomial,
        "compute":      _compute_binomial_cd,
    },
    "poissonPD": {
        "name":         "Poisson PD",
        "fields":       _FIELDS_POISSON,
        "result_label": "P(X=x)",
        "validator":    _req_poisson,
        "compute":      _compute_poisson_pd,
    },
    "poissonCD": {
        "name":         "Poisson CD",
        "fields":       _FIELDS_POISSON,
        "result_label": "P(X≤x)",
        "validator":    _req_poisson,
        "compute":      _compute_poisson_cd,
    },
}

# Ordered list for menu display
DIST_KEYS = list(DIST_REGISTRY.keys())


# ================================================================
# RESULT DATACLASS
# ================================================================

@dataclass
class DistResult:
    dist:   str          # dist_key
    value:  float        # computed answer
    label:  str          # "p", "f(x)", "x", etc.
    inputs: dict         # echoed param dict


# ================================================================
# EXPRESSION EVALUATOR  (scalar only, uses basic math)
# ================================================================
# Reuses the project's own engine for expression parsing so users
# can type  1/sqrt(2)  or  sin(30)  in any parameter field.

def eval_param_expr(raw: str, angle_mode: str = "DEG") -> float:
    """
    Evaluate a parameter expression string → float.
    Uses the project's scalar engine (VectorParser/MatrixParser both
    evaluate scalars; we use a lightweight direct math eval here to
    avoid circular imports — engine files are siblings).

    Raises DistInputERROR on bad expression or non-scalar result.
    """
    s = raw.strip()
    if not s:
        raise DistInputERROR("Empty field")
    # Delegate to matrix_engine scalar evaluator (already in project)
    try:
        from modes.mode18.matrix_engine import MatrixParser, SyntaxERROR, MathERROR, UndefinedERROR, DimensionERROR
        parser = MatrixParser()
        result = parser.evaluate(s, angle_mode)
        if isinstance(result, list):
            raise DistInputERROR("Expression must be a scalar, not a matrix")
        return float(result)
    except DistInputERROR:
        raise
    except Exception as exc:
        msg = str(exc)
        # Strip "Xxx ERROR: " prefix for compact display
        if ": " in msg:
            msg = msg.split(": ", 1)[1]
        raise DistInputERROR(msg)


# ================================================================
# DIST ENGINE
# ================================================================

class DistEngine:
    """
    Stateless computation engine for Mode 19.

    Usage:
        engine = DistEngine(state_path)
        result = engine.compute("normalPD", {"x": 0.0, "sigma": 1.0, "mu": 0.0})
        # → DistResult(dist="normalPD", value=0.3989422804, label="f(x)", ...)
    """

    def __init__(self, state_path: str | Path | None = None):
        _base = Path(__file__).parent
        self._sp = Path(state_path) if state_path else _base / "state.json"

    # ── State I/O ────────────────────────────────────────────────

    def load_scalar_ans(self) -> float:
        try:
            data = json.loads(self._sp.read_text(encoding="utf-8"))
            return float(data.get("ans", 0.0))
        except Exception:
            return 0.0

    def save_scalar_ans(self, value: float) -> None:
        try:
            data = {}
            if self._sp.exists():
                data = json.loads(self._sp.read_text(encoding="utf-8"))
            data["ans"] = value
            self._sp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def load_angle_mode(self) -> str:
        try:
            data = json.loads(self._sp.read_text(encoding="utf-8"))
            m = data.get("angle_mode", "DEG").upper()
            return m if m in ("DEG", "RAD", "GRA") else "DEG"
        except Exception:
            return "DEG"

    # ── Compute ──────────────────────────────────────────────────

    def compute(self, dist_key: str, params: dict) -> DistResult:
        """
        Validate and compute a distribution result.

        params: dict mapping field keys → float
                (already evaluated from raw strings)

        Raises DistInputERROR on bad params, DistMathERROR on overflow.
        """
        if dist_key not in DIST_REGISTRY:
            raise DistInputERROR(f"Unknown distribution '{dist_key}'")

        reg = DIST_REGISTRY[dist_key]

        # Validate
        try:
            reg["validator"](params)
        except DistInputERROR:
            raise
        except Exception as exc:
            raise DistInputERROR(str(exc))

        # Compute
        try:
            raw = reg["compute"](params)
        except DistInputERROR:
            raise
        except Exception as exc:
            raise DistMathERROR(f"Math ERROR: {exc}")

        if math.isnan(raw):
            raise DistMathERROR("Math ERROR: Result is NaN")
        if math.isinf(raw):
            raise DistMathERROR("Math ERROR: Result Overflow")

        # Round to 10 significant digits (Casio convention)
        value = float(f"{raw:.10g}")

        result = DistResult(
            dist   = dist_key,
            value  = value,
            label  = reg["result_label"],
            inputs = dict(params),
        )

        # Persist to Ans
        self.save_scalar_ans(value)

        return result

    # ── Helpers for UI ───────────────────────────────────────────

    @staticmethod
    def fields_for(dist_key: str) -> list[tuple[str, str]]:
        """Return [(key, display_label), ...] for the given distribution."""
        return DIST_REGISTRY[dist_key]["fields"]

    @staticmethod
    def name_of(dist_key: str) -> str:
        return DIST_REGISTRY[dist_key]["name"]

    @staticmethod
    def result_label_of(dist_key: str) -> str:
        return DIST_REGISTRY[dist_key]["result_label"]

    # ── Formatting ───────────────────────────────────────────────

    @staticmethod
    def fmt_value(v: float) -> str:
        """Format a result float for display (10 sig-fig, strip zeros)."""
        if math.isinf(v):
            return "-∞" if v < 0 else "∞"
        if math.isnan(v):
            return "NaN"
        return f"{v:.10g}"
