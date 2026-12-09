"""Fractions.

  fraction_simplify     L1 n,d <= 20 | L2 <= 100 | L3 3-4 digits (Euclid) | L4 5-6 digits (Euclid)
  fraction_add_sub      L2 like denominators | L3 unlike, d <= 12 | L4 unlike d <= 30, mixed numbers, negatives
                        L5 three terms, d <= 40, mixed numbers and negatives
  fraction_mul_div      L2 proper, d <= 10 | L3 x and ÷, d <= 15 | L4 mixed numbers | L5 chains of 3 with negatives
  fraction_of_quantity  L1 unit fraction of <= 2 digits | L2 a/b of 2-3 digits | L3 a/b of 4 digits
                        L4 a/b of 5-6 digits (long division)
"""
from __future__ import annotations

import math
from fractions import Fraction

from ..core import Example, Rng, fmt_frac
from ..scratch import long_div, long_mul, simplify_lines
from .arithmetic import Retry
from .base import Skill, phrase

FAM = "fractions"


def fs(x: Fraction) -> str:
    return fmt_frac(x)


def fparen(x: Fraction) -> str:
    """Bracket negatives and non-integers so the line reads unambiguously (2/3 ÷ 3/4 -> (2/3) ÷ (3/4))."""
    s = fs(x)
    return f"({s})" if x < 0 or x.denominator != 1 else s


def mixed(x: Fraction) -> str:
    """Human mixed-number form for instructions, e.g. 2 1/3 or -1 3/4."""
    if x.denominator == 1 or abs(x) < 1:
        return fs(x)
    sign = "-" if x < 0 else ""
    w, r = divmod(abs(x.numerator), x.denominator)
    return f"{sign}{w} {r}/{x.denominator}"


def _proper(rng: Rng, dmax: int, dmin: int = 2) -> Fraction:
    d = rng.randint(dmin, dmax)
    n = rng.randint(1, d - 1)
    return Fraction(n, d)


# ----------------------------------------------------------------------------------------------- simplify
SIMP = [
    "Simplify {f}.", "Write {f} in lowest terms.", "Reduce the fraction {f} to its simplest form.",
    "What is {f} in simplest form?", "Express {f} in lowest terms.", "Simplify the fraction {f} completely.",
]


