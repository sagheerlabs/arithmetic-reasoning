"""Percentages and ratios. All results exact (no silent rounding).

  percent_of      L1 10/20/25/50% of <= 99 | L2 any whole % of 2-3 digits | L3 % of 1-place decimals, 12.5%-style
                  L4 decimal % of 4-6 digit amounts (long multiplication)
  percent_change  L2 +/- 10/20/25/50% | L3 any % change; % change between two values
                  L4 reverse percentage, multiplier method | L5 successive changes and compound growth (2-3 periods)
  ratio           L1 simplify a ratio | L2 share in a:b | L3 a:b:c, or total from one share
                  L4 from the difference between shares | L5 combine a:b and b:c then share
"""
from __future__ import annotations

import math
from fractions import Fraction

from ..core import Example, F, Rng, fmt, lit, article_for
from .arithmetic import Retry, mul_lines
from .base import Skill, phrase

FAM = "percent_ratio"


def _exact_ok(x: Fraction, places: int = 4) -> bool:
    return (x * 10**places).denominator == 1


# ------------------------------------------------------------------------------------------------ percent of
POF = [
    "What is {p}% of {q}?", "Find {p}% of {q}.", "Calculate {p} percent of {q}.", "Work out {p}% of {q}.",
    "How much is {p}% of {q}?", "Determine {p}% of {q}.", "What number is {p}% of {q}?",
]


def gen_percent_of(rng: Rng, level: int) -> Example:
    if level == 1:
        p = F(rng.pick([10, 20, 25, 50]))
        q = F(rng.randint(2, 99))
    elif level == 2:
        p, q = F(rng.randint(1, 99)), F(rng.randint(20, 999))
    elif level == 3:
        if rng.chance(0.5):
            p, q = F(rng.randint(1, 200)), rng.decimal(rng.randint(2, 4), 1)
        else:
            p, q = F(rng.pick([125, 375, 625, 875, 25, 75, 15, 45, 55]), 10), F(rng.randint(100, 9999))
    else:
        p, q = rng.decimal(rng.randint(1, 2), 1), F(rng.randint(1000, 999999))
    res = q * p / 100
    if not _exact_ok(res) or res.denominator > 10**4:
        raise Retry
    lines = [f"{fmt(p)}% of {fmt(q)} means {fmt(q)} × {fmt(p)} ÷ 100."]
    prod = q * p
    if level <= 2:
        lines.append(f"{fmt(q)} × {fmt(p)} = {fmt(prod)}")
    else:
        lines += mul_lines(q, p)
    lines.append(f"Dividing by 100 moves the decimal point two places left: {fmt(prod)} ÷ 100 = {fmt(res)}")
    instr, pid = phrase(rng, "percent_of", POF, p=fmt(p), q=fmt(q))
    return Example(instr, lines, fmt(res), fmt(res), FAM, "percent_of", level,
                   f"{lit(q)} * {lit(p)} / 100 == {lit(res)}", f"pof|{fmt(p)}|{fmt(q)}", pid)


# -------------------------------------------------------------------------------------------- percent change
INC = ["Increase {q} by {p}%.", "What is {q} increased by {p}%?", "A value of {q} rises by {p}%. What is the new value?",
       "Find the result of increasing {q} by {p}%."]
DEC = ["Decrease {q} by {p}%.", "What is {q} decreased by {p}%?", "A value of {q} falls by {p}%. What is the new value?",
       "Find the result of reducing {q} by {p}%."]
CHG = ["A value changes from {a} to {b}. What is the percentage change?",
       "What is the percentage change from {a} to {b}?",
       "By what percent does {a} change when it becomes {b}?"]
REV = ["After a {p}% increase, a value is {x}. What was the original value?",
       "A number increased by {p}% gives {x}. What was the number before the increase?",
       "After a {p}% decrease, a value is {x}. What was the original value?",
       "A number decreased by {p}% gives {x}. What was the number before the decrease?"]
