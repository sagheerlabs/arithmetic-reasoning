"""Do the checkers catch errors? Plant one error in a good row and see whether the row is rejected.

    python tools/mutation_test.py --per-cell 40

Kinds of planted error:
  working    one digit changed in one line of the working
  answer     the final answer changed (answer, answer_value and last line stay consistent with each other)
  wrong_sum  the last line of working and the answer changed together
  question   one number in the question changed, answer left as it was (only the question-reading oracle can see this)
"""
from __future__ import annotations

import argparse
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import oracle  # noqa: E402

from arsynth.core import Rng  # noqa: E402
from arsynth.skills import generate, registry  # noqa: E402
from arsynth.verify import verify_row  # noqa: E402


def _bump_digit(text: str, rng: random.Random) -> str | None:
    spots = [m.start() for m in re.finditer(r"\d", text)]
    if not spots:
        return None
    i = rng.choice(spots)
    new = str((int(text[i]) + rng.randint(1, 8)) % 10)
    return text[:i] + new + text[i + 1:]


def mutate(row: dict, kind: str, rng: random.Random) -> dict | None:
    r = dict(row)
    lines = r["reasoning"].split("\n")
    if kind == "working":
        i = rng.randrange(len(lines))
        bad = _bump_digit(lines[i], rng)
        if bad is None:
            return None
        lines[i] = bad
    elif kind in ("answer", "wrong_sum"):
        av = r["answer_value"]
        wrong = _bump_digit(av, rng)
        if wrong is None or av not in r["answer"]:
            return None
        r["answer_value"], r["answer"] = wrong, r["answer"].replace(av, wrong)
        if kind == "wrong_sum":
            if av not in lines[-1]:
                return None
            lines[-1] = lines[-1][::-1].replace(av[::-1], wrong[::-1], 1)[::-1]
    elif kind == "question":
        bad = _bump_digit(r["instruction"], rng)
        if bad is None:
            return None
        r["instruction"] = bad
    r["reasoning"] = "\n".join(lines)
    if r == row:
        return None
    r["text"] = f"{r['instruction']}\n\n{r['reasoning']}\n\nAnswer: {r['answer']}"
    return r


def oracle_rejects(r: dict) -> bool:
    n, bad, counts = oracle.check_rows([r])
    return bool(counts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-cell", type=int, default=40)
    ap.add_argument("--seed", type=int, default=3)
    args = ap.parse_args()
    gen, pick = Rng(args.seed), random.Random(args.seed + 1)
    caught: Counter = Counter()
    total: Counter = Counter()
    missed: dict[str, list] = {}
    for name, skill in registry().items():
        for level in skill.levels:
            for _ in range(args.per_cell):
                row = generate(skill, gen, level).to_row()
                assert not verify_row(row) and not oracle_rejects(row), row
                for kind in ("working", "answer", "wrong_sum", "question"):
                    bad = mutate(row, kind, pick)
                    if bad is None:
                        continue
                    v, o = bool(verify_row(bad)), oracle_rejects(bad)
                    total[kind] += 1
                    caught[kind, "verifier"] += v
                    caught[kind, "oracle"] += o
                    caught[kind, "either"] += v or o
                    if not (v or o) and len(missed.setdefault(kind, [])) < 6:
                        changed = [(a, b) for a, b in zip((row["instruction"] + "\n" + row["reasoning"]).split("\n"),
                                                          (bad["instruction"] + "\n" + bad["reasoning"]).split("\n")) if a != b]
                        missed[kind].append((name, level, changed[:1]))
    print(f"{'planted error':12s} {'rows':>7s} {'verifier':>10s} {'oracle':>8s} {'either':>8s}")
    for kind in total:
        print(f"{kind:12s} {total[kind]:7,d} " + " ".join(
            f"{100 * caught[kind, who] / total[kind]:8.2f}%" for who in ("verifier", "oracle", "either")))
    for kind, items in missed.items():
        print(f"\nnot caught ({kind}):")
        for name, level, changed in items:
            print(f"  {name} L{level}: {changed}")


if __name__ == "__main__":
    main()
