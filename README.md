# arsynth: the Arithmetic-Reasoning generator

[![CI](https://github.com/sagheerlabs/arithmetic-reasoning/actions/workflows/ci.yml/badge.svg)](https://github.com/sagheerlabs/arithmetic-reasoning/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)
[![Dataset on Hugging Face](https://img.shields.io/badge/dataset-Hugging%20Face-yellow.svg)](https://huggingface.co/datasets/SagheerLab/Arithmetic-Reasoning)

Generate verified synthetic arithmetic and grade-school math problems, each with a **pencil-and-paper reasoning
trace** (carries, borrows, long division, one operation per line) and five **measured difficulty levels**.
Pure Python 3.11 plus `pyarrow`. No GPU, no network, and no model in the generation loop: every number and every
trace line is computed by code, and every row is re-checked by an independent verifier before it is written.

This repository is the code that produced the
[SagheerLab/Arithmetic-Reasoning](https://huggingface.co/datasets/SagheerLab/Arithmetic-Reasoning) dataset
(about 10M rows). Use it to regenerate that dataset from a seed, change the mix, or add new skills.

## A generated row

```text
Question: A sports team of 3 people goes on a trip of 11 nights. They have a budget of $18000. They pay $385
per night for the hotel, $31.50 per person per day for meals during the trip, and $205 per person for travel
tickets. The nightly lodging price covers the whole group, and meals are bought for as many days as there are
nights. How much money is left from the budget?

Hotel: 11 × 385 = 4235
Meals per day for the group: 31.5 × 3 = 94.5
Meals for the trip: 94.5 × 11 = 1039.5
Travel tickets: 205 × 3 = 615
Hotel and meals: 4235 + 1039.5 = 5274.5
Total cost: 5274.5 + 615 = 5889.5
Left in the budget: 18000 - 5889.5 = 12110.5

Answer: $12110.50
```

Each row also carries `family`, `skill`, `level` (1 to 5), `num_steps`, `max_digits`, a machine-checkable `check`
expression, and `messages` / `text` fields ready for SFT or plain next-token training.

## Quickstart

```powershell
git clone https://github.com/sagheerlabs/arithmetic-reasoning
cd arithmetic-reasoning
pip install -e .            # installs pyarrow and the `arsynth-build` command

# 100,000 rows into out/demo, reproducible from the seed
python -m arsynth.build --rows 100000 --out out/demo --seed 42 --workers 4
```

Output in `out/demo/`: `parquet/` shards (`train`, `validation`, `test`), a dataset card `README.md`,
`samples.md`, and `build_report.json`. A stopped build continues with `--resume` and the same arguments. `--time-budget
SECONDS` stops cleanly with exit code 3 so a long build can run in slices.

Generate a single example in Python:

```python
from arsynth.core import Rng
from arsynth.skills import registry, generate

skill = registry()["multiplication"]
row = generate(skill, Rng(7), level=3).to_row()
print(row["instruction"])   # 93 × 504 = ?
print(row["reasoning"])     # partial products, shifts, final sum
print(row["answer"])        # 46872
```

## What it generates

55 skills in 9 families, each at the levels where it makes sense. The 10M-row release is 45% word problems and 55%
everything else.

| Family | Skills | Examples |
|---|---:|---|
| Word problems | 30 | multi-step shopping, trips, wages, sharing, ages, with 1,253 wordings; levels 4-5 add one distracting sentence |
| Arithmetic | 8 | column addition and subtraction, long multiplication and division, order of operations, powers and roots |
| Fractions | 4 | simplify, add and subtract, multiply and divide, fraction of a quantity |
| Percent and ratio | 3 | percent of, percent change, ratios |
| Number theory | 3 | GCD and LCM, prime factorization, rounding |
| Algebra | 3 | linear equations, 2x2 systems, substitution |
| Measurement | 2 | unit conversion, clock time |
| Sequences, statistics | 2 | arithmetic and geometric sequences, mean/median/mode/range |

Difficulty is a contract. Every row must meet its level's floor (minimum checkable steps and digit size,
`arsynth.core.BANDS`), and each skill raises operand size, number type (negatives, decimals, fractions) and step
count with level.

## How correctness is enforced

```
skills (code computes all math) ─► verify_row ─► dedup by math key ─► hash split ─► shuffled parquet shards
                                      │                                  │
                                      └─ re-evaluates every =, <, >, ≤, ≥ ┘
 tools/check_dataset.py   audit a finished build from parquet alone
 tools/oracle.py          second answer key: solves each question from its text, shares no math with the generators
 tools/mutation_test.py   plants errors and measures how many the verifier and oracle catch
```

- **Working is checked.** `arsynth/verify.py` evaluates every relation in every trace line with exact `Fraction`
  arithmetic (floats are rejected outright). Carry, borrow and remainder lines are checked. Rows that fail are dropped
  and counted, and the release had zero failures.
- **Answers fit questions.** `tools/oracle.py` recomputes each answer from the question text with separately written
  formulas.
- **No duplicates or leakage.** Dedup is by math key, and the split is a hash of that key, so the same problem can
  never land in two splits.
- **Honest about limits.** Label text that only restates numbers is not checked, and the oracle cannot catch a word-problem
  template whose English is ambiguous. English quality is sampled with an LLM, which is evidence rather than proof.

Run the checks on a build:

```powershell
python tools/check_dataset.py out/demo --workers 4    # re-verify every row, look for duplicates and leaks
python tools/oracle.py out/demo --workers 4           # re-derive every answer from the question text
python -m arsynth.card out/demo                       # rewrite the card with those results
```

## Layout

| Path | What |
|---|---|
| `arsynth/core.py` | `Example` row, exact number formatting, levels and level floors |
| `arsynth/scratch.py` | column add/sub, long multiplication/division, Euclid, fraction simplification traces |
| `arsynth/skills/` | one module per family; each skill is `generate(rng, level) -> Example` |
| `arsynth/words/` | word-problem computation schemas, entity pools, renderer and validator |
| `arsynth/words/templates/` | LLM-drafted wording (`llm.json`) and wordings a review removed (`rejected.txt`) |
| `arsynth/verify.py` | the verifier |
| `arsynth/build.py` | planning, parallel generation, dedup, splits, resumable parquet build |
| `arsynth/card.py` | dataset card and samples, every number measured from the build report |
| `tools/` | audit, oracle, mutation test, and the LLM-assisted template and wording checks |
| `tests/` | pytest suite |
| `docs/architecture.md` | how the pieces fit, and why |

## Extending it

**Add a skill.** Write `gen(rng, level) -> Example` in a skill module. Put every arithmetic step on its own line in
`expr = value` form (no `=` in prose), give a `check` expression that references the answer, register it in that
module's `SKILLS`, and add its solver to `tools/oracle.py`. The tests pick it up automatically. See
[CONTRIBUTING.md](CONTRIBUTING.md).

**Regenerate word-problem templates.** Wording is drafted by an LLM that sees only a schema description and
placeholder names, never numbers or answers, and the output is validated structurally and judged by further calls.
This is the only part that needs a network and an API key, and it is optional because the finished templates are in
the repo. Keys are read from the environment and must never be committed:

```powershell
$env:OPENCODE_API_KEY = "..."
python tools/make_templates.py --per-schema 40
```

`OPENCODE_ENDPOINT` and `OPENCODE_MODEL` override the defaults in `tools/make_templates.py`. The same variable is
used by `tools/llm_check.py` and `tools/llm_review_traces.py`. See [docs/architecture.md](docs/architecture.md) for
the wording workflow.

## Development

```powershell
pip install -e ".[dev]"
python -m pytest                      # a few minutes; set ARSYNTH_TEST_N=50 for a quick run
python -m ruff check .
```

## Citation

If you use the generator or the dataset, cite it. GitHub's "Cite this repository" button reads
[CITATION.cff](CITATION.cff).

```bibtex
@software{sagheerlabs_arsynth_2026,
  title  = {arsynth: generator for the Arithmetic-Reasoning dataset},
  author = {{Sagheer Labs}},
  year   = {2026},
  url    = {https://github.com/sagheerlabs/arithmetic-reasoning}
}
```

## License

Apache-2.0. See [LICENSE](LICENSE).