SUCC = ["A value of {q} is increased by {p}% and then decreased by {r}%. What is the final value?",
        "Start with {q}. Increase it by {p}%, then decrease the result by {r}%. What do you get?"]
COMP = ["An amount of {q} grows by {p}% each year for {n} years. What is it worth after {n} years?",
        "A population of {q} increases by {p}% every year. What is it after {n} years?"]


def gen_percent_change(rng: Rng, level: int) -> Example:
    sk = "percent_change"
    if level == 2 or (level == 3 and rng.chance(0.5)):
        p = F(rng.pick([10, 20, 25, 50]) if level == 2 else rng.randint(1, 95))
        q = F(rng.randint(20, 999) if level == 2 else rng.randint(100, 99999))
        up = rng.chance(0.5)
        change = q * p / 100
        if not _exact_ok(change, 2):
            raise Retry
        new = q + change if up else q - change
        word = "increase" if up else "decrease"
        lines = [f"The {word} is {fmt(p)}% of {fmt(q)}: {fmt(q)} × {fmt(p)} ÷ 100 = {fmt(change)}",
                 f"New value: {fmt(q)} {'+' if up else '-'} {fmt(change)} = {fmt(new)}",
                 f"Check with a multiplier: {fmt(q)} × {fmt((100 + p) / 100 if up else (100 - p) / 100)} = {fmt(new)}"]
        instr, pid = phrase(rng, sk, INC if up else DEC, p=fmt(p), q=fmt(q))
        check = f"{lit(q)} * (100 {'+' if up else '-'} {lit(p)}) / 100 == {lit(new)}"
        return Example(instr, lines, fmt(new), fmt(new), FAM, sk, level, check, f"pchg|{q}|{p}|{up}", pid)
    if level == 3:
        pc = F(rng.randint(-90, 200))
        if pc == 0:
            raise Retry
        step = 100 // math.gcd(100, int(100 + pc))
        a = step * rng.randint(max(1, -(-20 // step)), 5000 // step)
        b = F(a) * (100 + pc) / 100
        if b.denominator != 1:
            raise Retry
        c = b - a
        word = "increase" if c > 0 else "decrease"
        lines = [f"Change: {fmt(b)} - {a} = {fmt(c)}",
                 f"Percentage change: {fmt(c)} ÷ {a} × 100 = {fmt(pc)}",
                 f"Check: {a} × (100 + {neg_s(pc)}) ÷ 100 = {fmt(b)}",
                 f"So the percentage change is {fmt(pc)}%, {article_for(fmt(abs(pc)))} {fmt(abs(pc))}% {word}"]
        # signed, so an automatic grader cannot mistake a fall for a rise
        ans = f"{fmt(pc)}% ({article_for(fmt(abs(pc)))} {fmt(abs(pc))}% {word})"
        av = fmt(pc)
        instr, pid = phrase(rng, sk, CHG, a=a, b=fmt(b))
        return Example(instr, lines, ans, av, FAM, sk, level,
                       f"({fmt(b)} - {a}) / {a} * 100 == {lit(pc)}",
                       f"pchgab|{a}|{fmt(b)}", pid)
    if level == 4:
        p = F(rng.randint(1, 60))
        up = rng.chance(0.6)
        mult = (100 + p) / 100 if up else (100 - p) / 100
        orig = F(rng.randint(100, 99999))
        x = orig * mult
        if not _exact_ok(x, 2):
            raise Retry
        pct = 100 + p if up else 100 - p
        lines = [f"After {article_for(fmt(p))} {fmt(p)}% {'increase' if up else 'decrease'}, the value is "
                 f"100 {'+' if up else '-'} {fmt(p)} = {fmt(pct)} percent of the original.",
                 f"So {fmt(pct)}% of the original is {fmt(x)}.",
                 f"1% of the original: {fmt(x)} ÷ {fmt(pct)} = {fmt(x / pct)}",
                 f"100% of the original: {fmt(x / pct)} × 100 = {fmt(orig)}",
                 f"Check: {fmt(orig)} × {fmt(pct)} ÷ 100 = {fmt(x)}",
                 f"The original value was {fmt(orig)}"]
        if not _exact_ok(x / pct, 6):
            raise Retry
        tpl = REV[:2] if up else REV[2:]
        instr, pid = phrase(rng, sk, tpl, p=fmt(p), x=fmt(x))
        lines[-1] = f"The original value: {fmt(x)} ÷ {fmt(pct)} × 100 = {fmt(orig)}"
        return Example(instr, lines, fmt(orig), fmt(orig), FAM, sk, level,
                       f"{lit(orig)} * {fmt(pct)} / 100 == {lit(x)}", f"prev|{fmt(p)}|{fmt(x)}|{up}", pid)
    # level 5
    if rng.chance(0.5):
        p, r = F(rng.randint(5, 60)), F(rng.randint(5, 60))
        q = F(rng.randint(100, 99999))
        m1, m2 = (100 + p) / 100, (100 - r) / 100
        v1 = q * m1
        v2 = v1 * m2
        if not (_exact_ok(v1, 2) and _exact_ok(v2, 4)):
            raise Retry
        lines = [f"Increase by {fmt(p)}%: multiply by (100 + {fmt(p)}) ÷ 100 = {fmt(m1)}",
                 *mul_lines(q, m1)[-1:],
                 f"Decrease by {fmt(r)}%: multiply by (100 - {fmt(r)}) ÷ 100 = {fmt(m2)}",
                 f"{fmt(v1)} × {fmt(m2)} = {fmt(v2)}",
                 f"Overall multiplier: {fmt(m1)} × {fmt(m2)} = {fmt(m1 * m2)}",
                 f"Check: {fmt(q)} × {fmt(m1 * m2)} = {fmt(v2)}",
                 f"The final value is {fmt(q)} × {fmt(m1)} × {fmt(m2)} = {fmt(v2)}"]
        lines[1] = f"{fmt(q)} × {fmt(m1)} = {fmt(v1)}"
        instr, pid = phrase(rng, sk, SUCC, q=fmt(q), p=fmt(p), r=fmt(r))
        return Example(instr, lines, fmt(v2), fmt(v2), FAM, sk, level,
                       f"{lit(q)} * (100 + {fmt(p)}) / 100 * (100 - {fmt(r)}) / 100 == {lit(v2)}",
                       f"psucc|{q}|{p}|{r}", pid)
    p = F(rng.pick([5, 10, 20, 25, 50]))
    n = rng.randint(4, 5)
    m = (100 + p) / 100
    if (m**n * 10**8).denominator != 1:  # keep exact values to at most 8 decimal places
        raise Retry
    base = m.denominator**n
    q = F(base * rng.randint(1, max(1, 10**7 // base)))
    lines = [f"Each year multiply by (100 + {fmt(p)}) ÷ 100 = {fmt(m)}"]
    v = q
    for y in range(1, n + 1):
        lines.append(f"After year {y}: {fmt(v)} × {fmt(m)} = {fmt(v * m)}")
        v = v * m
    lines.append(f"Check with the overall multiplier: {fmt(m)}^{n} = {fmt(m ** n)}")
    lines.append(f"After {n} years: {fmt(q)} × {fmt(m ** n)} = {fmt(v)}")
    if digits_ok(q, 12) is False:
        raise Retry
    instr, pid = phrase(rng, sk, COMP, q=fmt(q), p=fmt(p), n=n)
    return Example(instr, lines, fmt(v), fmt(v), FAM, sk, level,
                   f"{lit(q)} * ((100 + {fmt(p)}) / 100) ** {n} == {lit(v)}", f"pcomp|{q}|{p}|{n}", pid)


def neg_s(x: Fraction) -> str:
    return f"({fmt(x)})" if x < 0 else fmt(x)


def digits_ok(x: Fraction, cap: int) -> bool:
    return len(str(abs(x.numerator) // x.denominator)) <= cap


def _parts(n: int) -> str:
    return "1 part" if n == 1 else f"{n} parts"


# ----------------------------------------------------------------------------------------------------- ratio
RSIMP = ["Simplify the ratio {a}:{b}.", "Write {a}:{b} in its simplest form.", "Reduce the ratio {a}:{b}."]
RSHARE = ["Share {n} in the ratio {r}. How much is the {which} share?",
          "Divide {n} in the ratio {r}. What is the {which} part?",
          "{n} is split in the ratio {r}. Find the {which} part."]
RTOTAL = ["Two amounts are in the ratio {r}. The first amount is {x}. What is the total?",
          "A and B share money in the ratio {r}. A gets {x}. How much do they share in total?"]
RDIFF = ["A and B share some money in the ratio {r}. B gets {d} more than A. How much does A get?",
         "Two numbers are in the ratio {r}, and their difference is {d}. What is the smaller number?"]
RCHAIN = ["A:B = {ab} and B:C = {bc}. If the total of A, B and C is {n}, what is C?",
          "The ratio of A to B is {ab} and the ratio of B to C is {bc}. A, B and C add up to {n}. Find C."]
_ORD = ["first", "second", "third"]


def gen_ratio(rng: Rng, level: int) -> Example:
    sk = "ratio"
    if level == 1:
        x, y = rng.randint(1, 9), rng.randint(1, 9)
        if math.gcd(x, y) != 1 or x == y:
            raise Retry
        g = rng.randint(2, 99 // max(x, y))
        a, b = x * g, y * g
        lines = [f"Both {a} and {b} are divisible by {g}: {a} ÷ {g} = {x} and {b} ÷ {g} = {y}",
                 f"{x} and {y} have no common factor, so the ratio in simplest form is {x}:{y}"]
        instr, pid = phrase(rng, sk, RSIMP, a=a, b=b)
        return Example(instr, lines, f"{x}:{y}", f"{x}:{y}", FAM, sk, level,
                       f"{a} / {b} == {x} / {y} and gcd({x}, {y}) == 1", f"rsimp|{a}|{b}", pid)
    if level == 2 or (level == 3 and rng.chance(0.5)):
        k = 2 if level == 2 else 3
        parts = [rng.randint(1, 9) for _ in range(k)]
        if math.gcd(*parts) != 1:
            raise Retry
        tot = sum(parts)
        unit = rng.randint(2, (999 if level == 2 else 9999) // tot)
        n = tot * unit
        i = rng.randrange(k)
        rs = ":".join(map(str, parts))
        lines = [f"Total parts: {' + '.join(map(str, parts))} = {tot}",
                 f"One part: {n} ÷ {tot} = {unit}",
                 f"The {_ORD[i]} share: {parts[i]} × {unit} = {parts[i] * unit}"]
        instr, pid = phrase(rng, sk, RSHARE, n=n, r=rs, which=_ORD[i])
        ans = str(parts[i] * unit)
        return Example(instr, lines, ans, ans, FAM, sk, level, f"{n} * {parts[i]} / {tot} == {ans}",
                       f"rshare|{n}|{rs}|{i}", pid)
    if level == 3:
        p, q = rng.randint(1, 9), rng.randint(1, 9)
        if math.gcd(p, q) != 1:
            raise Retry
        unit = rng.randint(2, 999)
        x = p * unit
        lines = [f"The first amount is {_parts(p)}, so one part is {x} ÷ {p} = {unit}",
                 f"Total parts: {p} + {q} = {p + q}",
                 f"Total: {p + q} × {unit} = {(p + q) * unit}"]
        ans = str((p + q) * unit)
        instr, pid = phrase(rng, sk, RTOTAL, r=f"{p}:{q}", x=x)
        return Example(instr, lines, ans, ans, FAM, sk, level, f"{x} / {p} * ({p} + {q}) == {ans}",
                       f"rtot|{p}|{q}|{x}", pid)
    if level == 4:
        p, q = rng.randint(1, 12), rng.randint(1, 12)
        if math.gcd(p, q) != 1 or p >= q:
            raise Retry
        unit = rng.randint(2, 9999)
        d = (q - p) * unit
        lines = [f"B has {_parts(q)} and A has {_parts(p)}, so the difference is {q} - {p} = {_parts(q - p)}",
                 f"{_parts(q - p)} {'is' if q - p == 1 else 'are'} worth {d}, so one part is {d} ÷ {q - p} = {unit}",
                 f"A gets {_parts(p)}: {p} × {unit} = {p * unit}",
                 f"B gets {q} × {unit} = {q * unit}",
                 f"Check: {q * unit} - {p * unit} = {d}",
                 f"So the smaller share is {p} × {unit} = {p * unit}"]
        ans = str(p * unit)
        instr, pid = phrase(rng, sk, RDIFF, r=f"{p}:{q}", d=d)
        return Example(instr, lines, ans, ans, FAM, sk, level, f"{d} / ({q} - {p}) * {p} == {ans}",
                       f"rdiff|{p}|{q}|{d}", pid)
    a, b1 = rng.randint(1, 9), rng.randint(1, 9)
    b2, c = rng.randint(1, 9), rng.randint(1, 9)
    if math.gcd(a, b1) != 1 or math.gcd(b2, c) != 1 or b1 == b2:
        raise Retry
    L = b1 * b2 // math.gcd(b1, b2)
    A, B, C = a * (L // b1), L, c * (L // b2)
    g = math.gcd(A, math.gcd(B, C))
    A, B, C = A // g, B // g, C // g
    tot = A + B + C
    unit = rng.randint(2, 99999 // tot)
    n = tot * unit
    lines = [f"Make the B parts match: the lowest common multiple of {b1} and {b2} is {L}, "
             f"because {b1} × {L // b1} = {L} and {b2} × {L // b2} = {L}",
             f"A to B is {a}:{b1}, which becomes {a} × {L // b1} = {a * (L // b1)} to {L}",
             f"B to C is {b2}:{c}, which becomes {L} to {c} × {L // b2} = {c * (L // b2)}"]
    if g > 1:
        lines.append(f"Divide all parts by {g}: A:B:C is {A}:{B}:{C}")
    else:
        lines.append(f"So A:B:C is {A}:{B}:{C}")
    lines += [f"Total parts: {A} + {B} + {C} = {tot}",
              f"One part: {n} ÷ {tot} = {unit}",
              f"Check: {A} × {unit} + {B} × {unit} + {C} × {unit} = {n}",
              f"C gets {_parts(C)}: {C} × {unit} = {C * unit}"]
    ans = str(C * unit)
    instr, pid = phrase(rng, sk, RCHAIN, ab=f"{a}:{b1}", bc=f"{b2}:{c}", n=n)
    return Example(instr, lines, ans, ans, FAM, sk, level, f"{n} * {C} / {tot} == {ans}",
                   f"rchain|{a}|{b1}|{b2}|{c}|{n}", pid)


SKILLS = [
    Skill("percent_of", FAM, gen_percent_of, (1, 2, 3, 4), 1.0, lambda L: {1: 400, 2: 9e4}.get(L, 1e9)),
    Skill("percent_change", FAM, gen_percent_change, (2, 3, 4, 5), 1.0, lambda L: {2: 8e3}.get(L, 1e9)),
    Skill("ratio", FAM, gen_ratio, (1, 2, 3, 4, 5), 0.9, lambda L: {1: 600, 2: 4e4}.get(L, 1e9)),
]
