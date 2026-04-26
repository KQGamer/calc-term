# speed_engine.py
# ----------------
# Mode 20 — Math Speed Test (Casio fx-580VN X simulator)
#
# Responsibilities:
#   - Question generation  (all 4 ops, adaptive difficulty)
#   - Answer validation
#   - Score / streak tracking
#   - High-score persistence  (speed_scores.json)
#   - Difficulty scaling based on correct streak
#
# Public API:
#   engine = SpeedEngine(scores_path)
#   engine.new_session(duration)      → starts a timed session
#   q = engine.next_question()        → Question
#   result = engine.submit(answer)    → AnswerResult
#   summary = engine.end_session()    → SessionSummary
#   engine.save_scores()

from __future__ import annotations

import json
import math
import random
import time
from dataclasses import dataclass, field
from pathlib import Path


# ================================================================
# DIFFICULTY TIERS
# ================================================================
# Each tier defines operand ranges for all 4 ops.
# Tier escalates when correct streak hits threshold.

_TIERS = [
    # tier 0 — easy
    {
        "name":       "Easy",
        "add_sub":    (2, 30),
        "mul":        (2, 9),
        "div":        (2, 9),    # divisor range; dividend = divisor * k
        "streak_up":  10,         # streak needed to level up
    },
    # tier 1 — medium
    {
        "name":       "Medium",
        "add_sub":    (5, 60),
        "mul":        (2, 20),
        "div":        (2, 20),
        "streak_up":  20,
    },
    # tier 2 — hard
    {
        "name":       "Hard",
        "add_sub":    (10, 100),
        "mul":        (2, 30),
        "div":        (2, 30),
        "streak_up":  None,      # max tier
    },
]

_MAX_TIER = len(_TIERS) - 1


# ================================================================
# DATA CLASSES
# ================================================================

@dataclass
class Question:
    text:    str     # e.g. "12 × 7 = ?"
    answer:  int     # correct answer
    op:      str     # "+", "-", "×", "÷"
    tier:    int     # difficulty tier at time of generation


@dataclass
class AnswerResult:
    correct:      bool
    given:        int | None   # None if non-integer input
    expected:     int
    question:     Question
    streak:       int          # current correct streak after this answer
    combo_broken: int          # streak length before reset (0 if correct)
    tier:         int          # tier after this answer
    tier_up:      bool         # True if tier just increased


@dataclass
class SessionSummary:
    duration:    int           # seconds chosen
    elapsed:     float         # actual seconds played
    total:       int
    correct:     int
    wrong:       int
    accuracy:    float         # 0.0 – 1.0
    score:       int           # = correct count
    best_streak: int
    tier_reached: int
    is_new_highscore: bool
    prev_highscore:   int


# ================================================================
# QUESTION GENERATOR
# ================================================================

def _gen_question(tier: int) -> Question:
    """Generate a random question at the given difficulty tier."""
    t    = _TIERS[min(tier, _MAX_TIER)]
    op   = random.choice(["+", "-", "×", "÷"])

    if op in ("+", "-"):
        lo, hi = t["add_sub"]
        a = random.randint(lo, hi)
        b = random.randint(lo, hi)
        if op == "+":
            ans = a + b
        else:
            # Ensure non-negative result; swap if needed
            a, b = max(a, b), min(a, b)
            ans  = a - b
        text = f"{a} {op} {b} = ?"

    elif op == "×":
        lo, hi = t["mul"]
        a   = random.randint(lo, hi)
        b   = random.randint(lo, hi)
        ans = a * b
        text = f"{a} × {b} = ?"

    else:  # ÷
        lo, hi = t["div"]
        divisor  = random.randint(lo, hi)
        quotient = random.randint(lo, hi)
        dividend = divisor * quotient   # guaranteed integer result
        ans  = quotient
        text = f"{dividend} ÷ {divisor} = ?"

    return Question(text=text, answer=ans, op=op, tier=tier)


# ================================================================
# SPEED ENGINE
# ================================================================

