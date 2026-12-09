"""Ask an LLM to proofread worked solutions: the words around the arithmetic, which no code check reads.

    set OPENCODE_API_KEY=...
    python tools/llm_review_traces.py --out build/llm_traces --per-cell 2
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from make_templates import CACHE, _json_from, call  # noqa: E402

from arsynth.core import Rng  # noqa: E402
from arsynth.skills import generate, registry  # noqa: E402

PROMPT = """You are proofreading worked solutions that thousands of people will read and that models will learn from.
The arithmetic has already been machine-checked; do not re-do long calculations. Report only real problems a careful
teacher would mark: a sentence or label that is false or misleading, a step that does not follow from the ones before,
a result that appears from nowhere, a method described wrongly, a grammar error, or an answer that does not respond to
the question. Terse lines, labels followed by a calculation, and long scratch work are intended and are NOT problems.

{listing}

Return ONLY a JSON array, one object per problem found (empty array if none):
{{"id": number, "line": "the offending line", "problem": "short explanation"}}"""


def rows_for(per_cell: int, seed: int, max_chars: int) -> list[dict]:
    rng = Rng(seed)
    out = []
    for name, skill in registry().items():
        for level in skill.levels:
            got = 0
            for _ in range(60):
                ex = generate(skill, rng, level)
                if len(ex.reasoning) <= max_chars:
                    out.append({"skill": name, "level": level, "q": ex.instruction, "work": ex.reasoning, "a": ex.answer})
                    got += 1
                if got >= per_cell:
                    break
    rng.shuffle(out)
    for i, r in enumerate(out):
        r["id"] = i
    return out


def review(batch: list[dict]) -> list[dict]:
    listing = "\n\n".join(f"=== id {r['id']}\nQuestion: {r['q']}\n{r['work']}\nAnswer: {r['a']}" for r in batch)
    prompt = PROMPT.format(listing=listing)
    tag = hashlib.blake2b(prompt.encode(), digest_size=8).hexdigest()
    path = CACHE / "traces" / f"{tag}.txt"
    if path.exists():
        raw = path.read_text(encoding="utf-8")
    else:
        raw = call(prompt, f"arsynth-traces-{tag}")
        path.write_text(raw, encoding="utf-8")
    found = _json_from(raw, "list")
    if found is None:
        raise RuntimeError("unreadable reply")
    return [f for f in found if isinstance(f, dict)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="build/llm_traces")
    ap.add_argument("--per-cell", type=int, default=2)
    ap.add_argument("--seed", type=int, default=21)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    (CACHE / "traces").mkdir(parents=True, exist_ok=True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = rows_for(args.per_cell, args.seed, 1500)
    by_id = {r["id"]: r for r in rows}
    batches = [rows[i:i + args.batch] for i in range(0, len(rows), args.batch)]
    print(f"{len(rows)} solutions in {len(batches)} batches", flush=True)
    findings, failed = [], 0
    with cf.ThreadPoolExecutor(args.workers) as pool:
        for fut in cf.as_completed([pool.submit(review, b) for b in batches]):
            try:
                for f in fut.result():
                    r = by_id.get(f.get("id"))
                    if r:
                        findings.append({**f, "skill": r["skill"], "level": r["level"], "q": r["q"]})
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f"batch failed: {e}", flush=True)
    (out / "report.json").write_text(json.dumps({"reviewed": len(rows), "failed_batches": failed, "findings": findings},
                                                indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"reviewed {len(rows)}, findings {len(findings)}, failed batches {failed}")


if __name__ == "__main__":
    main()
