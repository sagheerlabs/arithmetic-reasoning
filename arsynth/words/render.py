"""Turn (schema, template, rng, level) into a verified-shape Example."""
from __future__ import annotations

import json
import re
from fractions import Fraction
from pathlib import Path

from ..core import Example, Rng, fill, fmt, fmt_money, lit
from .entities import CONTAINERS, GOODS, MADE, NAMES, PLACES, PLACES_FOR, SHOP, SMALL
from .schemas import BY_ID, SCHEMAS, Schema

TEMPLATE_DIR = Path(__file__).parent / "templates"
REJECTED_FILE = TEMPLATE_DIR / "rejected.txt"  # exact wordings a review found unanswerable
ENTITY_KEYS = {"name", "name2", "name3", "item", "items", "item2", "items2", "container", "containers", "place"}
# which kinds of goods make sense for each schema (default: SMALL)
# goods where a price of up to $20 is believable (a cookie at $9.25 is not)
PRICED = ("meal", "household", "clothing")
POOLS = {
    "buy_cost": PRICED, "change_due": PRICED, "two_items_change": PRICED, "sold_restock": SHOP,
    "percent_sold_remaining": SHOP, "inventory_month": SHOP, "fraction_spent": SHOP,
    "discount_qty": ("big",), "savings_weeks": ("big",),
    "factory_boxes": MADE, "bakery_profit": ("baked",), "bill_split": ("meal",),
}
_FUNC = re.compile(r"^(ceil_div|floor_div|rem)\((\w+), (\w+)\)$")
_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class Reject(Exception):
    pass


def _pick_range(ranges: dict, level: int):
    keys = sorted(ranges)
    best = keys[0]
    for k in keys:
        if k <= level:
            best = k
    return ranges[best]