def gen_simplify(rng: Rng, level: int) -> Example:
    if level == 1:
        rd = rng.randint(2, 10)
        rn = rng.randint(1, rd - 1)
        g = rng.randint(2, max(2, 20 // rd))
    elif level == 2:
        rd = rng.randint(3, 25)
        rn = rng.randint(1, rd - 1)
        g = rng.randint(2, max(2, 100 // rd))
    elif level == 3:
        rd = rng.randint(10, 200)
        rn = rng.randint(1, rd * 2)
        g = rng.randint(7, max(8, 9999 // rd))
    else:
        rd = rng.randint(100, 3000)
        rn = rng.randint(1, rd * 2)
        g = rng.randint(30, max(31, 999999 // rd))
    if math.gcd(rn, rd) != 1 or rn % rd == 0:
        raise Retry
    n, d = rn * g, rd * g
    if level <= 2 and max(n, d) > (20 if level == 1 else 100):
        raise Retry
    lines, a, b = simplify_lines(n, d)
    if level >= 3 and len(lines) < (3 if level == 3 else 6):
        raise Retry
    instr, pid = phrase(rng, "fraction_simplify", SIMP, f=f"{n}/{d}")
    ans = f"{a}/{b}"
    return Example(instr, lines, ans, ans, FAM, "fraction_simplify", level,
                   f"{n}/{d} == {a}/{b} and gcd({a}, {b}) == 1", f"fsimp|{n}|{d}", pid)


# ----------------------------------------------------------------------------------------------- add / sub
ADDSUB = [
    "What is {e}?", "Calculate {e}.", "Work out {e}. Give your answer in lowest terms.", "Evaluate {e}.",
    "Simplify {e}.", "Find {e}, writing the answer as a fraction in simplest form.", "Compute {e}.",
]


def _to_improper_lines(x: Fraction, shown: str) -> list[str]:
    if shown == fs(x):
        return []
    w, r = divmod(abs(x.numerator), x.denominator)
    sign = "-" if x < 0 else ""
    return [f"Convert {shown} to an improper fraction: {w} × {x.denominator} + {r} = {abs(x.numerator)}, "
            f"so it is {sign}{abs(x.numerator)}/{x.denominator}"]


def _lcd_lines(ds: list[int]) -> tuple[list[str], int]:
    L = 1
    for d in ds:
        L = L * d // math.gcd(L, d)
    uniq = sorted(set(ds))
    if len(uniq) == 1:
        return [], L
    parts = " and ".join(f"{d} × {L // d} = {L}" for d in uniq)
    return [f"Find a common denominator: {parts}, so use {L}"], L


def _finish(n: int, d: int, euclid: bool = False) -> tuple[list[str], Fraction]:
    lines, a, b = simplify_lines(n, d, euclid)
    return lines, Fraction(a, b)


def gen_add_sub(rng: Rng, level: int) -> Example:
    if level == 2:
        d = rng.randint(3, 12)
        a, b = Fraction(rng.randint(1, d - 1), d), Fraction(rng.randint(1, d - 1), d)
        terms, ops = [a, b], [rng.pick("+-")]
    elif level == 3:
        terms, ops = [_proper(rng, 30), _proper(rng, 30)], [rng.pick("+-")]
    elif level == 4:
        terms = [_proper(rng, 30) + rng.randint(0, 9), _proper(rng, 30) + rng.randint(0, 9)]
        ops = [rng.pick("+-")]
    else:
        terms = [_proper(rng, 40) + rng.randint(0, 9) for _ in range(3)]
        terms = [t if rng.chance(0.7) else -t for t in terms]
        ops = [rng.pick("+-") for _ in range(2)]
    if level <= 3 and ops[0] == "-" and terms[0] < terms[1]:
        terms.reverse()
    if level >= 3 and len({t.denominator for t in terms}) == 1:
        raise Retry
    shown = [mixed(t) if level >= 4 else fs(t) for t in terms]
    expr = shown[0] + "".join(f" {o} {('(' + s + ')') if s.startswith('-') else s}" for o, s in zip(ops, shown[1:]))
    lines = []
    for t, s in zip(terms, shown):
        lines += _to_improper_lines(t, s)
    lcd_l, L = _lcd_lines([t.denominator for t in terms])
    lines += lcd_l
    nums = []
    for t in terms:
        k = L // t.denominator
        if k != 1:
            lines.append(f"{fparen(t)} = ({t.numerator} × {k})/({t.denominator} × {k}) = {t.numerator * k}/{L}")
        nums.append(t.numerator * k)
    num_expr = str(nums[0]) + "".join(f" {o} {('(' + str(n) + ')') if n < 0 else n}" for o, n in zip(ops, nums[1:]))
    total = nums[0]
    for o, n in zip(ops, nums[1:]):
        total = total + n if o == "+" else total - n
    lines.append(f"Combine the numerators over {L}: ({num_expr})/{L} = {total}/{L}")
    fin, value = _finish(total, L)
    lines += fin
    ans = fs(value)
    lines.append(" ".join([fparen(terms[0])] + [f"{o} {fparen(t)}" for o, t in zip(ops, terms[1:])]) + f" = {ans}")
    instr, pid = phrase(rng, "fraction_add_sub", ADDSUB, e=expr)
    check_expr = expr_check(terms, ops)
    tags = (["mixed_number"] if any(" " in s for s in shown) else []) + (["negative"] if value < 0 or any(t < 0 for t in terms) else [])
    return Example(instr, lines, ans, ans, FAM, "fraction_add_sub", level,
                   f"{check_expr} == {ans_lit(value)} and gcd({value.numerator}, {value.denominator}) == 1",
                   f"fadd|{expr}", pid, tags)


def ans_lit(v: Fraction) -> str:
    return f"({fs(v)})"


def expr_check(terms, ops) -> str:
    out = f"({fs(terms[0])})"
    for o, t in zip(ops, terms[1:]):
        out += f" {o} ({fs(t)})"
    return out


# ----------------------------------------------------------------------------------------------- mul / div
MULDIV = [
    "What is {e}?", "Calculate {e}.", "Work out {e} in lowest terms.", "Evaluate {e}.", "Find {e}.",
    "Simplify {e}.", "Compute {e} and simplify the result.",
]


def gen_mul_div(rng: Rng, level: int) -> Example:
    if level == 2:
        terms, ops = [_proper(rng, 10), _proper(rng, 10)], ["×"]
    elif level == 3:
        terms, ops = [_proper(rng, 30), _proper(rng, 30)], [rng.pick(["×", "÷"])]
    elif level == 4:
        terms = [_proper(rng, 15) + rng.randint(1, 9), _proper(rng, 15) + rng.randint(0, 6)]
        ops = [rng.pick(["×", "÷"])]
    else:
        terms = [_proper(rng, 12) + rng.randint(0, 3) for _ in range(3)]
        terms = [t if rng.chance(0.65) else -t for t in terms]
        ops = [rng.pick(["×", "÷"]) for _ in range(2)]
    shown = [mixed(t) if level >= 4 else fs(t) for t in terms]
    expr = shown[0] + "".join(f" {o} {('(' + s + ')') if s.startswith('-') else s}" for o, s in zip(ops, shown[1:]))
    lines = []
    for t, s in zip(terms, shown):
        lines += _to_improper_lines(t, s)
    # turn divisions into multiplication by the reciprocal
    factors = [terms[0]]
    for o, t in zip(ops, terms[1:]):
        factors.append(1 / t if o == "÷" else t)
    if "÷" in ops:
        lhs = " ".join([fparen(terms[0])] + [f"{o} {fparen(t)}" for o, t in zip(ops, terms[1:])])
        rhs = " × ".join(fparen(f) for f in factors)
        lines.append(f"Dividing by a fraction is multiplying by its reciprocal: {lhs} = {rhs}")
    num = math.prod(f.numerator for f in factors)
    den = math.prod(f.denominator for f in factors)
    nexpr = " × ".join(f"({f.numerator})" if f.numerator < 0 else str(f.numerator) for f in factors)
    dexpr = " × ".join(str(f.denominator) for f in factors)
    lines.append(f"Multiply the tops and the bottoms: ({nexpr})/({dexpr}) = {num}/{den}")
    fin, value = _finish(num, den, euclid=level >= 4)
    lines += fin
    ans = fs(value)
    lines.append(" ".join([fparen(terms[0])] + [f"{o} {fparen(t)}" for o, t in zip(ops, terms[1:])]) + f" = {ans}")
    # check by undoing the last operation
    rest = terms[0]
    for o, t in zip(ops[:-1], terms[1:-1]):
        rest = rest * t if o == "×" else rest / t
    undo = "÷" if ops[-1] == "×" else "×"
    before = " ".join([fparen(terms[0])] + [f"{o} {fparen(t)}" for o, t in zip(ops[:-1], terms[1:-1])])
    gives = f", which is the value of {before}" if len(ops) > 1 else ", the number we started with"
    lines.append(f"Check by undoing the last step: {fparen(value)} {undo} {fparen(terms[-1])} = {fs(rest)}{gives}")
    instr, pid = phrase(rng, "fraction_mul_div", MULDIV, e=expr)
    chk = f"({fs(terms[0])})" + "".join(f" {'*' if o == '×' else '/'} ({fs(t)})" for o, t in zip(ops, terms[1:]))
    tags = (["mixed_number"] if any(" " in s for s in shown) else []) + (["negative"] if any(t < 0 for t in terms) else [])
    return Example(instr, lines, ans, ans, FAM, "fraction_mul_div", level,
                   f"{chk} == {ans_lit(value)} and gcd({value.numerator}, {value.denominator}) == 1",
                   f"fmul|{expr}", pid, tags)


# ------------------------------------------------------------------------------------------ of a quantity
OF = [
    "What is {f} of {q}?", "Find {f} of {q}.", "Calculate {f} of {q}.", "Work out {f} of {q}.",
    "How much is {f} of {q}?", "What number is {f} of {q}?",
]


def gen_of_quantity(rng: Rng, level: int) -> Example:
    if level == 1:
        d = rng.randint(2, 9)
        n = 1
        q = d * rng.randint(2, 99 // d)
    else:
        d = rng.randint(3, {2: 9, 3: 16, 4: 40}[level])
        n = rng.randint(2, d - 1)
        if math.gcd(n, d) != 1:
            raise Retry
        lo, hi = {2: (20, 999), 3: (1000, 9999), 4: (10000, 999999)}[level]
        q = d * rng.randint(-(-lo // d), hi // d)
    unit = q // d
    lines = [f"{n}/{d} of {q} means divide {q} into {d} equal parts and take {n} of them."]
    if level >= 3:
        dl, _, _, _ = long_div(q, d)
        lines += dl
    lines.append(f"One part: {q} ÷ {d} = {unit}")
    if n != 1:
        if level >= 3:
            ml = long_mul(unit, n)
            lines += ml[:-1]
        lines.append(f"{n} parts: {unit} × {n} = {unit * n}")
    ans = str(unit * n)
    instr, pid = phrase(rng, "fraction_of_quantity", OF, f=f"{n}/{d}", q=q)
    return Example(instr, lines, ans, ans, FAM, "fraction_of_quantity", level, f"{n}/{d} * {q} == {ans}",
                   f"fof|{n}|{d}|{q}", pid)


SKILLS = [
    Skill("fraction_simplify", FAM, gen_simplify, (1, 2, 3, 4), 0.6, lambda L: {1: 100, 2: 1500}.get(L, 1e9)),
    Skill("fraction_add_sub", FAM, gen_add_sub, (2, 3, 4, 5), 1.0, lambda L: {2: 1500, 3: 6e3}.get(L, 1e9)),
    Skill("fraction_mul_div", FAM, gen_mul_div, (2, 3, 4, 5), 0.8, lambda L: {2: 1e3, 3: 1e4}.get(L, 1e9)),
    Skill("fraction_of_quantity", FAM, gen_of_quantity, (1, 2, 3, 4), 0.6, lambda L: {1: 250, 2: 2e4}.get(L, 1e9)),
]
