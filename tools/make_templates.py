"""Draft word-problem wording templates with an LLM, then validate them.

The LLM only writes wording with {placeholders}. It never sees or produces numbers or answers: the math comes
from arsynth/words/schemas.py. Every template is checked structurally (validate_template) and, optionally, by a
second "judge" call that flags wording inconsistent with the computation.

Usage:
    set OPENCODE_API_KEY=...            (never commit the key)
    python tools/make_templates.py --per-schema 40 --out arsynth/words/templates/llm.json
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from arsynth.words.entities import GOODS, SMALL  # noqa: E402
from arsynth.words.render import POOLS, normalize_template  # noqa: E402
from arsynth.words.schemas import SCHEMAS, Schema  # noqa: E402
from arsynth.words.validate import validate_template  # noqa: E402

ENDPOINT = os.environ.get("OPENCODE_ENDPOINT", "https://opencode.ai/zen/go/v1/messages")
MODEL = os.environ.get("OPENCODE_MODEL", "muse-spark-1.3-contributor")
CACHE = ROOT / "tools" / ".cache"

ENTITY_HELP = {
    "name": "a person's first name", "name2": "a second person's first name", "name3": "a third person's first name",
    "item": "an everyday object, singular (e.g. apple)", "items": "the same object, plural (e.g. apples)",
    "item2": "a second kind of object, singular", "items2": "the second object, plural",
    "container": "a container, singular (e.g. box)", "containers": "containers, plural (e.g. boxes)",
    "place": "a shop or venue, e.g. bakery, market, library",
}


def _steps_text(schema: Schema) -> str:
    out = []
    for var, expr, label in schema.steps:
        out.append(f"  {var} = {expr}    ({label.replace('{', '').replace('}', '')})")
    return "\n".join(out)


def object_pool(schema: Schema) -> list[str]:
    if not any(e.startswith("item") for e in schema.entities):
        return []
    return [plural for _, plural, cat in GOODS if cat in POOLS.get(schema.id, SMALL)]


def objects_rule(schema: Schema) -> str:
    pool = object_pool(schema)
    if not pool:
        return ""
    return ("Object placeholders are filled at random with ANY of these: " + ", ".join(pool) + ". Every template must "
            "make sense for all of them, so never name a trade or an action that fits only some.")


def gen_prompt(schema: Schema, n: int) -> str:
    slots = "\n".join(f"  {{{s}}}: {schema.slots[s].help}" for s in schema.shown)
    ents = "\n".join(f"  {{{e}}}: {ENTITY_HELP[e]}" for e in schema.entities)
    seeds = json.dumps(schema.seeds, indent=2)
    lit_note = ("\n   Exception: these fixed constants are part of the problem and may be written literally: "
                f"{', '.join(schema.literals)}." if schema.literals else "")
    return f"""You write wording templates for grade-school math word problems. Code fills in all numbers and computes
the answer; you only write the story text with placeholders.

PROBLEM TYPE: {schema.describe}
The final question must ask for: {schema.asks}.

The code computes:
{_steps_text(schema)}

NUMBER PLACEHOLDERS - use every one of these exactly once:
{slots}

NAME / OBJECT PLACEHOLDERS you may use (optional, any number of times):
{ents}

RULES
1. Write {n} different templates in plain, natural, everyday English, like a good school textbook. Vary the setting,
   the order the facts are given and the sentence structure. Do NOT vary by using unusual verbs or synonyms: "has",
   "buys", "sells", "makes", "packs" are good words. Several templates may start the same way.
   {objects_rule(schema)}
2. Use each number placeholder exactly once, in a way that matches its meaning above.
3. Never write digits or number words for quantities ("two", "half", "double" are not allowed for given numbers).{lit_note}
4. Never write $ or % - money and percent formatting is added automatically ({{price}} becomes $4.50).
5. Exactly one question mark, at the very end. The question must ask for {schema.asks}, nothing else.
6. No gendered pronouns (he, she, him, her, his, hers). Repeat the name or use "they".
7. The story must make the computation above correct and unambiguous. Do not add extra quantities.
8. Use only the placeholders listed above.

EXAMPLES
{seeds}

Return ONLY a JSON array of {n} strings."""


def judge_prompt(schema: Schema, templates: list[str]) -> str:
    listing = "\n".join(f"{i}: {t}" for i, t in enumerate(templates))
    return f"""You are checking wording templates for math word problems. Placeholders in braces are filled by code.