def _ceil_div(a, b):
    return -((-a) // b)


_FUNCS = {"ceil_div": _ceil_div, "floor_div": lambda a, b: a // b, "rem": lambda a, b: a % b}


def _eval(expr: str, env: dict) -> Fraction:
    v = eval(expr, {"__builtins__": {}}, {**_FUNCS, **env})  # noqa: S307 - expressions are code-defined, never LLM text
    return Fraction(v)


def sample(schema: Schema, rng: Rng, level: int) -> dict:
    env: dict = {}
    for name, slot in schema.slots.items():
        if slot.kind == "derived":
            env[name] = _eval(slot.expr, env)
            continue
        r = _pick_range(slot.ranges, level)
        if slot.kind == "int":
            env[name] = Fraction(rng.randint(*r))
        elif slot.kind == "money":
            lo, hi, step = (Fraction(str(x)) for x in r)
            env[name] = lo + step * rng.randint(0, int((hi - lo) / step))
        elif slot.kind == "pct":
            env[name] = Fraction(rng.pick(r))
        elif slot.kind == "frac":
            n, d = rng.pick(r)
            env[name] = Fraction(n, d)
            env[name + "_num"], env[name + "_den"] = Fraction(n), Fraction(d)
    if any(schema.slots[n].kind == "int" and env[n] == 1 for n in schema.shown):
        raise Reject("a count of one would read '1 hours'")
    for var, expr, _ in schema.steps:
        m = _FUNC.match(expr)
        if m and _eval(m.group(3), env) == 0:
            raise Reject("division by zero")
        env[var] = _eval(expr, env)
    for var in list(schema.slots) + [s[0] for s in schema.steps]:
        if schema.slots.get(var) is not None and schema.slots[var].kind in ("pct", "frac"):
            continue
        kind = schema.kinds.get(var) or ("money" if schema.slots.get(var) is not None and schema.slots[var].kind == "money" else "count")
        v = env[var]
        if v < 0:
            raise Reject(f"{var} negative")
        if kind == "count" and v.denominator != 1:
            raise Reject(f"{var} not whole")
        if kind == "money" and (v * 100).denominator != 1:
            raise Reject(f"{var} not whole cents")
        if kind == "measure" and (v * 1000).denominator != 1:
            raise Reject(f"{var} not a short decimal")
    if env[schema.answer] == 0:
        raise Reject("zero answer")
    return env


def slot_text(schema: Schema, name: str, v: Fraction, env: dict) -> str:
    slot = schema.slots[name]
    kind = slot.kind if slot.kind != "derived" else schema.kinds.get(name, "count")
    if kind == "money":
        return fmt_money(v)
    if kind == "pct":
        return f"{fmt(v)}%"
    if kind == "frac":
        return f"{v.numerator}/{v.denominator}"
    return fmt(v)


def _num(v: Fraction) -> str:
    s = fmt(v)
    return f"({s})" if v < 0 else s


def _render_expr(expr: str, env: dict) -> str:
    def rep(m):
        t = m.group(0)
        if t in env:
            v = env[t]
            return f"({v.numerator}/{v.denominator})" if v.denominator != 1 and not _terminating(v) else _num(v)
        return t

    out = _TOKEN.sub(rep, expr)
    return out.replace("*", "×").replace("/", "÷").replace("÷÷", "/")


def _terminating(v: Fraction) -> bool:
    d = v.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    return d == 1


def _frac_or_num(v: Fraction) -> str:
    return _num(v) if _terminating(v) else f"({v.numerator}/{v.denominator})"


def step_line(label: str, var: str, expr: str, env: dict, unit_word: str, schema_slots: dict) -> str:
    m = _FUNC.match(expr)
    v = env[var]
    if not m:
        def tok(t):
            n = t.group(0)
            if n not in env:
                return n
            slot = schema_slots.get(n)
            if slot is not None and slot.kind == "frac":
                return f"({env[n].numerator}/{env[n].denominator})"
            return _frac_or_num(env[n])

        rendered = _TOKEN.sub(tok, expr)
        rendered = rendered.replace("*", "×").replace(" / ", " ÷ ")
        return f"{label}: {rendered} = {fmt(v)}"
    fn, a, b = m.groups()
    A, B = env[a], env[b]
    q = A // B
    if fn == "rem":
        return f"{label}: {fmt(A)} ÷ {fmt(B)} = {q} remainder {fmt(A - q * B)}, so {fmt(v)} {unit_word} left over"
    if A % B == 0:
        return f"{label}: {fmt(A)} ÷ {fmt(B)} = {fmt(A / B)}"
    if fn == "ceil_div":
        return (f"{label}: {fmt(B)} × {q} = {fmt(B * q)} < {fmt(A)} < {fmt(B)} × {q + 1} = {fmt(B * (q + 1))}, "
                f"so {q} is not enough and {fmt(v)} {unit_word} are needed")
    return (f"{label}: {fmt(B)} × {q} = {fmt(B * q)} ≤ {fmt(A)} < {fmt(B)} × {q + 1} = {fmt(B * (q + 1))}, "
            f"so {fmt(v)} full {unit_word} and some left over")


def expand(schema: Schema, var: str, env: dict) -> str:
    """Fully expanded check expression for var, in terms of the shown input values."""
    for v, expr, _ in schema.steps:
        if v == var:
            return "(" + _expand_expr(schema, expr, env) + ")"
    slot = schema.slots[var]
    if slot.kind == "derived" and var not in schema.shown:
        return "(" + _expand_expr(schema, slot.expr, env) + ")"
    val = env[var]
    if slot.kind == "frac":
        return f"({val.numerator}/{val.denominator})"
    return lit(val)


def _expand_expr(schema: Schema, expr: str, env: dict) -> str:
    m = _FUNC.match(expr)
    if m:
        fn, a, b = m.groups()
        A, B = expand(schema, a, env), expand(schema, b, env)
        return {"ceil_div": f"-floor(-{A} / {B})", "floor_div": f"floor({A} / {B})", "rem": f"{A} % {B}"}[fn]

    def rep(t):
        name = t.group(0)
        if name in schema.slots or any(s[0] == name for s in schema.steps):
            return expand(schema, name, env)
        if name.endswith(("_num", "_den")) and name in env:
            return lit(env[name])
        return name

    return _TOKEN.sub(rep, expr)


# ----------------------------------------------------------------------------------------------- templates
def normalize_template(schema: Schema, text: str) -> str:
    text = text.strip()
    for name, slot in schema.slots.items():
        kind = slot.kind if slot.kind != "derived" else schema.kinds.get(name, "count")
        if kind == "money":
            text = text.replace("${" + name + "}", "{" + name + "}").replace("$ {" + name + "}", "{" + name + "}")
        if kind == "pct":
            text = re.sub(r"\{" + name + r"\}\s*(%|percent\b)", "{" + name + "}", text)
    return text


_cache: dict[str, list[tuple[str, str]]] | None = None


def load_templates() -> dict[str, list[tuple[str, str]]]:
    """schema id -> [(template_id, template_text)] : seeds + validated LLM templates."""
    from .validate import validate_template

    global _cache
    if _cache is not None:
        return _cache
    out: dict[str, list[tuple[str, str]]] = {s.id: [(f"{s.id}.seed{i}", normalize_template(s, t)) for i, t in enumerate(s.seeds)]
                                             for s in SCHEMAS}
    rejected = set(REJECTED_FILE.read_text(encoding="utf-8").splitlines())
    for path in sorted(TEMPLATE_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for sid, items in data.items():
            if sid not in BY_ID:
                continue
            schema = BY_ID[sid]
            seen = {t for _, t in out[sid]}
            for i, t in enumerate(items):
                t = normalize_template(schema, t)
                if t in seen or t in rejected or validate_template(t, schema) is not None:
                    continue
                seen.add(t)
                out[sid].append((f"{sid}.{path.stem}{i}", t))
    _cache = out
    return out


# --------------------------------------------------------------------------------------------- distractors
DISTRACTORS = [  # (sentence, lo, hi) - irrelevant facts with realistic numbers
    ("{dname} has {d} {ditems} at home.", 2, 99), ("The {dplace} is {d} km from the station.", 2, 40),
    ("{dname} is {d} years old.", 8, 80), ("There are {d} people waiting outside.", 3, 60),
    ("Last week, {dname} bought {d} {ditems}.", 2, 30), ("The {dplace} opened {d} years ago.", 2, 60),
    ("It took {d} minutes to get there.", 5, 90), ("{dname} has a collection of {d} {ditems}.", 10, 400),
    ("The {dplace} has {d} staff members.", 3, 45), ("{dname} lives {d} minutes away by bus.", 5, 70),
]


_LEANS_BACK = re.compile(r"(They|Their|Them|These|Those|It|Its|Each|This|That|Both|All|Then|After|Afterward|Later)\b")


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!])\s+", text)


def _insert_distractor(text: str, sentence: str, rng: Rng) -> str:
    """Never right before the question, nor before a sentence that points back at what came before."""
    parts = _sentences(text)
    spots = [0] + [i for i in range(1, len(parts) - 1) if not _LEANS_BACK.match(parts[i])]
    parts.insert(rng.pick(spots), sentence)
    return " ".join(parts)


def _add_note(text: str, note: str) -> str:
    parts = _sentences(text)
    parts.insert(len(parts) - 1, note)
    return " ".join(parts)


# --------------------------------------------------------------------------------------------------- render
def render(schema: Schema, template: tuple[str, str], rng: Rng, level: int) -> Example:
    tid, text = template
    env = sample(schema, rng, level)
    names = rng.sample(NAMES, 4)
    pool = [g for g in GOODS if g[2] in POOLS.get(schema.id, SMALL)]
    item, items, category = rng.pick(pool)
    item2, items2, _ = rng.pick([g for g in pool if g[2] == category and g[0] != item])
    container, containers = rng.pick(CONTAINERS)
    place = rng.pick(PLACES_FOR[category])
    ents = {"name": names[0], "name2": names[1], "name3": names[2], "item": item, "items": items, "item2": item2,
            "items2": items2, "container": container, "containers": containers, "place": place}
    shown = {n: slot_text(schema, n, env[n], env) for n in schema.shown}
    instr = fill(text, {**ents, **shown})
    instr = instr[0].upper() + instr[1:]
    if schema.note:
        instr = _add_note(instr, schema.note)
    tags = ["word_problem"]
    if level >= 4:
        dgoods = rng.pick([g for g in GOODS if g[1] not in (items, items2) and g[2] != "big"])
        sent, lo, hi = rng.pick(DISTRACTORS)
        sent = sent.format(dname=names[3], d=rng.randint(lo, hi), ditems=dgoods[1], dplace=rng.pick(PLACES))
        instr = _insert_distractor(instr, sent, rng)
        tags.append("distractor")

    ans_v = env[schema.answer]
    unit = schema.unit
    if unit == "items":
        unit_word = item if ans_v == 1 else items
    elif unit.startswith("word:"):
        unit_word = unit[5:] if ans_v != 1 else unit[5:].rstrip("s")
    else:
        unit_word = ""
    lines = []
    for var, expr, label in schema.steps:
        lab = label.format(**ents, **{k: fmt(v) for k, v in env.items()})
        lab = lab[0].upper() + lab[1:]
        uw = unit_word or "of them"
        lines.append(step_line(lab, var, expr, env, uw if var == schema.answer else "of them", schema.slots))
    if unit == "money":
        answer = fmt_money(ans_v)
    elif unit == "plain":
        answer = fmt(ans_v)
    else:
        answer = f"{fmt(ans_v)} {unit_word}"
        tags.append("integer_answer")
    av = fmt(ans_v)
    check = f"{expand(schema, schema.answer, env)} == {lit(ans_v)}"
    key = "word|" + schema.id + "|" + "|".join(f"{k}={fmt(env[k])}" for k in schema.shown)
    return Example(instr, lines, answer, av, "word_problems", "word_" + schema.id, level, check, key, tid, tags)
