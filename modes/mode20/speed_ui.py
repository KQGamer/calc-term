# speed_ui.py
# ------------
# Mode 20 — Math Speed Test (Casio fx-580VN X simulator)
#
# UI flow:
#   speed_test_mode()
#     └─ show_main_menu()          ← pick duration / view records
#         └─ run_game()            ← countdown + question loop
#             └─ show_summary()    ← end-screen with stats
#
# SFX system (winsound on Windows / print-fallback on others):
#   Correct  → short cheerful beep
#   Wrong    → "FAHH" escalating with consecutive wrong streak
#
# Color system (colorama):
#   Normal   → white
#   Streak 3+→ yellow
#   Streak 5+→ cyan
#   Tier-up  → magenta flash
#   Wrong    → red flash
#   Time < 10s → red countdown

import os
import sys
import time
import threading
from pathlib import Path

# ── Optional deps (graceful fallback) ────────────────────────────
try:
    import colorama
    colorama.init(autoreset=True)
    from colorama import Fore, Style
    _COLOR = True
except ImportError:
    _COLOR = False
    class Fore:
        RED = YELLOW = CYAN = MAGENTA = GREEN = WHITE = RESET = ""
    class Style:
        BRIGHT = RESET_ALL = ""

try:
    import winsound as _ws
    _WINSOUND = True
except ImportError:
    _WINSOUND = False

from .speed_engine import SpeedEngine, SessionSummary, _TIERS, _MAX_TIER

# ================================================================
# PATHS
# ================================================================

_SCORES_FILE = Path(__file__).parent / "speed_scores.json"

# ================================================================
# SFX
# ================================================================
# Priority: pygame.mixer (MP3 files) → winsound beep → silent
#
# MP3 files expected in the same directory as this script:
#   correct.mp3
#   Fahhh 1.mp3  …  Fahhh 7.mp3
#
# Wrong-answer escalation: wrong_streak maps to Fahhh_N.mp3
#   streak 0      → Fahhh 1.mp3   (first wrong)
#   streak 1      → Fahhh 2.mp3
#   streak 2      → Fahhh 3.mp3
#   streak 3      → Fahhh 4.mp3
#   streak 4      → Fahhh 5.mp3
#   streak 5      → Fahhh 6.mp3
#   streak 6+     → Fahhh 7.mp3   (max rage, loops on 6+)

_SFX_DIR = Path(__file__).parent / "assets"

# ── pygame mixer init ────────────────────────────────────────────
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "hide"
try:
    import pygame as _pg
    _pg.mixer.init()
    _PYGAME = True
except Exception:
    _PYGAME = False

# Label table for HUD display (independent of audio backend)
_WRONG_LABELS = [
    "",                                        # empty
    "Incorrect.",                              # streak 0
    "LOGIC ERROR! Check again.",               # streak 1
    "FAHHH! Stay sharp.",                      # streak 2
    "CALCULATION FAILED!",                     # streak 3
    "INPUT MISMATCH! Re-evaluate.",            # streak 4
    "SYSTEM OVERLOAD! Focus deep.",            # streak 5
    "!!! CRITICAL FAILURE: SYSTEM HALTED !!!", # streak 6+
]


def _wrong_label(wrong_streak: int) -> str:
    idx = min(wrong_streak, len(_WRONG_LABELS) - 1)
    return _WRONG_LABELS[idx]


def _pick_wrong_sfx(wrong_streak: int) -> tuple[int, int, str]:
    """
    Legacy signature kept for HUD compatibility.
    Returns (freq, duration_ms, label) — freq/dur only used by winsound fallback.
    """
    label = _wrong_label(wrong_streak)
    # Winsound fallback params: pitch drops, duration grows with streak
    freqs = [400, 370, 340, 310, 280, 250, 220]
    durs  = [200, 300, 420, 560, 680, 800, 1000]
    idx   = min(wrong_streak, len(freqs) - 1)
    return freqs[idx], durs[idx], label