PROBLEM TYPE: {schema.describe}
The code computes the answer like this:
{_steps_text(schema)}
The answer is `{schema.answer}`: {schema.asks}.
Placeholder meanings: {', '.join(f'{s} = {schema.slots[s].help}' for s in schema.shown)}
Placeholders are filled with FORMATTED values: money placeholders become amounts like $4.50, percent placeholders
become values like 25%, fraction placeholders become values like 2/3, names become first names, {{items}} becomes a
plural noun such as "apples". So "{{pct}} of the {{items}}" reads "25% of the apples", which is correct.

A template is BAD if a careful student reading it (with numbers filled in) would compute something different
from the steps above, if the question asks for something other than {schema.asks}, if a placeholder is used with
the wrong meaning, or if the story is confusing or ungrammatical.

TEMPLATES
{listing}

Return ONLY a JSON object: {{"bad": [list of indices of BAD templates]}}"""


def polish_prompt(schema: Schema, templates: list[str]) -> str:
    listing = "\n".join(f"{i}: {t}" for i, t in enumerate(templates))
    objects = ""
    if any(e.startswith("item") for e in schema.entities):
        pool = [plural for _, plural, cat in GOODS if cat in POOLS.get(schema.id, SMALL)]
        objects = ("{items} and {items2} are filled with ANY of these, chosen at random, regardless of the template: "
                   f"{', '.join(pool)}.\n")
    return f"""You are proofreading templates for math word problems that will be read by many people. The math has already
been checked; judge ONLY the English. Placeholders in braces are filled by code: names with first names, {{place}} with
a random venue (bakery, library, pharmacy, ...), number placeholders with numbers, money with amounts like $4.50.
{objects}
Mark a template BAD if any of these is true:
- a native English speaker would find the wording unnatural, stilted or strange (odd verb choices, forced synonyms);
- it has a grammar error;
- it names a trade, machine, venue or action that does not fit EVERY possible object (for example "soapmakers" when the
  object may be pens, or "baked" when the object may be marbles);
- it would sound absurd for some of the random places or objects.
Plain, simple wording is good. Do not mark a template just for being short or ordinary.

TEMPLATES
{listing}

