"""Write README.md (dataset card) and samples.md from the build report. Every number here is measured.

    python -m arsynth.card build/v2     # rewrite the card after the audit and oracle runs, to include their results

Layout, in the order a reader wants it: what it is -> a look at real rows -> what is inside -> how to use it ->
why to trust it -> limitations. The card was laid out after reading well-liked dataset cards (GSM8K, MetaMathQA,
OpenMathInstruct-2, OpenR1-Math, Orca-Math, DeepMind Mathematics, FineWeb, Cosmopedia): a banner and one-line
summary, a load snippet near the top, concrete examples before any statistics, then fields, creation, limits.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

from .core import LEVELS
from .words.render import load_templates

REPO = "SagheerLab/Arithmetic-Reasoning"
BANNER = f"https://huggingface.co/datasets/{REPO}/resolve/main/banner.jpg"


def _fmt_n(n: float) -> str:
    return f"{int(n):,}"


def _human(n: float) -> str:
    for lim, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= lim:
            return f"{n / lim:.2f}".rstrip("0").rstrip(".") + suf
    return str(int(n))


def _size_category(n: int) -> str:
    for lim, name in [(1e3, "n<1K"), (1e4, "1K<n<10K"), (1e5, "10K<n<100K"), (1e6, "100K<n<1M"), (1e7, "1M<n<10M"),
                      (1e8, "10M<n<100M")]:
        if n < lim:
            return name
    return "100M<n<1B"


def _bar(share: float, top: float, width: int = 18) -> str:
    """Text bar, scaled so the largest row in a table fills it."""
    full = round(width * share / top) if top else 0
    return "█" * full + "░" * (width - full)


def _cell(text: str) -> str:
    """Make arbitrary text safe inside one markdown table cell (no pipes, no stray emphasis, no maths mode)."""
    for a, b in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ("|", "\\|"), ("$", "\\$"), ("*", "\\*"),
                 ("_", "\\_"), ("`", "\\`"), ("[", "\\["), ("]", "\\]")):
        text = text.replace(a, b)
    return " ".join(text.split())


def _pick_examples(samples: list[dict]) -> list[dict]:
    """A varied set for the preview: per level one pure-maths and one word problem, short ones first, and a skill is
    never shown twice so the preview shows range instead of the same template again."""
    out, seen = [], set()
    for lvl in range(1, 6):
        for want_word in (False, True):
            cands = [s for s in samples if s["level"] == lvl and (s["family"] == "word_problems") == want_word
                     and s["skill"] not in seen]
            cands.sort(key=lambda s: (len(s["reasoning"]), s["skill"], s["template_id"]))
            if cands:
                pick = cands[min(len(cands) - 1, len(cands) // 4)]
                seen.add(pick["skill"])
                out.append(pick)
    return out


def write_card(out: Path, report: dict, samples: list[dict]) -> None:
    cells = report["cells"]
    total = report["total_rows"]
    splits = report["rows"]
    by_level = defaultdict(lambda: {"rows": 0, "steps": 0.0, "digits": 0.0, "chars": 0.0})
    by_family = defaultdict(lambda: {"rows": 0, "skills": set(), "levels": set(), "steps": 0.0})
    by_skill = defaultdict(lambda: {"rows": 0, "levels": {}, "family": ""})
    templates = sum(map(len, load_templates().values()))
    for c in cells:
        n = c["rows"]
        L = by_level[c["level"]]
        L["rows"] += n
        L["steps"] += c["mean_steps"] * n
        L["digits"] += c["mean_digits"] * n
        L["chars"] += c["mean_chars"] * n
        fam = by_family[c["family"]]
        fam["rows"] += n
        fam["skills"].add(c["skill"])
        fam["levels"].add(c["level"])
        fam["steps"] += c["mean_steps"] * n
        sk = by_skill[c["skill"]]
        sk["rows"] += n
        sk["levels"][c["level"]] = (n, c["mean_steps"])
        sk["family"] = c["family"]

    def pretty(name: str) -> str:
        return name.replace("_", " ")

    # ------------------------------------------------------------------ tables
    top_lv = max((v["rows"] for v in by_level.values()), default=1) / total
    lv_rows = "\n".join(
        f"| **{l}** | {pretty(LEVELS[l])} | {_fmt_n(v['rows'])} | `{_bar(v['rows'] / total, top_lv, 16)}` "
        f"{v['rows'] / total:.1%} | {v['steps'] / max(1, v['rows']):.1f} | {v['digits'] / max(1, v['rows']):.1f} | "
        f"{v['chars'] / max(1, v['rows']):.0f} |"
        for l, v in sorted(by_level.items()))
    top_fam = max((v["rows"] for v in by_family.values()), default=1) / total
    fam_rows = "\n".join(
        f"| **{pretty(f)}** | {_fmt_n(v['rows'])} | `{_bar(v['rows'] / total, top_fam, 16)}` {v['rows'] / total:.1%} | "
        f"{len(v['skills'])} | {min(v['levels'])}–{max(v['levels'])} | {v['steps'] / max(1, v['rows']):.1f} |"
        for f, v in sorted(by_family.items(), key=lambda kv: -kv[1]["rows"]))
    skill_rows = "\n".join(
        f"| `{s}` | {pretty(v['family'])} | {_fmt_n(v['rows'])} | "
        + " · ".join(f"L{l} {v['levels'][l][1]:.1f}" for l in sorted(v["levels"])) + " |"
        for s, v in sorted(by_skill.items(), key=lambda kv: (kv[1]["family"], kv[0])))

    # ------------------------------------------------------------------ preview
    ex = _pick_examples(samples)
    preview_rows = "\n".join(
        f"| L{s['level']} | `{s['skill']}` | {_cell(s['instruction'])} | **{_cell(s['answer'])}** |"
        for s in ex)

    def trace(s: dict) -> str:
        return f"```text\n{s['instruction']}\n\n{s['reasoning']}\n\nAnswer: {s['answer']}\n```"

    shown_open = [s for s in ex if s["level"] in (2, 3)][:2]
    rest = [s for s in ex if s not in shown_open]
    open_md = "\n\n".join(f"**Level {s['level']} · {pretty(s['difficulty'])} · `{s['skill']}`**\n\n{trace(s)}"
                          for s in shown_open)
    more_md = "\n\n".join(
        f"<details>\n<summary><b>Level {s['level']}</b> · <code>{s['skill']}</code> · "
        f"{s['num_steps']} step{'' if s['num_steps'] == 1 else 's'}</summary>\n\n{trace(s)}\n\n</details>" for s in rest)

    # ------------------------------------------------------------------ evidence from the later audit / oracle runs
    def read(name):
        path = out / name / "report.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    audit, oracle = read("audit"), read("oracle")
    later = []
    if audit:
        later.append(f"| Re-checked from the released files | {audit['verified']:,} rows re-verified, {audit['failures']} failures, "
                     f"{audit['duplicate_ids']} duplicate ids, {audit['leaks']} train/test leaks |")
    if oracle:
        later.append(f"| Answers re-derived from the question text | {oracle['rows']:,} rows by a second solver, "
                     f"{oracle['disagreements']} disagreements |")
    later_rows = "".join("\n" + r for r in later)

    n_skills, n_fam = len(by_skill), len(by_family)
    card = f"""---