def _play_mp3(path: Path) -> None:
    """Play an MP3 file non-blocking via pygame. Silently skips if unavailable."""
    if not _PYGAME:
        return
    if not path.exists():
        return
    try:
        sound = _pg.mixer.Sound(str(path))
        sound.play()
    except Exception:
        pass


def _sfx_correct() -> None:
    mp3 = _SFX_DIR / "correct.mp3"
    if _PYGAME and mp3.exists():
        threading.Thread(target=_play_mp3, args=(mp3,), daemon=True).start()
    elif _WINSOUND:
        threading.Thread(
            target=lambda: _ws.Beep(880, 120), daemon=True
        ).start()


def _sfx_wrong(wrong_streak: int) -> None:
    # Fahhh_1 … Fahhh_7; streak 6+ stays at level 7
    level = min(wrong_streak, 7)   # 1-indexed, capped at 7
    mp3   = _SFX_DIR / f"Fahhh {level}.mp3"
    if _PYGAME and mp3.exists():
        threading.Thread(target=_play_mp3, args=(mp3,), daemon=True).start()
    elif _WINSOUND:
        freq, dur, _ = _pick_wrong_sfx(wrong_streak)
        threading.Thread(
            target=lambda: _ws.Beep(freq, dur), daemon=True
        ).start()

# ================================================================
# UTILITIES
# ================================================================

def clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _color(text: str, *codes) -> str:
    if not _COLOR:
        return text
    return "".join(codes) + text + Style.RESET_ALL


def _streak_color(streak: int) -> str:
    """Return colorama code for current streak level."""
    if streak >= 5:
        return Fore.CYAN + Style.BRIGHT
    if streak >= 3:
        return Fore.YELLOW + Style.BRIGHT
    return Fore.WHITE


def _tier_color(tier: int) -> str:
    colors = [Fore.WHITE, Fore.YELLOW + Style.BRIGHT, Fore.RED + Style.BRIGHT]
    return colors[min(tier, len(colors) - 1)]

def hide_cursor(): sys.stdout.write("\033[?25l"); sys.stdout.flush()
def show_cursor(): sys.stdout.write("\033[?25h"); sys.stdout.flush()


# ================================================================
# ENCOURAGE / TAUNT MESSAGES
# ================================================================

_CORRECT_MSG = [
    "Nice!", "Great!", "Correct!", "Nailed it!", "Boom!",
    "Easy!", "Keep going!", "On fire!", "Yes!", "Perfect!", "Excellent!"
]

_STREAK_MSG = {
    3:  "🔥 3 in a row!",
    5:  "⚡ 5-streak! You're cooking!",
    8:  "🚀 8-streak! Unstoppable!",
    10: "💥 10-STREAK! GOAT MODE!",
    20: "🔥 20-STREAK! YOU ARE ON FIRE!",
    30: "🌀 30-STREAK! TRANSCENDENT CALCULATOR!",
    40: "🧬 40-STREAK! MATHEMATICAL GENETIC!",
    50: "🪐 50-STREAK! MASTER OF LOGIC AND TIME!",
    75: "🌌 75-STREAK! QUANTUM SUPREMACY!",
    100: "🏆 100-STREAK! YOU ARE THE MACHINE ITSELF!"
}

_WRONG_MSG = [
    "Incorrect.",
    "LOGIC ERROR! Check again.",
    "FAHHH! Stay sharp.",
    "CALCULATION FAILED!",
    "INPUT MISMATCH! Re-evaluate.",
    "SYSTEM OVERLOAD! Focus deep.",
    "!!! CRITICAL FAILURE: SYSTEM HALTED !!!"
]

import random as _rnd


def _correct_msg(streak: int) -> str:
    base = _rnd.choice(_CORRECT_MSG)
    extra = _STREAK_MSG.get(streak, "")
    return f"{base}  {extra}".strip()