Return ONLY a JSON object: {{"bad": [list of indices of BAD templates]}}"""


def _verdict(prompt: str, path: Path, n: int, session: str, strict: bool = False) -> tuple[set[int], bool]:
    """Cached model verdict -> (bad indices, ignored). For the meaning check a blanket rejection is a failed
    judgment, so ask once more and then ignore it. strict=True (wording) applies the verdict as given."""
    if path.exists() and path.stat().st_size > 0:
        raw = path.read_text(encoding="utf-8")
    else:
        raw = call(prompt, session)
        path.write_text(raw, encoding="utf-8")
    for attempt in range(2):
        verdict = _json_from(raw, "dict") or {}
        bad = {i for i in verdict.get("bad", []) if isinstance(i, int) and 0 <= i < n}
        if strict or len(bad) <= 0.6 * n:
            return bad, False
        if attempt == 0:
            raw = call(prompt, session + "-retry")
            path.write_text(raw, encoding="utf-8")
    return set(), True


def call(prompt: str, session: str, max_tokens: int = 32000, retries: int = 3) -> str:
    key = os.environ.get("OPENCODE_API_KEY")
    if not key:
        raise SystemExit("set OPENCODE_API_KEY")
    body = json.dumps({"model": MODEL, "max_tokens": max_tokens,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
        "content-type": "application/json", "x-api-key": key, "authorization": f"Bearer {key}",
        "anthropic-version": "2023-06-01", "x-opencode-session": session,
        "user-agent": "arsynth-template-drafter/1.0"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                data = json.loads(r.read())
            text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
            usage = data.get("usage", {})
            print(f"  [{session}] stop={data.get('stop_reason')} out_tokens={usage.get('output_tokens')} "
                  f"text_chars={len(text)}", file=sys.stderr, flush=True)
            if not text.strip():
                raise RuntimeError(f"empty text (stop_reason={data.get('stop_reason')})")
            return text
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as e:
            detail = e.read().decode()[:300] if isinstance(e, urllib.error.HTTPError) else str(e)
            print(f"  call failed ({attempt + 1}/{retries}): {detail}", file=sys.stderr)
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("API call failed")


def _json_from(text: str, kind: str):
    open_c, close_c = ("[", "]") if kind == "list" else ("{", "}")
    i, j = text.find(open_c), text.rfind(close_c)
    if i < 0 or j < 0:
        return None
    try:
        return json.loads(text[i:j + 1])
    except json.JSONDecodeError:
        return None


def draft_round(schema: Schema, n: int, judge: bool, suffix: str, seen: set, report: dict) -> list[str]:
    """One draft -> structural check -> meaning check -> wording check. Replies are cached per schema and round."""
    session = f"arsynth-{schema.id}-{uuid.uuid4().hex[:8]}"
    raw_path = CACHE / f"{schema.id}{suffix}.gen.txt"
    if raw_path.exists() and raw_path.stat().st_size > 0:
        raw = raw_path.read_text(encoding="utf-8")
    else:
        raw = call(gen_prompt(schema, n), session)
        raw_path.write_text(raw, encoding="utf-8")
    cand = _json_from(raw, "list") or []
    report["returned"] += len(cand)
    ok = []
    for t in cand:
        if not isinstance(t, str):
            continue
        t = normalize_template(schema, re.sub(r"\s+", " ", t))
        err = validate_template(t, schema)
        if err:
            report["rejected"][t[:90]] = err
            continue
        if t in seen:
            continue
        seen.add(t)
        ok.append(t)
    if judge and ok:
        bad, ignored = _verdict(judge_prompt(schema, ok), CACHE / f"{schema.id}{suffix}.judge.txt", len(ok), session)
        report["judge_blanket_rejection_ignored"] |= ignored
        report["judged_bad"] += [ok[i] for i in sorted(bad)]
        ok = [t for i, t in enumerate(ok) if i not in bad]
    if judge and ok:  # does it read like English, for every object it might be filled with?
        bad, _ = _verdict(polish_prompt(schema, ok), CACHE / f"{schema.id}{suffix}.polish.txt", len(ok), session, True)
        report["awkward"] += [ok[i] for i in sorted(bad)]
        ok = [t for i, t in enumerate(ok) if i not in bad]
    return ok


def draft(schema: Schema, n: int, judge: bool, top_up: int) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    report = {"schema": schema.id, "returned": 0, "rejected": {}, "judged_bad": [], "awkward": [],
              "judge_blanket_rejection_ignored": False}
    seen = {normalize_template(schema, t) for t in schema.seeds}
    ok = draft_round(schema, n, judge, "", seen, report)
    if len(ok) < top_up:
        ok += draft_round(schema, n, judge, ".r2", seen, report)
    report["kept"] = len(ok)
    return {"templates": ok, "report": report}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-schema", type=int, default=40)
    ap.add_argument("--schemas", default="all")
    ap.add_argument("--out", default=str(ROOT / "arsynth" / "words" / "templates" / "llm.json"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--top-up", type=int, default=25, help="draft a second round if fewer than this survive")
    args = ap.parse_args()
    todo = SCHEMAS if args.schemas == "all" else [s for s in SCHEMAS if s.id in args.schemas.split(",")]
    out_path = Path(args.out)
    result = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}
    reports = []
    with cf.ThreadPoolExecutor(args.workers) as pool:
        futs = {pool.submit(draft, s, args.per_schema, not args.no_judge, args.top_up): s for s in todo}
        for f in cf.as_completed(futs):
            s = futs[f]
            try:
                r = f.result()
            except Exception as e:  # noqa: BLE001
                print(f"{s.id}: FAILED {e}")
                continue
            result[s.id] = r["templates"]
            reports.append(r["report"])
            rp = r["report"]
            print(f"{s.id:26s} returned={rp['returned']:3d} kept={rp['kept']:3d} "
                  f"invalid={len(rp['rejected']):2d} judged_bad={len(rp['judged_bad']):2d} awkward={len(rp.get('awkward', [])):2d}", flush=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(dict(sorted(result.items())), indent=1, ensure_ascii=False), encoding="utf-8")
    (CACHE / "report.json").write_text(json.dumps(reports, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {sum(len(v) for v in result.values())} templates to {out_path}")


if __name__ == "__main__":
    main()
