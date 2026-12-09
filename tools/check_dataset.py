"""Audit a built dataset from its parquet files alone.

    python tools/check_dataset.py build/v2 --workers 4                      # re-verify every row
    python tools/check_dataset.py build/v2 --workers 4 --time-budget 400    # run again until it finishes

Re-verifies rows with the independent verifier, and checks that ids and question texts never repeat across
splits. Each shard's result is saved under <build>/audit/, so a stopped audit continues where it left off.
Exit code 1 if anything fails, 3 if the time budget ran out.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import pickle
import random
import sys
import time
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arsynth.core import stable_hash  # noqa: E402
from arsynth.verify import verify_row  # noqa: E402


def _stamp(f: Path) -> tuple:
    return (f.stat().st_size, f.stat().st_mtime_ns)


def check_shard(args) -> str:
    path, part, p = args
    f = Path(path)
    ids, texts, messages = [], [], []
    levels = Counter()
    fails = checked = 0
    rng = random.Random(stable_hash(f.name))
    # batches, and ids kept as integers, so a 10M+ row audit fits in a few GB
    for batch in pq.ParquetFile(f).iter_batches(10_000):
        for row in batch.to_pylist():
            levels[row["difficulty"]] += 1
            ids.append(int(row["id"][4:], 16))
            texts.append(stable_hash(row["instruction"]))
            if p < 1.0 and rng.random() > p:
                continue
            checked += 1
            errs = verify_row(row)
            if errs:
                fails += 1
                if len(messages) < 10:
                    messages.append(f"FAIL {row['skill']} L{row['level']}: {errs[:2]} | {row['instruction'][:120]}")
    out = {"stamp": _stamp(f), "split": f.name.split("-")[0], "ids": ids, "texts": texts, "levels": levels,
           "fails": fails, "checked": checked, "messages": messages, "p": p}
    tmp = Path(part).with_suffix(".tmp")
    tmp.write_bytes(pickle.dumps(out))
    os.replace(tmp, part)
    return f"{f.name}: {len(ids):,} rows, {checked:,} verified, {fails} failures"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--sample", type=int, default=0, help="verify a random sample of this many rows (0 = all)")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--time-budget", type=float)
    args = ap.parse_args()
    files = sorted(Path(args.root, "parquet").glob("*.parquet"))
    if not files:
        raise SystemExit(f"no parquet files in {args.root}")
    total = sum(pq.ParquetFile(f).metadata.num_rows for f in files)
    p = 1.0 if not args.sample else min(1.0, args.sample / max(1, total))
    parts = Path(args.root, "audit")
    parts.mkdir(exist_ok=True)

    def part_of(f):
        return parts / f"{f.name}.pkl"

    def fresh(f):
        if not part_of(f).exists():
            return False
        saved = pickle.loads(part_of(f).read_bytes())  # our own files
        return saved["stamp"] == _stamp(f) and saved["p"] == p

    todo = [(str(f), str(part_of(f)), p) for f in files if not fresh(f)]
    t0 = time.time()
    if todo:
        with mp.get_context("spawn").Pool(args.workers) as pool:
            running, queue, started = [], list(todo), 0
            while queue or running:
                while queue and len(running) < args.workers and (
                        started < args.workers or not args.time_budget or time.time() - t0 < args.time_budget):
                    running.append(pool.apply_async(check_shard, (queue.pop(0),)))
                    started += 1
                if not running:
                    break
                ready = [x for x in running if x.ready()]
                if not ready:
                    time.sleep(0.05)
                    continue
                for job in ready:
                    running.remove(job)
                    print(job.get(), flush=True)
    left = [f for f in files if not fresh(f)]
    if left:
        print(f"unfinished: {len(left)} of {len(files)} shards left; run again to continue")
        sys.exit(3)

    ids, texts = {}, {}
    fails = checked = rows = leaks = 0
    levels, split_rows = Counter(), Counter()
    for f in files:
        part = pickle.loads(part_of(f).read_bytes())
        split = part["split"]
        for i, t in zip(part["ids"], part["texts"]):
            leaks += ids.setdefault(i, split) != split
            leaks += texts.setdefault(t, split) != split
        rows += len(part["ids"])
        split_rows[split] += len(part["ids"])
        levels.update(part["levels"])
        fails += part["fails"]
        checked += part["checked"]
        for m in part["messages"]:
            print(m)
    dup_ids = rows - len(ids)
    print(f"rows {rows:,} {dict(split_rows)}")
    print(f"levels {dict(levels)}")
    print(f"distinct question texts {len(texts):,}")
    print(f"verified {checked:,} rows, failures {fails}, duplicate ids {dup_ids}, train/test leaks {leaks}")
    (parts / "report.json").write_text(json.dumps(
        {"rows": rows, "verified": checked, "failures": fails, "duplicate_ids": dup_ids, "leaks": leaks,
         "distinct_question_texts": len(texts), "splits": dict(split_rows), "levels": dict(levels)}, indent=1),
        encoding="utf-8")
    sys.exit(1 if fails or dup_ids or leaks else 0)


if __name__ == "__main__":
    main()
