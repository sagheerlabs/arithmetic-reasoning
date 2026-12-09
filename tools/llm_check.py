"""Blind second opinion on word problems: does each question ask the same thing the code solves?

The verifier proves the working is arithmetically right. It cannot tell whether the English means that working.
Here an LLM solves one question per wording template without seeing our answer. Disagreements are solved a second
time; what still disagrees, and every wording complaint, is listed for a person to review.

    set OPENCODE_API_KEY=...
    python tools/llm_check.py --out build/llm_check
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from make_templates import CACHE, _json_from, call  # noqa: E402

from arsynth.core import Rng  # noqa: E402
from arsynth.skills import generate, registry  # noqa: E402
from arsynth.words.render import Reject, load_templates, render  # noqa: E402
from arsynth.words.schemas import SCHEMAS  # noqa: E402

PROMPT = """Solve these word problems exactly as written. Each is independent. Work carefully: the arithmetic must be exact.
For each give the final number only (money as a plain decimal such as 12.5, no units).
Separately, if the wording is ambiguous (two reasonable readings give different answers), self-contradictory,
ungrammatical or makes no sense, describe that briefly in "issue"; otherwise use null. Extra facts that do not matter
are put there on purpose and are not an issue.

{listing}

Return ONLY a JSON array of {n} objects: {{"i": index, "answer": "number", "issue": null or "short text"}}"""


def sample_rows(seed: int) -> list[dict]:
    rng = Rng(seed)
    rows = []
    for schema in SCHEMAS:
        for template in load_templates()[schema.id]:
            for _ in range(500):
                level = rng.pick(schema.levels)
                try:
                    ex = render(schema, template, rng, level)
                except Reject:
                    continue
                rows.append({"tid": template[0], "schema": schema.id, "level": level, "q": ex.instruction,
                             "ours": ex.answer_value})
                break
    rng.shuffle(rows)
    return rows


MATH_PROMPT = """Answer these math questions exactly as written. Each is independent. Work carefully: exact arithmetic.
Give only the final answer, in the form the question asks for. Fractions as one improper fraction in lowest terms
(7/2, not 3 1/2). When asked to order values, write each value as it appears in the question. For equations give just
the value(s), in the order the unknowns are named.
Separately, if the question is ambiguous, self-contradictory, ungrammatical or makes no sense, describe that briefly in
"issue"; otherwise use null.

{listing}

Return ONLY a JSON array of {n} objects: {{"i": index, "answer": "text", "issue": null or "short text"}}"""


def tokens(text) -> list:
    """Numbers and yes/no words, in order, so '25654 R 19' equals '25654 remainder 19'."""
    t = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", str(text).lower().replace("−", "-"))
    return [x if x in ("yes", "no") else Fraction(x)
            for x in re.findall(r"-?\d+(?:\.\d+)?(?:/\d+)?|\byes\b|\bno\b", t)]


def math_rows(seed: int, per_cell: int) -> list[dict]:
    """Up to per_cell rows with different phrasings for every (math skill, level)."""
    rng = Rng(seed)
    rows = []
    for name, skill in registry().items():
        if skill.family == "word_problems":
            continue
        for level in skill.levels:
            picked: dict[str, dict] = {}
            for _ in range(300):
                if len(picked) >= per_cell:
                    break
                ex = generate(skill, rng, level)
                picked.setdefault(ex.template_id, {"tid": ex.template_id, "schema": name, "level": level,
                                                   "q": ex.instruction, "ours": ex.answer_value, "math": True})
            rows.extend(picked.values())
    rng.shuffle(rows)
    return rows


def number(text) -> Fraction | None:
    m = re.search(r"-?\d+(?:\.\d+)?(?:/\d+)?", str(text).replace(",", ""))
    return Fraction(m.group(0)) if m else None


def solve(batch: list[dict]) -> list[dict | None]:
    prompt = (MATH_PROMPT if batch[0].get("math") else PROMPT).format(n=len(batch), listing="\n".join(f"{i}: {r['q']}" for i, r in enumerate(batch)))
    tag = hashlib.blake2b(prompt.encode(), digest_size=8).hexdigest()
    path = CACHE / "check" / f"{tag}.txt"
    if path.exists():
        raw = path.read_text(encoding="utf-8")
    else:
        raw = call(prompt, f"arsynth-check-{tag}")
        path.write_text(raw, encoding="utf-8")
    got = {o.get("i"): o for o in (_json_from(raw, "list") or []) if isinstance(o, dict)}
    return [got.get(i) for i in range(len(batch))]


def run(rows: list[dict], size: int, workers: int, field: str) -> None:
    """Store the solver's reply for each row under `field` (left unset if the call or parse failed)."""
    batches = [rows[i:i + size] for i in range(0, len(rows), size)]
    with cf.ThreadPoolExecutor(workers) as pool:
        futures = {pool.submit(solve, b): b for b in batches}
        for done, fut in enumerate(cf.as_completed(futures), 1):
            try:
                for row, reply in zip(futures[fut], fut.result()):
                    if reply is not None:
                        row[field] = reply
            except Exception as e:  # noqa: BLE001
                print(f"batch failed: {e}", flush=True)
            print(f"{field}: {done}/{len(batches)} batches", flush=True)


def agrees(row: dict, field: str) -> bool:
    if field not in row:
        return False
    if row.get("math"):
        return tokens(row[field].get("answer")) == tokens(row["ours"])
    return number(row[field].get("answer")) == Fraction(row["ours"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="build/llm_check")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--math", action="store_true", help="check the math skills instead of the word problems")
    args = ap.parse_args()
    (CACHE / "check").mkdir(parents=True, exist_ok=True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = math_rows(args.seed, 4) if args.math else sample_rows(args.seed)
    print(f"{len(rows)} questions, one per template", flush=True)
    run(rows, 12 if args.math else 20, args.workers, "first")
    again = [r for r in rows if not agrees(r, "first")]
    print(f"{len(again)} to solve a second time", flush=True)
    run(again, 8, args.workers, "second")
    disputed = [r for r in rows if not agrees(r, "first") and not agrees(r, "second")]
    complaints = [r for r in rows if any(r.get(f, {}).get("issue") for f in ("first", "second"))]
    unanswered = [r for r in rows if "first" not in r and "second" not in r]
    summary = {"questions": len(rows), "agreed_first_time": sum(agrees(r, "first") for r in rows),
               "agreed_on_retry": sum(agrees(r, "second") for r in again), "disputed": len(disputed),
               "with_complaint": len(complaints), "unanswered": len(unanswered)}
    (out / "report.json").write_text(json.dumps({"summary": summary, "disputed": disputed, "complaints": complaints},
                                                indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
