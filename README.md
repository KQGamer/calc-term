# calc-term
  
A **Casio fx-580VN** X-inspired calculator simulator built in Python, covering selected modes from the original calculator plus a custom Math Speed Test.

> Built over **60 days** as a personal project.  
> Designed with Vietnamese high school & university students in mind, but useful for any Python developer interested in terminal UI, numerical computing, or calculator internals.

---

## Features

| Mode | Name | Highlights |
|------|------|------------|
| 1 | Addition | Basic `+` with Ans memory |
| 2 | Subtraction | Basic `-` with Ans memory |
| 3 | Multiplication | Basic `*` with Ans memory |
| 4 | Division | Basic `/` with Ans memory |
| 5 | Power | `xⁿ` exponentiation |
| 6 | N-th Root | `ⁿ√x` root calculation |
| 7 | Percent | Percentage calculations |
| 8 | Polynomial Equation | Equation solving |
| 9 | Expression Mode | Full math expression evaluator |
| 10 | Random Integer | Random integer generator |
| 11 | Simultaneous Equation | Systems of linear equations |
| 12 | Polynomial Inequality | Inequality solving |
| 13 | Verify | Expression verification / equality check |
| 14 | Ratio | Proportion solving |
| 15 | Complex | Complex number arithmetic |
| 16 | Base-N | Binary / Octal / Decimal / Hex conversion |
| 17 | **Vector** | 2D/3D vector math, VctAns persistence |
| 18 | **Matrix** | Up to 4×4, det / inv / trn, interactive grid editor |
| 19 | **Distribution** | Normal, Binomial, Poisson — PD / CD / Inverse |
| 20 | **Math Speed Test** | Adaptive difficulty quiz with Personal Records & lifetime stats |

---

## Getting Started

### Prerequisites

- Python 3.9+
- A terminal that supports ANSI escape codes (Linux / macOS / Windows Terminal)

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/your-username/calc-term.git
cd calc-term

# 2. (Recommended) Create a virtual environment
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run
python main.py
```

---

## Dependencies

| Package | Used for |
|---------|----------|
| `numpy` | Matrix operations, linear algebra |
| `sympy` | Symbolic math, equation solving |
| `scipy` | Probability distributions (Mode 19) |
| `prompt_toolkit` | Input handling and terminal formatting |
| `readchar` | Raw keypress reading (arrow keys, Esc) |
| `colorama` | Cross-platform ANSI color support |
| `pygame` | Sound effects in Mode 20 |

---

## Mode Highlights

### Mode 18 — Matrix
- Manual tokenizer + Recursive Descent Parser (no regex)
- Interactive grid editor with arrow-key navigation and in-place editing
- Supports `det()`, `inv()` (Gauss-Jordan), `trn()`, `Abs()`, `Identity(n)`
- Full overflow protection

### Mode 19 — Distribution
- 7 distributions: Normal PD/CD, Inverse Normal, Binomial PD/CD, Poisson PD/CD
- Type expressions directly into fields: `1/sqrt(2)`, `sin(30)`
- Results rounded to 10 significant figures, saved to `Ans`

### Mode 20 — Math Speed Test
- 3-tier adaptive difficulty: Easy → Medium (10-streak) → Hard (20-streak)
- 6 durations: 15s / 30s / 60s / 120s / 300s / 600s
- Flicker-free HUD using relative cursor positioning (`\033[{n}A`)
- Personal Records table + lifetime career stats
- Escalating sound effects on wrong streak

---

## Technical Notes

- **No `input()` in game loops** — all key reading uses `readchar.readkey()` to avoid blocking the HUD thread
- **Lock discipline** — state snapshots taken inside lock, rendering happens outside
- **Persistence** — `VctAns`, `MatAns`, and speed scores survive between sessions via JSON files
- **2556 tests pass** for Mode 20 engine

---

## License

MIT License — feel free to use, modify, and share.

---

## Acknowledgements

Inspired by the real **Casio fx-580VN X** calculator, widely used in Vietnamese high schools and universities.

---

## AI Assistance

This project was built with AI assistance (Claude by Anthropic) for code generation, debugging, and documentation.  
All logic, design decisions, and architecture were directed and reviewed by the author.