class SpeedEngine:
    """
    Manages one speed-test session.

    Typical flow:
        engine.new_session(60)
        while not engine.time_up():
            q = engine.next_question()
            result = engine.submit(user_answer_int)
        summary = engine.end_session()
        engine.save_scores()
    """

    def __init__(self, scores_path: str | Path | None = None):
        _base = Path(__file__).parent
        self._sp = Path(scores_path) if scores_path else _base / "speed_scores.json"

        # Session state (reset by new_session)
        self._duration:    int   = 60
        self._start_time:  float = 0.0
        self._freeze_until: float = 0.0   # time.time() until freeze expires

        self._total:       int   = 0
        self._correct:     int   = 0
        self._streak:      int   = 0      # current correct streak
        self._best_streak: int   = 0
        self._tier:        int   = 0
        self._current_q:   Question | None = None

        # Persistent scores
        self._scores = self._load_scores()

    # ── Persistence ──────────────────────────────────────────────

    def _load_scores(self) -> dict:
        try:
            return json.loads(self._sp.read_text(encoding="utf-8"))
        except Exception:
            return {}   # {duration_str: {"highscore": int, "accuracy": float}}
        
    def reload_scores(self) -> None:
        """Reload scores from disk (call after another engine instance saved)."""
        self._scores = self._load_scores()

    def save_scores(self) -> None:
        try:
            self._sp.write_text(
                json.dumps(self._scores, indent=2), encoding="utf-8"
            )
        except Exception:
            pass

    def get_highscore(self, duration: int) -> int:
        return self._scores.get(str(duration), {}).get("highscore", 0)

    def get_best_accuracy(self, duration: int) -> float:
        return self._scores.get(str(duration), {}).get("accuracy", 0.0)

    def get_global_stats(self) -> dict:
        """Return lifetime cumulative stats. Always returns a complete dict."""
        g = self._scores.get("global_stats", {})
        return {
            "total_correct":  g.get("total_correct",  0),
            "total_wrong":    g.get("total_wrong",    0),
            "total_playtime": g.get("total_playtime", 0.0),
            "total_sessions": g.get("total_sessions", 0),
        }

    # ── Session control ──────────────────────────────────────────

    def new_session(self, duration: int) -> None:
        """Start a fresh session. duration in seconds."""
        self._duration    = duration
        self._start_time  = time.time()
        self._freeze_until = 0.0
        self._total       = 0
        self._correct     = 0
        self._streak      = 0
        self._best_streak = 0
        self._tier        = 0
        self._current_q   = None

    def time_remaining(self) -> float:
        """Seconds left in session (includes freeze time)."""
        elapsed = time.time() - self._start_time
        return max(0.0, self._duration - elapsed)

    def time_up(self) -> bool:
        return self.time_remaining() <= 0.0

    def is_frozen(self) -> bool:
        """True during the 1.5s wrong-answer freeze."""
        return time.time() < self._freeze_until

    def freeze_remaining(self) -> float:
        return max(0.0, self._freeze_until - time.time())

    # ── Gameplay ─────────────────────────────────────────────────

    def next_question(self) -> Question:
        """Generate and store the next question."""
        self._current_q = _gen_question(self._tier)
        return self._current_q

    def submit(self, raw: str) -> AnswerResult:
        """
        Validate a raw string answer.
        Updates score, streak, tier.
        Returns AnswerResult.
        """
        q = self._current_q
        if q is None:
            raise RuntimeError("Call next_question() before submit()")

        # Parse answer
        try:
            given = int(raw.strip())
            parse_ok = True
        except (ValueError, AttributeError):
            given    = None
            parse_ok = False

        correct = parse_ok and (given == q.answer)
        self._total += 1

        tier_up      = False
        combo_broken = 0

        if correct:
            self._correct += 1
            self._streak  += 1
            if self._streak > self._best_streak:
                self._best_streak = self._streak

            # Tier escalation
            threshold = _TIERS[self._tier].get("streak_up")
            if threshold and self._streak >= threshold and self._tier < _MAX_TIER:
                self._tier   += 1
                tier_up       = True

        else:
            combo_broken  = self._streak
            self._streak  = 0
            # Freeze timer
            self._freeze_until = time.time() + 1.5

        return AnswerResult(
            correct      = correct,
            given        = given,
            expected     = q.answer,
            question     = q,
            streak       = self._streak,
            combo_broken = combo_broken,
            tier         = self._tier,
            tier_up      = tier_up,
        )

    # ── Session summary ──────────────────────────────────────────

    def end_session(self) -> SessionSummary:
        """Finalise session, update high scores, return summary."""
        elapsed  = time.time() - self._start_time
        accuracy = (self._correct / self._total) if self._total > 0 else 0.0
        score    = self._correct

        key  = str(self._duration)
        prev = self._scores.get(key, {})
        prev_hs  = prev.get("highscore", 0)
        prev_acc = prev.get("accuracy", 0.0)

        is_new_hs = score > prev_hs
        is_better_acc = (score == prev_hs and accuracy > prev_acc)

        if is_new_hs or is_better_acc:
            self._scores[key] = {
                "highscore": score,
                "accuracy":  accuracy,
                "best_streak": max(self._best_streak, prev.get("best_streak", 0))
            }

        # ── Accumulate lifetime global stats ─────────────────────
        g = self._scores.get("global_stats", {})
        self._scores["global_stats"] = {
            "total_correct":  g.get("total_correct",  0) + self._correct,
            "total_wrong":    g.get("total_wrong",    0) + (self._total - self._correct),
            "total_playtime": g.get("total_playtime", 0.0) + elapsed,
            "total_sessions": g.get("total_sessions", 0) + 1,
        }
        
        return SessionSummary(
            duration      = self._duration,
            elapsed       = elapsed,
            total         = self._total,
            correct       = self._correct,
            wrong         = self._total - self._correct,
            accuracy      = accuracy,
            score         = score,
            best_streak   = self._best_streak,
            tier_reached  = self._tier,
            is_new_highscore = is_new_hs,
            prev_highscore   = prev_hs,
        )
    
    # ── Read-only state for UI ────────────────────────────────────

    @property
    def score(self) -> int:
        return self._correct

    @property
    def streak(self) -> int:
        return self._streak

    @property
    def tier(self) -> int:
        return self._tier

    @property
    def tier_name(self) -> str:
        return _TIERS[min(self._tier, _MAX_TIER)]["name"]

    @property
    def total(self) -> int:
        return self._total

    # ── Formatting helpers ────────────────────────────────────────

    @staticmethod
    def fmt_time(seconds: float) -> str:
        s = int(math.ceil(seconds))
        m, s = divmod(s, 60)
        return f"{m}:{s:02d}"

    @staticmethod
    def fmt_accuracy(accuracy: float) -> str:
        return f"{accuracy * 100:.1f}%"