license: apache-2.0
task_categories:
- text-generation
- question-answering
language:
- en
pretty_name: Arithmetic-Reasoning
size_categories:
- {_size_category(total)}
tags:
- math
- arithmetic
- reasoning
- chain-of-thought
- synthetic
- verified
- curriculum
- small-lm
configs:
- config_name: default
  data_files:
  - split: train
    path: parquet/train-*.parquet
  - split: validation
    path: parquet/validation-*.parquet
  - split: test
    path: parquet/test-*.parquet
---

<div align="center">

<img src="{BANNER}" alt="Arithmetic-Reasoning" width="100%">

### Verified, step-by-step arithmetic reasoning for small language models

| **{_human(total)}** | **{n_skills}** | **5** | **{report['verify_failures']}** |
|:---:|:---:|:---:|:---:|
| rows | skills in {n_fam} families | measured difficulty levels | rows that failed verification |

[**Preview**](#preview) · [What's inside](#whats-inside) · [Use it](#use-it) · [Why trust it](#why-you-can-trust-it) ·
[How it's built](#how-its-built) · [Limitations](#limitations) · [Changes from v1](#changes-from-v1)

</div>

## Overview

**Arithmetic-Reasoning** is a synthetic dataset of arithmetic and grade-school math questions, each with a
**pencil-and-paper reasoning trace** (carries, borrows, long division, one operation per line) and a final answer.
It is built for training and evaluating small language models (about 10M to 1B parameters), where clean, consistent
traces matter more than raw scale.

- **Worked, not just answered.** Every row shows the method a person would use on paper.
- **Difficulty you can measure.** Five levels, each with a minimum step count and digit size that every row has to
  meet. The statistics below are computed from the released files, not asserted.
- **Verified row by row.** A separate program re-checked every row before it was written, and a second solver
  re-derives answers from the question text. See [Why you can trust it](#why-you-can-trust-it).
- **Chat and pretraining formats included.** `messages` for SFT, `text` for plain next-token training.

```python
from datasets import load_dataset

ds = load_dataset("{REPO}")
print(ds["train"][0]["text"])
```

## Preview

A sample from the dataset, one pure-maths and one word problem at each difficulty level. Open any row's full
worked solution below the table. Word problems at levels 4 and 5 contain one irrelevant sentence with a number
(such as "It took 62 minutes to get there") on purpose, so a model has to pick out what matters.

| Level | Skill | Question | Answer |
|:--|:--|:--|--:|
{preview_rows}

### Worked solutions

{open_md}

{more_md}

More examples for every skill and level: [`samples.md`](samples.md). To browse real rows interactively, use the
**Data Studio** tab above.

## What's inside

| | |
|:--|:--|
| **Rows** | {_fmt_n(total)}: train {_fmt_n(splits['train'])} · validation {_fmt_n(splits['validation'])} · test {_fmt_n(splits['test'])} |
| **Skills** | {n_skills} skills in {n_fam} families |
| **Word-problem wordings** | {templates:,} templates over 30 problem types |
| **Languages** | English |
| **License** | Apache-2.0 |

### Difficulty levels

A level is a contract, not a label. Every row must meet its level's floor (minimum checkable steps and digits), and
each skill raises operand size, number type (negatives, decimals, fractions) and step count with level.

| Level | Name | Rows | Share | Mean steps | Mean max digits | Mean trace chars |
|:--|:--|--:|:--|--:|--:|--:|
{lv_rows}

Word problems at levels 4 and 5 include one irrelevant sentence containing a number. Easy rows are a small share
because only so many distinct one-step, small-number problems exist and none is repeated. Filter or oversample `level`
for a different mix.

### Families

| Family | Rows | Share | Skills | Levels | Mean steps |
|:--|--:|:--|--:|:-:|--:|
{fam_rows}

<details>
<summary>All {n_skills} skills, with mean steps per level</summary>

| Skill | Family | Rows | Mean steps by level |
|:--|:--|--:|:--|
{skill_rows}

</details>

## Use it

### Row format

```python
row = ds["train"][0]
row["instruction"]   # the question
row["reasoning"]     # step-by-step trace, one step per line
row["answer"]        # final answer as a person writes it: "57 apples", "$12.50", "x = -3", "3/4"
row["answer_value"]  # canonical value for automatic grading: "57", "12.5", "-3", "3/4"
row["text"]          # instruction + reasoning + "Answer: ..." (pretraining format)
row["messages"]      # [{{"role": "user", ...}}, {{"role": "assistant", ...}}] (chat / SFT format)
```

| Column | Type | Description |
|:--|:--|:--|
| `id` | string | stable id, a hash of the math content |
| `instruction` | string | the question |
| `reasoning` | string | the worked trace, one step per line |
| `answer` | string | final answer with units, as a person would write it |
| `answer_value` | string | canonical value for automatic grading |
| `text` | string | instruction + reasoning + `Answer: ...`, for pretraining |
| `messages` | list | the same pair as `user` / `assistant` chat turns, for SFT |
| `family`, `skill` | string | e.g. `arithmetic` / `multiplication`, `word_problems` / `word_bill_split` |
| `difficulty`, `level` | string, int | `easy`=1, `medium`=2, `hard`=3, `very_hard`=4, `expert`=5 |
| `num_steps` | int | reasoning lines that state a checkable relation (`=`, `<`, `>`, `≤`, `≥`) |
| `max_digits` | int | digits in the largest number in the question |
| `template_id` | string | which phrasing or wording template produced the question |
| `tags` | list | e.g. `decimal`, `negative`, `remainder`, `word_problem`, `distractor`, `integer_answer` |
| `check` | string | the exact boolean expression the verifier evaluated for this row |

### Recipes

```python
# a curriculum: easy to hard, one level at a time
easy = ds["train"].filter(lambda r: r["level"] <= 2)

# word problems only
words = ds["train"].filter(lambda r: r["family"] == "word_problems")

# stream without downloading everything
stream = load_dataset("{REPO}", split="train", streaming=True)

# grade a model: compare its final number to answer_value
def correct(model_answer: str, row) -> bool:
    return model_answer.strip() == row["answer_value"]
```

## Why you can trust it

| Check | Result |
|:--|:--|
| Rows that failed verification | {report['verify_failures']} (failed rows are dropped and counted) |
| Duplicates | none: deduplicated by math content, not wording |
| Train/test leakage | none: the split is a hash of the math content |{later_rows}

Verification is a separate code path from generation, so a bug in a generator cannot hide itself. The steps are in
[How it's built](#how-its-built).

## How it's built

1. **Generators** (Python, exact `fractions.Fraction` arithmetic, no floats anywhere) produce the question, the
   trace and a machine-checkable `check` expression. Traces follow pencil-and-paper methods: column addition with
   carries, column subtraction with borrows, long multiplication by partial products, long division with
   bring-downs, Euclid's algorithm, one-operation-per-line equation solving, order of operations one reduction at a
   time.
2. **Word problems** are computation *schemas* defined in code (typed slots, level ranges, constraints that keep
   counts whole and money in whole cents) plus natural-language *templates*. Template wording was drafted with an
   LLM and filtered by a structural validator (exact placeholder set, no literal numbers, one question, no gendered
   pronouns), a second LLM pass that rejected wording inconsistent with the math, and a third that rejected
   unnatural English. **The LLM never saw or produced any number or answer.**
3. **Independent verifier** (separate code path, reads only the rendered text): every `a op b = c` relation in every
   trace line is re-evaluated exactly, carry and borrow lines are checked digit by digit, remainders are checked,
   the `check` expression must hold, the answer must appear in the final line, and hygiene rules reject float
   artefacts (`0.30000000000000004`), trailing zeros (`5.0`) and fractional answers for countable things.
4. **Dedup and splits**: rows are deduplicated by math content (not wording), and the split is a hash of the math
   content (95% / 2.5% / 2.5%).
5. **A second answer key** reads only the question text and works the answer out again with
   formulas written independently of the generators. It checks that the answer fits the question, which the
   verifier cannot.
6. **Language checks**: a language model solved one question for every word-problem template and math phrasing
   without seeing the answers, and proofread a sample of worked solutions. Faults found this way were fixed
   before this build. These two checks are samples, not proof that no awkward sentence remains.

## Limitations

- English only. Synthetic: wording is varied but still template-based, so it is not a substitute for natural data.
- No geometry beyond areas and lengths in word problems, and no probability, trigonometry, logarithms or calculus.
- Traces show one specific method per skill (for example Euclid's algorithm for GCD), not every valid method.
- Very long expert traces (long multiplication of 8-digit numbers) can exceed small context windows. Filter on
  `len(text)` or `level` if needed.
- Names in word problems come from a fixed list and everyday objects, so they are not globally representative.

## Changes from v1

v2 is a full rebuild with new generators. v1 contained wrong answers (for example rate problems off by a factor of
2 and silently rounded percentages), its hardest rows were simple, and its traces were mostly one line.

<details>
<summary>Migrating from v1</summary>

| v1 | v2 |
|:--|:--|
| `instruction`, `reasoning`, `answer`, `text`, `num_steps`, `max_digits` | same names |
| `operation` | replaced by `family` and `skill` |
| `difficulty` | `easy`, `medium`, `hard`, `very_hard`, `expert`, plus a numeric `level` |
| | new: `id`, `answer_value`, `messages`, `template_id`, `tags`, `check` |
| 45M / 2.5M / 2.5M rows | {_fmt_n(splits['train'])} / {_fmt_n(splits['validation'])} / {_fmt_n(splits['test'])} rows |

</details>

## License

Apache-2.0.

## Citation

```bibtex
@dataset{{sagheerlab_arithmetic_reasoning_2026,
  title  = {{Arithmetic-Reasoning: Verified Step-by-Step Arithmetic for Small Language Models}},
  author = {{SagheerLab}},
  year   = {{2026}},
  url    = {{https://huggingface.co/datasets/{REPO}}}
}}
```
"""
    (out / "README.md").write_text(card, encoding="utf-8")

    by = defaultdict(list)
    for s in samples:
        by[(s["family"], s["skill"])].append(s)
    parts = ["# Samples\n\nUp to three rows for every skill and level, straight from the build.\n"]
    for (fam, sk), rows in sorted(by.items()):
        parts.append(f"\n## {fam} / `{sk}`\n")
        for r in sorted(rows, key=lambda r: r["level"]):
            parts.append(f"\n**L{r['level']} `{r['difficulty']}`** · steps {r['num_steps']} · `{r['template_id']}`\n\n"
                         f"```text\n{r['text']}\n```\n")
    (out / "samples.md").write_text("".join(parts), encoding="utf-8")


def main():
    out = Path(sys.argv[1])
    report = json.loads((out / "build_report.json").read_text(encoding="utf-8"))
    samples = json.loads((out / "card_samples.json").read_text(encoding="utf-8"))
    write_card(out, report, samples)
    print(f"wrote {out / 'README.md'}")


if __name__ == "__main__":
    main()
