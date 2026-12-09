"""Second, independent answer key: re-derive every answer from the QUESTION TEXT alone and compare.

The verifier checks that the working is right and leads to the stated answer. This checks that the stated answer is
the answer to the question. It shares no math with the generators: it reads the rendered question, and every formula
here was written from the English. Word-problem wording templates are used only to find which number is which.

    python tools/oracle.py build/v2 --workers 4 [--time-budget 400]     # every row; run again until it finishes

Exit code 0 clean, 1 mismatches or unreadable questions, 3 time budget ran out.
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import multiprocessing as mp
import operator
import os
import re
import sys
import time
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arsynth.words.render import DISTRACTORS, load_templates  # noqa: E402  (wording only)
from arsynth.words.schemas import BY_ID  # noqa: E402  (slot names and kinds only)


class Unreadable(Exception):
    pass


NUM = r"\d+(?:\.\d+)?"
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: lambda a, b: a ** int(b)}


def show(x: F) -> str:
    """Canonical form: integer, exact decimal if it terminates, otherwise a/b."""
    if x.denominator == 1:
        return str(x.numerator)
    d = x.denominator
    twos = fives = 0
    while d % 2 == 0:
        d //= 2
        twos += 1
    while d % 5 == 0:
        d //= 5
        fives += 1
    if d != 1:
        return f"{x.numerator}/{x.denominator}"
    places = max(twos, fives)
    scaled = abs(x.numerator) * 10 ** places // x.denominator
    s = str(scaled).rjust(places + 1, "0")
    return ("-" if x < 0 else "") + s[:-places] + "." + s[-places:]


def evaluate(expr: str, env: dict | None = None) -> F:
    """Exact value of + - * / ^ and brackets. Walks the syntax tree; nothing is executed."""
    s = expr.replace("×", "*").replace("÷", "/").replace("−", "-").replace("^", "**")
    literals: list[F] = []

    def hold(m):
        literals.append(F(m.group(0)))
        return f"_{len(literals) - 1}"

    s = re.sub(r"(?<![\w.])" + NUM, hold, s)

    def walk(n):
        if isinstance(n, ast.Expression):
            return walk(n.body)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](walk(n.left), walk(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -walk(n.operand)
        if isinstance(n, ast.Name):
            if n.id.startswith("_"):
                return literals[int(n.id[1:])]
            if env and n.id in env:
                return env[n.id]
        raise Unreadable(f"expression {expr!r}")

    try:
        return walk(ast.parse(s.strip(), mode="eval"))
    except SyntaxError:
        raise Unreadable(f"expression {expr!r}") from None


def nums(q: str) -> list[F]:
    return [F(x) for x in re.findall(r"(?<![\d.])-?" + NUM, q)]


def unsigned(q: str) -> list[F]:
    return [F(x) for x in re.findall(NUM, q)]


def one(pattern: str, q: str) -> re.Match:
    m = re.search(pattern, q, re.I)
    if not m:
        raise Unreadable("no match")
    return m


# ------------------------------------------------------------------------------------------------ math skills
def s_addition(q):
    return show(sum(nums(q)))


def s_subtraction(q):
    a, b = nums(q)[:2]
    if re.match(r"subtract |what do you get when you subtract ", q, re.I) or " less than " in q:
        return show(b - a)
    if " minus " in q:
        return show(a - b)
    m = one(rf"({NUM}) - (-?{NUM})", q)
    return show(F(m.group(1)) - F(m.group(2)))


def s_multiplication(q):
    a, b = unsigned(q)[:2]
    return show(a * b)


def s_division(q):
    a, b = unsigned(q)[:2]
    if q.startswith("How many times does"):
        a, b = b, a
    if "remainder" in q:
        return f"{a // b} remainder {show(a % b)}"
    return show(a / b)


def _expression(q: str) -> str:
    m = one(r"[(\-]*\d[\d\s+\-×÷^()]*[\d)]", q)
    return m.group(0)


def s_expression(q):
    return show(evaluate(_expression(q)))


def _value(token: str) -> F:
    token = token.strip()
    if token.endswith("%"):
        return F(token[:-1]) / 100
    return F(token)


ITEM = r"-?\d+(?:\.\d+)?(?:/\d+)?%?"


def s_comparison(q):
    items = re.findall(ITEM, q)
    values = [_value(i) for i in items]
    order = None
    if re.search(r"least to greatest|smallest to largest|increasing|ascending", q):
        order = False
    elif re.search(r"greatest to least|largest to smallest|decreasing|descending", q):
        order = True
    if order is not None:
        if len(set(values)) != len(values):
            raise Unreadable("ordering has equal values")
        return ", ".join(i for _, i in sorted(zip(values, items), reverse=order))
    a, b = values[:2]
    if a == b:
        raise Unreadable("comparison of equal values")
    if q.startswith("Is "):
        big = re.search(r"greater than|larger than", q)
        return "Yes" if (a > b if big else a < b) else "No"
    want_big = re.search(r"bigger|larger|greater", q)
    return items[0] if (a > b) == bool(want_big) else items[1]


def s_rounding(q):
    n = unsigned(q)[0] if not q.startswith("Round") else F(one(rf"Round ({NUM})", q).group(1))
    if m := re.search(r"nearest (ten|hundred|thousand)", q):
        step = F({"ten": 10, "hundred": 100, "thousand": 1000}[m.group(1)])
    else:
        step = F(1, 10 ** int(one(r"(\d+) decimal place", q).group(1)))
    return show(math.floor(n / step + F(1, 2)) * step)


def s_fraction_simplify(q):
    a, b = one(r"(\d+)/(\d+)", q).groups()
    return show_fraction(F(int(a), int(b)))


def show_fraction(x: F) -> str:
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def s_fraction_expression(q):
    # every written number (mixed "6 5/8", fraction or whole, maybe signed) is one value
    values: dict[str, F] = {}

    def hold(m):
        sign, whole, num, den, plain = m.groups()
        if plain is not None:
            v = F(int(plain))
        else:
            v = F(int(whole or 0)) + F(int(num), int(den))
        name = f"v{len(values)}"
        values[name] = -v if sign else v
        return name

    marked = re.sub(r"(?<![\w.])(-)?(?:(?:(\d+) )?(\d+)/(\d+)|(\d+))(?![\w.]\d)", lambda m: hold(m), q)
    chains = re.findall(r"\(?v\d+\)?(?: ?[+\-×÷] ?\(?v\d+\)?)+", marked)
    if len(chains) != 1:
        raise Unreadable("cannot find the expression")
    expr = chains[0]
    return show_fraction(evaluate(expr, values))


def s_fraction_of(q):
    a, b, n = one(r"(\d+)/(\d+) of (\d+)", q).groups()
    return show(F(int(a), int(b)) * int(n))


def s_percent_of(q):
    p, n = unsigned(q)[:2]
    return show(p * n / 100)


def s_percent_change(q):
    v = unsigned(q)
    if m := re.search(rf"After an? ({NUM})% (increase|decrease), a value is ({NUM})", q):
        p, x = F(m.group(1)), F(m.group(3))
        return show(x / (1 + p / 100 if m.group(2) == "increase" else 1 - p / 100))
    if m := re.search(rf"A number (increased|decreased) by ({NUM})% gives ({NUM})", q):
        p, x = F(m.group(2)), F(m.group(3))
        return show(x / (1 + p / 100 if m.group(1) == "increased" else 1 - p / 100))
    if "year" in q:
        base, p, years = v[0], v[1], int(v[2])
        return show(base * (1 + p / 100) ** years)
    if "then decrease" in q:
        base, p, r = v[:3]
        return show(base * (1 + p / 100) * (1 - r / 100))
    if re.search(r"percentage change|By what percent", q):
        a, b = v[:2]
        return show((b - a) / a * 100)
    if q.startswith(("Increase", "Decrease")):
        base, p = v[:2]
    elif q.startswith("Find the result of"):
        p, base = v[1], v[0]
    else:
        base, p = v[:2]
    up = re.search(r"increas|rises", q, re.I)
    return show(base * (1 + p / 100 if up else 1 - p / 100))


def s_ratio(q):
    chains = [[int(x) for x in c.split(":")] for c in re.findall(r"\d+(?::\d+)+", q)]
    rest = [int(x) for x in re.findall(r"\d+", re.sub(r"\d+(?::\d+)+", " ", q))]
    if re.search(r"simplest form|Simplify the ratio|Reduce the ratio", q):
        parts = chains[0]
        g = math.gcd(*parts)
        return ":".join(str(p // g) for p in parts)
    if len(chains) == 2:  # A:B and B:C, total given
        (a, b1), (b2, c) = chains
        lcm = math.lcm(b1, b2)
        parts = [a * lcm // b1, lcm, c * lcm // b2]
        return show(F(rest[0] * parts[2], sum(parts)))
    parts = chains[0]
    if "How much do they share in total" in q or "What is the total" in q:
        return show(F(rest[0] * sum(parts), parts[0]))
    if "more than A" in q:
        return show(F(rest[0] * parts[0], parts[1] - parts[0]))
    if "difference" in q:
        return show(F(rest[0] * min(parts), abs(parts[0] - parts[1])))
    index = {"first": 0, "second": 1, "third": 2}[one(r"(first|second|third) (?:part|share)", q).group(1)]
    return show(F(rest[0] * parts[index], sum(parts)))


def s_powers_roots(q):
    v = [int(x) for x in re.findall(r"\d+", q)]
    if "√" in q or "square root" in q:
        r = math.isqrt(v[0])
        if r * r != v[0]:
            raise Unreadable("not a square")
        return str(r)
    if "∛" in q or "cube root" in q:
        r = round(v[0] ** (1 / 3))
        if r ** 3 != v[0]:
            raise Unreadable("not a cube")
        return str(r)
    if "squared" in q or "square of" in q:
        return str(v[0] ** 2)
    if "cubed" in q or "cube of" in q:
        return str(v[0] ** 3)
    if "×" in q:
        return str(v[0] * v[1])
    return str(v[0] ** v[1])


def s_gcd_lcm(q):
    v = [int(x) for x in re.findall(r"\d+", q)]
    if re.search(r"GCD|greatest common|highest common", q):
        return str(math.gcd(*v))
    if re.search(r"LCM|least common|lowest common|smallest number that both", q):
        return str(math.lcm(*v))
    raise Unreadable("gcd or lcm?")


def s_prime_factorization(q):
    n = int(one(r"\d+", q).group(0))
    out: Counter = Counter()
    p = 2
    while p * p <= n:
        while n % p == 0:
            out[p] += 1
            n //= p
        p += 1
    if n > 1:
        out[n] += 1
    return " × ".join(f"{p}^{e}" if e > 1 else str(p) for p, e in sorted(out.items()))


def _linear(side: str, var_names: list[str]) -> str:
    return re.sub(r"(?<=[\d)])(?=[a-z(])", "*", side)


def s_linear(q):
    found = []
    for letter in "xynktm":
        alone = rf"(?<![A-Za-z]){letter}(?![A-Za-z])"
        pattern = rf"(?:[(\-]|\d|{alone})(?:[\d\s+\-×/()=]|{alone})*(?:\d|\)|{alone})"
        found += [(m.group(0), letter) for m in re.finditer(pattern, q)
                  if m.group(0).count("=") == 1 and re.search(alone, m.group(0))]
    if len(found) != 1:
        raise Unreadable("cannot find the equation")
    eq, v = found[0]
    left, right = (_linear(s, [v]) for s in eq.split("="))
    f = lambda x: evaluate(left, {v: x}) - evaluate(right, {v: x})  # noqa: E731
    f0, f1 = f(F(0)), f(F(1))
    if f1 == f0:
        raise Unreadable("no unique solution")
    root = -f0 / (f1 - f0)
    if f(root) != 0:
        raise Unreadable("not linear")
    return show(root)


def s_system(q):
    eqs = re.findall(r"(-?\d*)([a-z]) ([+-]) (\d*)([a-z]) = (-?\d+)", q)
    if len(eqs) != 2:
        raise Unreadable("need two equations")
    rows = []
    for a, x, op, b, y, c in eqs:
        ca = F({"": 1, "-": -1}.get(a, a))
        cb = F(b or 1) * (1 if op == "+" else -1)
        rows.append((ca, cb, F(c), x, y))
    (a1, b1, c1, x, y), (a2, b2, c2, x2, y2) = rows
    det = a1 * b2 - a2 * b1
    if (x, y) != (x2, y2) or det == 0:
        raise Unreadable("system has no unique solution")
    return f"{x} = {show((c1 * b2 - c2 * b1) / det)}, {y} = {show((a1 * c2 - a2 * c1) / det)}"


def s_substitution(q):
    env = {v: F(int(n)) for v, n in re.findall(r"\b([a-z]) = (-?\d+)", q)}
    if not env:
        raise Unreadable("no values")
    letters = "".join(env)
    body = re.sub(r"\b[a-z] = -?\d+", " ", q)
    term = rf"(?:\d*(?:[{letters}](?:\^\d+)?)+(?![a-z])|\d+)"
    found = [m.group(0) for m in re.finditer(rf"(?<![A-Za-z])-?{term}(?: [+\-] {term})*", body)
             if re.search(rf"[{letters}]", m.group(0))]
    if not found:
        raise Unreadable("no expression")
    expr = max(found, key=len)
    expr = re.sub(r"(?<=[\da-z])(?=[a-z])", "*", expr)
    return show(evaluate(expr, env))


def _next_terms(xs: list[int]) -> set[int]:
    """Every standard rule that fits all given terms; more than one answer means the question is ambiguous."""
    d = [b - a for a, b in zip(xs, xs[1:])]
    out = set()
    if len(set(d)) == 1:
        out.add(xs[-1] + d[0])
    if all(x != 0 for x in xs) and len({F(b, a) for a, b in zip(xs, xs[1:])}) == 1:
        out.add(int(xs[-1] * F(xs[1], xs[0])))
    dd = [b - a for a, b in zip(d, d[1:])]
    if len(xs) >= 4 and len(set(dd)) == 1 and dd[0] != 0:
        out.add(xs[-1] + d[-1] + dd[0])
    if len(xs) >= 4 and all(xs[i] == xs[i - 1] + xs[i - 2] for i in range(2, len(xs))):
        out.add(xs[-1] + xs[-2])
    if not out and len(xs) >= 5:  # two operations taking turns: +a then ×b, or the other way round
        steps = list(zip(xs, xs[1:]))
        for add_at in (0, 1):
            adds = {b - a for i, (a, b) in enumerate(steps) if i % 2 == add_at}
            muls = {F(b, a) for i, (a, b) in enumerate(steps) if i % 2 != add_at and a != 0}
            if len(adds) == 1 and len(muls) == 1:
                nxt = xs[-1] + next(iter(adds)) if len(steps) % 2 == add_at else xs[-1] * next(iter(muls))
                out.add(int(nxt))
    return out


def s_sequences(q):
    listing = one(r"(-?\d+(?:, -?\d+){2,}), \.\.\.", q).group(1)
    xs = [int(x) for x in listing.split(", ")]
    d = [b - a for a, b in zip(xs, xs[1:])]
    if m := re.search(r"(\d+)(?:st|nd|rd|th) term", q):
        n = int(m.group(1))
        dd = {b - a for a, b in zip(d, d[1:])}
        if len(dd) != 1:
            raise Unreadable("no nth-term rule")
        k = dd.pop()
        return str(xs[0] + (n - 1) * d[0] + k * (n - 1) * (n - 2) // 2)
    if m := re.search(r"first (\d+) terms", q):
        n = int(m.group(1))
        if len(set(d)) != 1:
            raise Unreadable("sum of a non-arithmetic sequence")
        return str(n * (2 * xs[0] + (n - 1) * d[0]) // 2)
    out = _next_terms(xs)
    if len(out) != 1:
        raise Unreadable(f"{len(out)} rules fit")
    return str(out.pop())


def s_statistics(q):
    if "mode" in q or "median" in q or "range" in q:
        xs = sorted(nums(q.split("of", 1)[1]))
        if "mode" in q:
            top = Counter(xs).most_common(2)
            if len(top) > 1 and top[0][1] == top[1][1]:
                raise Unreadable("two modes")
            return show(top[0][0])
        if "median" in q:
            n = len(xs)
            return show(xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2)
        return show(xs[-1] - xs[0])
    if m := re.search(rf"mean of (\d+) numbers is ({NUM})\. \d+ of them are (.*?)\. What", q) or \
            re.search(rf"(\d+) numbers have an average of ({NUM})\. If \d+ of them are (.*?), what", q):
        return show(F(m.group(1)) * F(m.group(2)) - sum(nums(m.group(3))))
    if re.search(r"all \d+", q):  # combined mean of groups: (size, mean) pairs, then the stated total
        v = unsigned(q)
        pairs = v[:-1] if len(v) % 2 else v
        sizes, means = pairs[0::2], pairs[1::2]
        total = int(one(r"all (\d+)", q).group(1))
        if sum(sizes) != total:
            raise Unreadable("group sizes do not add to the stated total")
        return show(sum(n * m for n, m in zip(sizes, means)) / total)
    xs = nums(q)
    return show(sum(xs) / len(xs))


# unit name -> (kind, size in the smallest unit of that kind)
UNITS = {"millimeter": ("len", F(1)), "centimeter": ("len", F(10)), "meter": ("len", F(1000)),
         "kilometer": ("len", F(1000000)), "inch": ("imp", F(1)), "foot": ("imp", F(12)), "yard": ("imp", F(36)),
         "gram": ("mass", F(1)), "kilogram": ("mass", F(1000)), "ton": ("mass", F(1000000)),
         "milliliter": ("vol", F(1)), "liter": ("vol", F(1000)), "second": ("time", F(1)), "minute": ("time", F(60)),
         "hour": ("time", F(3600)), "day": ("time", F(86400)), "week": ("time", F(604800))}


def _unit(word: str) -> str:
    word = {"feet": "foot", "inches": "inch"}.get(word, word)
    if word not in UNITS:
        word = word[:-1] if word.endswith("s") else word
    if word not in UNITS:
        raise Unreadable(f"unit {word!r}")
    return word


UNIT_WORD = r"\b(millimeters?|centimeters?|kilometers?|meters?|inch(?:es)?|foot|feet|yards?|kilograms?|grams?|tons?|milliliters?|liters?|seconds?|minutes?|hours?|days?|weeks?)\b"


def s_units(q):
    if m := re.search(r"(\d+) (?:km/h|kilometers per hour).*?(\d+) seconds", q):
        return show(F(int(m.group(1)) * 1000, 3600) * int(m.group(2)))
    if m := re.search(r"(\d+) (?:mL of water|milliliters) every (\d+) seconds.*?in (\d+) minutes", q):
        ml, sec, mins = (int(x) for x in m.groups())
        return show(F(mins * 60, sec) * ml / 1000)
    if q.startswith("Add "):
        parts = re.findall(rf"(\d+) {UNIT_WORD}", q)
        (a1, big), (r1, small), (a2, _), (r2, _) = parts[:4]
        big, small = _unit(big), _unit(small)
        k = UNITS[big][1] / UNITS[small][1]
        tot = (int(a1) + int(a2)) * k + int(r1) + int(r2)
        quot, rem = divmod(int(tot), int(k))

        def plural(u, n):
            return u if n == 1 else {"foot": "feet", "inch": "inches"}.get(u, u + "s")

        return f"{quot} {plural(big, quot)} {rem} {plural(small, rem)}"
    m = one(rf"({NUM}) {UNIT_WORD}", q)
    x, source = F(m.group(1)), _unit(m.group(2))
    others = [_unit(w) for w in re.findall(UNIT_WORD, q[:m.start()] + " " + q[m.end():])]
    if not others:
        raise Unreadable("no target unit")
    target = others[0]
    if UNITS[source][0] != UNITS[target][0]:
        raise Unreadable("units of different kinds")
    return show(x * UNITS[source][1] / UNITS[target][1])


def s_clock(q):
    times = [int(h) * 60 + int(m) for h, m in re.findall(r"\b(\d{1,2}):(\d{2})\b", q)]

    def hm(n, word):
        return f"{n} {word}{'' if n == 1 else 's'}"

    if len(times) == 2:
        diff = times[1] - times[0]
        h, m = divmod(diff, 60)
        return f"{hm(h, 'hour')} {hm(m, 'minute')}"
    h = re.search(r"(\d+) (?:hours?|h)\b", q)
    m = re.search(r"(\d+) (?:minutes?|min)\b", q)
    end = times[0] + (int(h.group(1)) * 60 if h else 0) + (int(m.group(1)) if m else 0)
    if end >= 24 * 60:
        raise Unreadable("past midnight")
    return f"{end // 60}:{end % 60:02d}"


MATH = {
    "addition": s_addition, "subtraction": s_subtraction, "multiplication": s_multiplication, "division": s_division,
    "signed_numbers": s_expression, "order_of_operations": s_expression, "comparison": s_comparison,
    "rounding": s_rounding, "fraction_simplify": s_fraction_simplify, "fraction_add_sub": s_fraction_expression,
    "fraction_mul_div": s_fraction_expression, "fraction_of_quantity": s_fraction_of, "percent_of": s_percent_of,
    "percent_change": s_percent_change, "ratio": s_ratio, "powers_roots": s_powers_roots, "gcd_lcm": s_gcd_lcm,
    "prime_factorization": s_prime_factorization, "linear_equation": s_linear, "system_2x2": s_system,
    "substitution": s_substitution, "sequences": s_sequences, "statistics": s_statistics, "unit_conversion": s_units,
    "clock_time": s_clock,
}


# ------------------------------------------------------------------------------------------------ word problems
def _ceil(x: F) -> F:
    return F(-((-x.numerator) // x.denominator))


def _floor(x: F) -> F:
    return F(x.numerator // x.denominator)


# written from the English of each problem type; percentages arrive as fractions of 1
WORD = {
    "combine": lambda v: v["a"] + v["b"],
    "take_away": lambda v: v["a"] - v["b"],
    "groups": lambda v: v["n"] * v["k"],
    "share": lambda v: v["total"] / v["n"],
    "compare": lambda v: abs(v["a"] - v["b"]),
    "buy_cost": lambda v: v["q"] * v["p"],
    "groups_plus": lambda v: v["n"] * v["k"] + v["extra"],
    "change_due": lambda v: v["paid"] - v["q"] * v["p"],
    "combine_share_left": lambda v: (v["a"] + v["b"]) % v["n"],
    "sold_restock": lambda v: v["a"] - v["b"] + v["c"],
    "distance_two_legs": lambda v: v["s1"] * v["t1"] + v["s2"] * v["t2"],
    "two_items_change": lambda v: v["paid"] - v["q1"] * v["p1"] - v["q2"] * v["p2"],
    "discount_qty": lambda v: v["q"] * v["p"] * (1 - v["pct"]),
    "wage_week": lambda v: v["r"] * v["h"] * v["d"] - v["s"],
    "percent_sold_remaining": lambda v: v["n"] * v["k"] * (1 - v["pct"]),
    "fraction_spent": lambda v: v["m"] * (1 - v["f1"]) * (1 - v["f2"]),
    "ages": lambda v: v["b"] + (v["b"] + v["x"]) + v["k"] * (v["b"] + v["x"]),
    "recipe_packs": lambda v: _ceil(v["g"] / v["s"] * v["t"] / v["pack"]),
    "five_people_share": lambda v: (v["a"] + v["k"] * v["a"] + (v["k"] * v["a"] - v["f"])) / 3,
    "fuel_trip": lambda v: (v["dist"] / 100 * v["use"] * v["price"] + v["toll"]) / v["ppl"],
    "savings_weeks": lambda v: _ceil((v["price"] * (1 + v["tax"]) - v["have"]) / v["save"]),
    "bus_trip": lambda v: _ceil((v["st"] + v["ad"]) / v["cap"]) * v["bus"] + (v["st"] + v["ad"]) * v["entry"],
    "factory_boxes": lambda v: _floor(v["rate"] * v["hrs"] * v["days"] * (1 - v["bad"]) / v["box"]),
    "inventory_month": lambda v: _ceil(((v["start"] + v["k"] * v["n"]) * (1 - v["pct"]) + v["ret"]) / v["shelf"]),
    "overtime_pay": lambda v: (v["r"] * v["reg"] + v["r"] * F(3, 2) * v["ot"]) * (1 - v["ded"]) * v["sv"],
    "garden_plants": lambda v: v["l"] * (v["w"] - v["pw"]) * v["dens"] * v["price"] * (1 - v["disc"]),
    "bill_split": lambda v: (v["q1"] * v["p1"] + v["q2"] * v["p2"] + v["q3"] * v["p3"]) * (1 + v["tip"]) / v["ppl"],
    "trip_budget": lambda v: v["budget"] - (v["nights"] * v["room"] + v["meal"] * v["ppl"] * v["nights"]
                                            + v["ticket"] * v["ppl"]),
    "bakery_profit": lambda v: (v["b"] * v["k"] * (v["pct"] + (1 - v["pct"]) * v["f"])) * v["price"]
                               - v["b"] * v["k"] * v["cost"],
    "phone_plans": lambda v: (v["fa"] + v["ga"] * v["use"]) * v["mo"]
                             - ((v["fb"] + v["gb"] * v["use"]) * v["mo"] + v["setup"]),
}

_regex_cache: dict[str, tuple] = {}
_templates: dict[str, tuple] | None = None
_DISTRACTOR_RE = []
for _s, _lo, _hi in DISTRACTORS:
    _p = re.escape(_s)
    for _k, _r in (("dname", r"[^ .]+(?: [^ .]+)?"), ("d", r"\d+"), ("ditems", r"[^.]+?"), ("dplace", r"[^.]+?")):
        _p = _p.replace(re.escape("{" + _k + "}"), _r)
    _DISTRACTOR_RE.append(re.compile(_p + r" ?", re.I))


def _template_regex(tid: str):
    global _templates
    if _templates is None:
        _templates = {t_id: (sid, text) for sid, items in load_templates().items() for t_id, text in items}
    if tid not in _regex_cache:
        sid, text = _templates[tid]
        schema = BY_ID[sid]
        out, pos, slots = [], 0, []
        for m in re.finditer(r"\{(\w+)\}", text):
            literal = text[pos:m.start()]
            article = re.search(r"\b[Aa]n? $", literal)
            if article:
                out.append(re.escape(literal[:article.start()]) + r"an? ")
            else:
                out.append(re.escape(literal))
            key = m.group(1)
            if key in schema.shown:
                slot = schema.slots[key]
                kind = slot.kind if slot.kind != "derived" else schema.kinds.get(key, "count")
                body = {"money": rf"\$({NUM})", "pct": rf"({NUM})%", "frac": r"(\d+/\d+)"}.get(kind, rf"({NUM})")
                slots.append((key, kind))
                out.append(body)
            else:
                out.append(r"[^.?!$0-9]+?")  # a name or object never holds a number
            pos = m.end()
        out.append(re.escape(text[pos:]))
        _regex_cache[tid] = (sid, re.compile("".join(out), re.I), slots, schema.note)
    return _regex_cache[tid]


def solve_word(q: str, tid: str, level: int) -> str:
    sid, pattern, slots, note = _template_regex(tid)
    if note:
        if note not in q:
            raise Unreadable("rule sentence missing")
        q = q.replace(note + " ", "", 1)
    m = None
    if level >= 4:  # these rows carry one irrelevant sentence: take it out first
        for d in _DISTRACTOR_RE:
            for hit in d.finditer(q):
                m = m or pattern.fullmatch((q[:hit.start()] + q[hit.end():]).strip())
    m = m or pattern.fullmatch(q)
    if not m:
        raise Unreadable(f"does not match template {tid}")
    values: dict[str, F] = {}
    for (key, kind), raw in zip(slots, m.groups()):
        value = F(raw) / 100 if kind == "pct" else F(raw)
        if values.setdefault(key, value) != value:
            raise Unreadable(f"{key} stated twice with different values")
    return show(WORD[sid](values))


def solve(skill: str, instruction: str, template_id: str, level: int) -> str:
    if skill.startswith("word_"):
        return solve_word(instruction, template_id, level)
    return MATH[skill](instruction)


# ------------------------------------------------------------------------------------------------ running it
def same(got: str, theirs: str) -> bool:
    """Identical text, or the same single number written differently (53/2 and 26.5)."""
    if got == theirs:
        return True
    try:
        return F(got) == F(theirs)
    except (ValueError, ZeroDivisionError):
        return False


def check_rows(rows) -> tuple[int, list, Counter]:
    bad, counts = [], Counter()
    n = 0
    for r in rows:
        n += 1
        try:
            got = solve(r["skill"], r["instruction"], r["template_id"], r["level"])
        except (Unreadable, ZeroDivisionError, ValueError, KeyError, IndexError, AttributeError) as e:
            got = f"UNREADABLE {type(e).__name__}: {e}"
        if not same(got, r["answer_value"]):
            counts[r["skill"]] += 1
            if counts[r["skill"]] <= 3:
                bad.append({"skill": r["skill"], "level": r["level"], "q": r["instruction"],
                            "theirs": r["answer_value"], "oracle": got, "tid": r["template_id"]})
    return n, bad, counts


COLUMNS = ["skill", "level", "instruction", "answer_value", "template_id"]


def check_file(args) -> str:
    path, part = args
    import pyarrow.parquet as pq

    f = Path(path)
    total, bad, counts = 0, [], Counter()
    for batch in pq.ParquetFile(f).iter_batches(10_000, columns=COLUMNS):
        n, b, c = check_rows(batch.to_pylist())
        total += n
        bad += b if len(bad) < 60 else []
        counts.update(c)
    out = {"size": f.stat().st_size, "rows": total, "bad": bad[:60], "counts": counts}
    tmp = Path(part).with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, part)
    return f"{f.name}: {total:,} rows, {sum(counts.values())} mismatched or unreadable"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--time-budget", type=float)
    args = ap.parse_args()
    files = sorted(Path(args.root, "parquet").glob("*.parquet"))
    if not files:
        raise SystemExit(f"no parquet files in {args.root}")
    parts = Path(args.root, "oracle")
    parts.mkdir(exist_ok=True)

    def part_of(f):
        return parts / f"{f.name}.json"

    def fresh(f):
        return part_of(f).exists() and json.loads(part_of(f).read_text(encoding="utf-8"))["size"] == f.stat().st_size

    todo = [(str(f), str(part_of(f))) for f in files if not fresh(f)]
    t0 = time.time()
    if todo:
        with mp.get_context("spawn").Pool(args.workers) as pool:
            running, queue, started = [], list(todo), 0
            while queue or running:
                while queue and len(running) < args.workers and (
                        started < args.workers or not args.time_budget or time.time() - t0 < args.time_budget):
                    running.append(pool.apply_async(check_file, (queue.pop(0),)))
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
    left = sum(not fresh(f) for f in files)
    if left:
        print(f"unfinished: {left} of {len(files)} shards left; run again to continue")
        sys.exit(3)
    total, counts, examples = 0, Counter(), []
    for f in files:
        d = json.loads(part_of(f).read_text(encoding="utf-8"))
        total += d["rows"]
        counts.update(d["counts"])
        examples += d["bad"]
    summary = {"rows": total, "disagreements": sum(counts.values()), "by_skill": dict(counts.most_common())}
    (parts / "report.json").write_text(json.dumps({**summary, "examples": examples[:300]}, indent=1, ensure_ascii=False),
                                       encoding="utf-8")
    print(json.dumps(summary, indent=1))
    sys.exit(1 if counts else 0)


if __name__ == "__main__":
    main()