def _wrong_msg(wrong_streak: int) -> str:
    idx = min(wrong_streak // 2, len(_WRONG_MSG) - 1)
    return _WRONG_MSG[idx]


# ================================================================
# HUD (in-game display)
# ================================================================
#
# Root cause of dupe-row bug: input() echoes keystrokes to stdout.
# When HUD thread does \033[{n}A to move up and overwrite, the echoed
# text counted as extra lines → cursor landed wrong → dupe status rows.
#
# Fix: use readchar for char-by-char input with NO terminal echo.
# state.buf holds what user typed; HUD draws it in the >> line.
# No echo ever hits stdout → \033[{n}A always moves exactly right.
#
# Esc: readchar delivers \x1b immediately → state.quit = True → exit.

import readchar as _rc

_HUD_LINE_COUNT = 10   # must equal len(lines) returned by _build_hud_frame
_hud_first_draw = True


def _build_hud_frame(
    engine:       SpeedEngine,
    question:     str,
    buf:          str,
    feedback:     str,
    feedback_ok:  bool,
    wrong_streak: int,
) -> list[str]:
    """Build HUD as exactly _HUD_LINE_COUNT strings. No I/O."""
    time_left = engine.time_remaining()
    score     = engine.score
    streak    = engine.streak
    tier      = engine.tier
    total     = engine.total

    time_str = SpeedEngine.fmt_time(time_left)
    if time_left <= 10:
        time_display = _color(f"\u23f1  {time_str}", Fore.RED, Style.BRIGHT)
    else:
        time_display = _color(f"\u23f1  {time_str}", Fore.CYAN)

    tier_str   = _color(f"[{_TIERS[min(tier, _MAX_TIER)]['name']}]", _tier_color(tier))
    score_str  = _color(f"Score: {score}", Fore.GREEN + Style.BRIGHT)
    streak_str = (
        _color(f"Streak: {streak}\U0001f525", _streak_color(streak))
        if streak >= 3 else f"Streak: {streak}"
    )
    acc     = (score / total * 100) if total else 0.0
    acc_str = f"Acc: {acc:.0f}%"

    if feedback:
        if feedback_ok:
            feedback_line = _color(f"  \u2713  {feedback}", Fore.GREEN + Style.BRIGHT)
        else:
            _, _, sfx_label = _pick_wrong_sfx(wrong_streak)
            feedback_line = _color(
                f"  \u2717  {sfx_label}  {feedback}", Fore.RED, Style.BRIGHT
            )
    else:
        feedback_line = ""

    q_color = _streak_color(streak)

    # Exactly _HUD_LINE_COUNT = 10 lines
    return [
        f"  {time_display}    {score_str}    {streak_str}    {acc_str}    {tier_str}",
        "\u2500" * 52,
        "",
        _color(f"  {question}", q_color),
        "",
        f"  >> {buf}█",
        "",
        feedback_line,
        "",
        _color("  [Enter: Submit]  [Esc: Quit]", Fore.WHITE),
    ]


def _render_hud(lines: list[str]) -> None:
    """Flicker-free write. First call: print normally. After: cursor-up + overwrite."""
    global _hud_first_draw

    if _hud_first_draw:
        sys.stdout.write("\n".join(lines) + "\n")
        sys.stdout.flush()
        _hud_first_draw = False
    else:
        out = f"\033[{_HUD_LINE_COUNT}A"
        for line in lines:
            out += "\r\033[K" + line + "\n"
        sys.stdout.write(out)
        sys.stdout.flush()


# ================================================================
# GAME LOOP
# ================================================================

class _GameState:
    """Shared display state between HUD thread and input thread."""
    def __init__(self):
        self.lock         = threading.Lock()
        self.question     = ""
        self.buf          = ""
        self.feedback     = ""
        self.feedback_ok  = True
        self.wrong_streak = 0
        self.done         = False
        self.quit         = False


def _hud_thread(engine: SpeedEngine, state: _GameState) -> None:
    """Snapshot state under lock, render outside lock every 0.1s."""
    while True:
        with state.lock:
            if state.done:
                break
            question     = state.question
            buf          = state.buf
            feedback     = state.feedback
            feedback_ok  = state.feedback_ok
            wrong_streak = state.wrong_streak

        lines = _build_hud_frame(engine, question, buf, feedback,
                                 feedback_ok, wrong_streak)
        _render_hud(lines)
        time.sleep(0.1)


def run_game(duration: int) -> SessionSummary:
    """Main game loop — readchar input, no echo, live HUD."""
    global _hud_first_draw

    engine = SpeedEngine(_SCORES_FILE)

    for i in (3, 2, 1):
        clear()
        hide_cursor()
        print()
        print(_color(f"  Starting in {i}...", Fore.YELLOW + Style.BRIGHT))
        time.sleep(0.8)

    clear()
    _hud_first_draw = True
    hide_cursor()
    engine.new_session(duration)

    q            = engine.next_question()
    wrong_streak = 0

    state          = _GameState()
    state.question = q.text

    hud = threading.Thread(target=_hud_thread, args=(engine, state), daemon=True)
    hud.start()

    try:
        while not engine.time_up() and not state.quit:
            # readchar in a daemon thread so we can check time_up
            key_box   = [None]
            key_ready = threading.Event()

            def _read_one():
                try:
                    key_box[0] = _rc.readkey()
                except Exception:
                    key_box[0] = None
                key_ready.set()

            threading.Thread(target=_read_one, daemon=True).start()

            while not key_ready.is_set():
                if engine.time_up():
                    break
                time.sleep(0.02)

            if engine.time_up():
                break

            key = key_box[0]
            if key is None:
                continue

            # ── Esc → quit ────────────────────────────────────────
            if key == getattr(_rc.key, "ESCAPE", "\x1b"):
                with state.lock:
                    state.quit = True
                break

            # ── Backspace ─────────────────────────────────────────
            if key in (_rc.key.BACKSPACE, "\x08", "\x7f"):
                with state.lock:
                    state.buf = state.buf[:-1]
                continue

            # ── Enter → submit ────────────────────────────────────
            if key == _rc.key.ENTER:
                with state.lock:
                    answer    = state.buf
                    state.buf = ""

                if not answer.strip():
                    continue

                result = engine.submit(answer)

                if result.correct:
                    wrong_streak = 0
                    feedback     = _correct_msg(result.streak)
                    _sfx_correct()

                    if result.tier_up:
                        feedback = _color(
                            f"\U0001f3af LEVEL UP \u2192 {_TIERS[result.tier]['name']}!",
                            Fore.MAGENTA, Style.BRIGHT,
                        )

                    with state.lock:
                        state.question     = q.text
                        state.buf          = ""
                        state.feedback     = feedback
                        state.feedback_ok  = True
                        state.wrong_streak = 0

                    time.sleep(0.5)

                    q = engine.next_question()
                    with state.lock:
                        state.question = q.text
                        state.feedback = ""

                else:
                    wrong_streak += 1
                    feedback      = f"It's {result.expected}!"
                    _sfx_wrong(wrong_streak)

                    with state.lock:
                        state.question     = q.text
                        state.buf          = answer
                        state.feedback     = feedback
                        state.feedback_ok  = False
                        state.wrong_streak = wrong_streak

                    while engine.is_frozen() and not engine.time_up():
                        time.sleep(0.05)

                    q = engine.next_question()
                    with state.lock:
                        state.question = q.text
                        state.buf      = ""
                        state.feedback = ""
                continue

            # ── Printable → append to buf ─────────────────────────
            if key.isprintable() and len(key) == 1:
                with state.lock:
                    state.buf += key

    finally:
        with state.lock:
            state.done = True
        hud.join(timeout=0.5)
        show_cursor()

    summary = engine.end_session()
    engine.save_scores()
    return summary
# ================================================================
# SUMMARY SCREEN
# ================================================================

def show_summary(summary: SessionSummary, engine: SpeedEngine) -> None:
    clear()
    dur_str = SpeedEngine.fmt_time(summary.duration)
    acc_str = SpeedEngine.fmt_accuracy(summary.accuracy)

    print()
    print(_color("  ╔══════════════════════════════════════╗", Fore.CYAN))
    print(_color("  ║              GAME OVER               ║", Fore.CYAN))
    print(_color("  ╚══════════════════════════════════════╝", Fore.CYAN))
    print()
    print(f"  Time limit  : {dur_str}")
    print(f"  Questions   : {summary.total}")
    print(f"  Correct     : {_color(str(summary.correct), Fore.GREEN + Style.BRIGHT)}")
    print(f"  Wrong       : {_color(str(summary.wrong), Fore.RED + Style.BRIGHT)}")
    print(f"  Accuracy    : {_color(acc_str, Fore.YELLOW + Style.BRIGHT)}")
    print(f"  Best streak : {summary.best_streak}")
    print(f"  Tier reached: {_TIERS[min(summary.tier_reached,_MAX_TIER)]['name']}")
    print()

    # High score
    if summary.is_new_highscore:
        print(_color(
            f"  🏆 NEW HIGH SCORE!  {summary.score}  (prev: {summary.prev_highscore})",
            Fore.MAGENTA, Style.BRIGHT,
        ))
    else:
        print(f"  High score  : {engine.get_highscore(summary.duration)}")

    print(f"  Score       : {_color(str(summary.score), Fore.GREEN + Style.BRIGHT)}")
    print()

    # Leaderboard for this duration
    input(_color("  Press Enter to continue...", Fore.WHITE))


def _fmt_playtime(seconds: float) -> str:
    """Format total playtime as Hh Mm Ss."""
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, s   = divmod(rem, 60)
    if h > 0:
        return f"{h}h {m:02d}m {s:02d}s"
    if m > 0:
        return f"{m}m {s:02d}s"
    return f"{s}s"


def _print_leaderboard(engine: SpeedEngine) -> None:
    """Print personal records table + lifetime effort section."""
    engine.reload_scores()
    durations = [15, 30, 60, 120, 300, 600]

    # ── Collect rows ─────────────────────────────────────────────
    # avg_speed = duration / highscore  (seconds per question)
    rows = []
    for d in durations:
        hs  = engine.get_highscore(d)
        acc = engine.get_best_accuracy(d)
        rec = engine._scores.get(str(d), {})
        bs  = rec.get("best_streak", 0)
        dur = SpeedEngine.fmt_time(d)
        if hs > 0:
            avg = d / hs
            avg_str = f"{avg:.2f}s"
        else:
            avg_str = "--"
        rows.append((dur, hs, acc, bs, avg_str))

    # ── Header ───────────────────────────────────────────────────
    W = 63
    bar   = "─" * W
    sep   = "─" * W
    print(_color(f"  ─── PERSONAL RECORDS {bar[21:]}", Fore.CYAN))
    print()
    header = (
        f"  {'TIME':>5}  │ {'SCORE':>5} │ {'ACCURACY':>8} │"
        f" {'B.STREAK':>8} │ {'AVG/Q':>7}"
    )
    print(_color(header, Fore.WHITE + Style.BRIGHT))
    print(f"  {'─'*5}──┼─{'─'*5}─┼─{'─'*8}─┼─{'─'*8}─┼─{'─'*7}")

    for dur, hs, acc, bs, avg in rows:
        if hs > 0:
            acc_str = SpeedEngine.fmt_accuracy(acc)
            line = (
                f"  {dur:>5}  │ {hs:>5} │ {acc_str:>8} │"
                f" {bs:>8} │ {avg:>7}"
            )
            print(line)
        else:
            print(f"  {dur:>5}  │  {'--':>4} │ {'--':>8} │ {'--':>8} │ {'--':>7}")

    print(f"  {'─'*5}──┴─{'─'*5}─┴─{'─'*8}─┴─{'─'*8}─┴─{'─'*7}")

    # ── Lifetime effort ──────────────────────────────────────────
    g          = engine.get_global_stats()
    tc         = g["total_correct"]
    tw         = g["total_wrong"]
    tt         = g["total_playtime"]
    ts         = g["total_sessions"]
    total_q    = tc + tw
    career_acc = (tc / total_q * 100) if total_q > 0 else 0.0

    print(_color("  [ LIFETIME EFFORT ]", Fore.YELLOW + Style.BRIGHT))
    lw = 18   # label column width
    print(f"  > {'Total Playtime':{lw}}: {_color(_fmt_playtime(tt), Fore.CYAN)}")
    print(f"  > {'Sessions Played':{lw}}: {ts}")
    print(f"  > {'Total Solved':{lw}}: {_color(f'{total_q:,} questions', Fore.GREEN + Style.BRIGHT)}")
    print(f"  > {'Total Correct':{lw}}: {_color(str(tc), Fore.GREEN + Style.BRIGHT)}")
    print(f"  > {'Total Wrong':{lw}}: {_color(str(tw), Fore.RED + Style.BRIGHT)}")
    print(f"  > {'Career Accuracy':{lw}}: {_color(f'{career_acc:.1f}%', Fore.YELLOW + Style.BRIGHT)}")
    print(f"  {'─'*W}")


# ================================================================
# MAIN MENU
# ================================================================

def show_main_menu(engine: SpeedEngine) -> None:
    clear()
    print(_color("  ╔══════════════════════════════════════╗", Fore.CYAN))
    print(_color("  ║           MATH SPEED TEST            ║", Fore.CYAN))
    print(_color("  ╚══════════════════════════════════════╝", Fore.CYAN))
    print()
    print("  Choose time limit:")
    print("    1. 15 seconds           4. 120 seconds")
    print("    2. 30 seconds           5. 300 seconds")
    print("    3. 60 seconds           6. 600 seconds")
    print()
    print("  --- OPTIONS ---")
    print("    ~ : Instructions")
    print("    R : Records")
    print("    0 : Exit")
    print()


def show_instruction() -> None:
    clear()
    print("--- INSTRUCTIONS ---")
    print()
    print("1. Pick a time limit:")
    print("   15s / 30s / 60s / 120s / 300s/ 600s")
    print()
    print("2. Answer as many math questions as you can before time runs out.")
    print("   All 4 operations mixed: +  −  ×  ÷")
    print("   Division always gives clean integer results.")
    print("   Type your answer and press Enter to submit.")
    print("   Press Backspace to correct a typo.")
    print("   Press Esc to quit early.")
    print()
    print("3. Scoring:")
    print("   • Correct answer  → +1 point, next question immediately")
    print("   • Wrong answer    → freeze 1.5s, correct answer shown, then continue")
    print()
    print("4. Difficulty scales automatically:")
    print("   Easy   (add/sub: 2–30,  mul/div: 2–9 )  →  10 correct → Medium")
    print("   Medium (add/sub: 5–60,  mul/div: 2–20)  →  20 correct → Hard")
    print("   Hard   (add/sub: 10–100, mul/div: 2–30) →  maximum")
    print()
    print("5. Personal Records saved per time limit:")
    print("   SCORE  |  ACCURACY  |  BEST STREAK  |  AVG TIME/QUESTION")
    print()
    print("6. Lifetime Stats tracked across all sessions:")
    print("   Total questions solved, career accuracy, total playtime.")
    print()
    print("Type '0' to close.")


# ================================================================
# ENTRY POINT
# ================================================================

_DURATION_MAP = {
    "1": 15,
    "2": 30,
    "3": 60,
    "4": 120,
    "5": 300,
    "6": 600
}


def speed_test_mode() -> None:
    """Entry point for Mode 20. Called by menu.py."""
    engine = SpeedEngine(_SCORES_FILE)

    while True:
        engine.reload_scores()
        show_main_menu(engine)
        cmd = input("  >> ").strip().upper()

        if cmd == "0":
            clear()
            return

        if cmd == "~":
            while True:
                clear()
                show_instruction()
                if input().strip() == "0":
                    break
            continue

        if cmd == "R":
            clear()
            _print_leaderboard(engine)
            input("  Press Enter to exit Record...")
            continue

        if cmd not in _DURATION_MAP:
            continue

        duration = _DURATION_MAP[cmd]
        summary  = run_game(duration)
        show_summary(summary, engine)

        engine = SpeedEngine(_SCORES_FILE)
