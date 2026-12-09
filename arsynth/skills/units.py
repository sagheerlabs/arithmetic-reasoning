"""Units and time.

  unit_conversion L1 small whole-number conversions up (×10/100/1000/60) | L2 conversions down (÷), decimals
                  L3 two-step conversions and mixed-unit sums | L4 speed and flow-rate problems with two conversions
  clock_time      L2 add a duration to a time | L3 elapsed time between two times, crossing hours
"""
from __future__ import annotations

from fractions import Fraction

from ..core import Example, F, Rng, fmt, lit
from .arithmetic import Retry
from .base import Skill, phrase

FAM = "measurement"

# (big, small, factor, plural big, plural small)
PAIRS = [
    ("meter", "centimeter", 100), ("centimeter", "millimeter", 10), ("kilometer", "meter", 1000),
    ("meter", "millimeter", 1000), ("kilogram", "gram", 1000), ("liter", "milliliter", 1000),
    ("hour", "minute", 60), ("minute", "second", 60), ("day", "hour", 24), ("week", "day", 7),
    ("ton", "kilogram", 1000), ("foot", "inch", 12), ("yard", "foot", 3),
]
PLURAL = {"foot": "feet", "inch": "inches"}


def pl(u: str, x=2) -> str:
    return u if x == 1 else PLURAL.get(u, u + "s")


UP = ["How many {s} are in {x} {b}?", "Convert {x} {b} to {s}.", "{x} {b} is how many {s}?",
      "Write {x} {b} in {s}.", "Express {x} {b} in {s}."]
DOWN = ["How many {b} is {x} {s}?", "Convert {x} {s} to {b}.", "{x} {s} is how many {b}?",
        "Write {x} {s} in {b}.", "Express {x} {s} in {b}."]


def gen_conversion(rng: Rng, level: int) -> Example:
    sk = "unit_conversion"
    if level == 1:
        b, s, k = rng.pick(PAIRS)
        x = rng.randint(2, 99 if k <= 12 else 9)
        v = x * k
        lines = [f"There are {k} {pl(s, k)} in 1 {b}.", f"{x} × {k} = {v}"]
        instr, pid = phrase(rng, sk, UP, x=x, b=pl(b, x), s=pl(s))
        return Example(instr, lines, f"{v} {pl(s, v)}", str(v), FAM, sk, level, f"{x} * {k} == {v}",
                       f"conv|{x}|{b}|{s}", pid, ["integer_answer"])
    if level == 2:
        b, s, k = rng.pick(PAIRS)
        if rng.chance(0.5):
            x = F(rng.randint(1, 999))
            v = x / k
            if (v * 1000).denominator != 1 or v.denominator == 1 and rng.chance(0.5):
                raise Retry
            lines = [f"There are {k} {pl(s, k)} in 1 {b}, so divide by {k}.", f"{fmt(x)} ÷ {k} = {fmt(v)}",
                     f"Check: {fmt(v)} × {k} = {fmt(x)}"]
            instr, pid = phrase(rng, sk, DOWN, x=fmt(x), b=pl(b), s=pl(s, x))
            return Example(instr, lines, f"{fmt(v)} {pl(b, v)}", fmt(v), FAM, sk, level, f"{lit(x)} / {k} == {lit(v)}",
                           f"conv-|{x}|{b}|{s}", pid)
        x = rng.decimal(1, rng.randint(1, 2))
        v = x * k
        if v.denominator != 1 and k >= 100:
            raise Retry
        lines = [f"There are {k} {pl(s, k)} in 1 {b}, so multiply by {k}.", f"{fmt(x)} × {k} = {fmt(v)}",
                 f"Check: {fmt(v)} ÷ {k} = {fmt(x)}"]
        instr, pid = phrase(rng, sk, UP, x=fmt(x), b=pl(b, x), s=pl(s))
        return Example(instr, lines, f"{fmt(v)} {pl(s, v)}", fmt(v), FAM, sk, level, f"{lit(x)} * {k} == {lit(v)}",
                       f"conv|{x}|{b}|{s}", pid)
    if level == 3:
        if rng.chance(0.5):
            chain = rng.pick([("kilometer", "meter", 1000, "centimeter", 100), ("meter", "centimeter", 100, "millimeter", 10),
                              ("day", "hour", 24, "minute", 60), ("hour", "minute", 60, "second", 60),
                              ("kilometer", "meter", 1000, "millimeter", 1000)])
            b, m, k1, s, k2 = chain
            x = rng.decimal(rng.randint(1, 3), rng.randint(0, 2))
            v1, v2 = x * k1, x * k1 * k2
            if v2.denominator != 1:
                raise Retry
            lines = [f"First convert {pl(b)} to {pl(m)}: {fmt(x)} × {k1} = {fmt(v1)}",
                     f"Then {pl(m)} to {pl(s)}: {fmt(v1)} × {k2} = {fmt(v2)}",
                     f"In one step: {fmt(x)} × {k1 * k2} = {fmt(v2)}"]
            instr, pid = phrase(rng, sk, UP, x=fmt(x), b=pl(b, x), s=pl(s))
            return Example(instr, lines, f"{fmt(v2)} {pl(s, v2)}", fmt(v2), FAM, sk, level,
                           f"{lit(x)} * {k1} * {k2} == {lit(v2)}", f"conv2|{x}|{b}|{s}", pid)
        b, s, k = rng.pick([p for p in PAIRS if p[2] in (60, 1000, 100, 12)])
        a1, a2 = rng.randint(1, 9), rng.randint(1, 9)
        r1, r2 = rng.randint(1, k - 1), rng.randint(1, k - 1)
        t1, t2 = a1 * k + r1, a2 * k + r2
        tot = t1 + t2
        q, r = divmod(tot, k)
        lines = [f"Change both to {pl(s)}: {a1} × {k} + {r1} = {t1} and {a2} × {k} + {r2} = {t2}",
                 f"Add: {t1} + {t2} = {tot}",
                 f"Change back: {tot} ÷ {k} = {q} remainder {r}",
                 f"So the total is {q} {pl(b, q)} {r} {pl(s, r)}"]
        lines.append(f"Check: {q} × {k} + {r} = {tot}")
        lines[3], lines[4] = lines[4], lines[3]
        ans = f"{q} {pl(b, q)} {r} {pl(s, r)}"
        instr = f"Add {a1} {pl(b, a1)} {r1} {pl(s, r1)} and {a2} {pl(b, a2)} {r2} {pl(s, r2)}. Give the answer in {pl(b)} and {pl(s)}."
        return Example(instr, lines, ans, ans, FAM, sk, level,
                       f"{a1} * {k} + {r1} + {a2} * {k} + {r2} == {q} * {k} + {r}", f"msum|{a1}|{r1}|{a2}|{r2}|{b}", f"{sk}.msum")
    # level 4: rates with two conversions
    if rng.chance(0.5):
        speed = 9 * rng.randint(2, 30)
        t = rng.randint(4, 300)
        mps = Fraction(speed * 1000, 3600)
        dist = mps * t
        if dist.denominator != 1:
            raise Retry
        lines = [f"In one hour it goes {speed} × 1000 = {speed * 1000} meters.",
                 f"One hour is 60 × 60 = 3600 seconds.",
                 f"Meters per second: {speed * 1000} ÷ 3600 = {fmt(mps)}",
                 f"In {t} seconds: {fmt(mps)} × {t} = {fmt(dist)}",
                 f"Check: {fmt(dist)} ÷ {t} × 3600 ÷ 1000 = {speed}"]
        instr = rng.pick([f"A car travels at {speed} km/h. How many meters does it go in {t} seconds?",
                          f"A train moves at a steady {speed} kilometers per hour. How far, in meters, does it travel in {t} seconds?"])
        return Example(instr, lines, f"{fmt(dist)} meters", fmt(dist), FAM, sk, level,
                       f"{speed} * 1000 / 3600 * {t} == {lit(dist)}", f"speed|{speed}|{t}", f"{sk}.speed")
    ml, sec, mins = rng.randint(50, 900), rng.randint(2, 30), rng.randint(2, 90)
    total_s = mins * 60
    if total_s % sec:
        raise Retry
    batches = total_s // sec
    total_ml = batches * ml
    liters = Fraction(total_ml, 1000)
    lines = [f"{mins} minutes is {mins} × 60 = {total_s} seconds.",
             f"Number of {sec}-second intervals: {total_s} ÷ {sec} = {batches}",
             f"Milliliters: {batches} × {ml} = {total_ml}",
             f"Liters: {total_ml} ÷ 1000 = {fmt(liters)}",
             f"Check: {fmt(liters)} × 1000 ÷ {ml} × {sec} = {total_s}"]
    instr = rng.pick([f"A hose delivers {ml} mL of water every {sec} seconds. How many liters does it deliver in {mins} minutes?",
                      f"A pump moves {ml} milliliters every {sec} seconds. How many liters does it move in {mins} minutes?"])
    return Example(instr, lines, f"{fmt(liters)} liters", fmt(liters), FAM, sk, level,
                   f"{mins} * 60 / {sec} * {ml} / 1000 == {lit(liters)}", f"flow|{ml}|{sec}|{mins}", f"{sk}.flow")


ADD_T = ["A film starts at {t}. It lasts {h} {hw} and {m} minutes. What time does it end?",
         "A train leaves at {t} and the journey takes {h} h {m} min. When does it arrive?",
         "It is {t}. What time will it be in {h} {hw} and {m} minutes?"]
DIFF_T = ["A shop opens at {a} and closes at {b}. How long is it open?",
          "A meeting runs from {a} to {b}. How long is the meeting?",
          "How much time passes between {a} and {b}?"]


def _hm(mins: int) -> str:
    return f"{mins // 60}:{mins % 60:02d}"


def gen_clock(rng: Rng, level: int) -> Example:
    sk = "clock_time"
    if level == 2:
        start = rng.randint(6 * 60, 15 * 60)
        h, m = rng.randint(1, 5), rng.randint(5, 55)
        end = start + h * 60 + m
        sh, sm = divmod(start, 60)
        eh, em = divmod(end, 60)
        lines = [f"Write the start time in minutes after midnight: {sh} × 60 + {sm} = {start}",
                 f"The duration in minutes: {h} × 60 + {m} = {h * 60 + m}",
                 f"Add: {start} + {h * 60 + m} = {end}",
                 f"Back to hours and minutes: {end} ÷ 60 = {eh} remainder {em}",
                 f"So the time is {_hm(end)}"]
        instr, pid = phrase(rng, sk, ADD_T, t=_hm(start), h=h, m=m, hw=pl("hour", h))
        return Example(instr, lines, _hm(end), _hm(end), FAM, sk, level,
                       f"{sh} * 60 + {sm} + {h} * 60 + {m} == {eh} * 60 + {em}", f"clk+|{start}|{h}|{m}", pid)
    a = rng.randint(6 * 60, 12 * 60)
    b = a + rng.randint(70, 10 * 60)
    ah, am = divmod(a, 60)
    bh, bm = divmod(b, 60)
    d = b - a
    dh, dm = divmod(d, 60)
    hw, mw = pl("hour", dh), pl("minute", dm)
    lines = [f"Start in minutes after midnight: {ah} × 60 + {am} = {a}",
             f"End in minutes after midnight: {bh} × 60 + {bm} = {b}",
             f"Difference: {b} - {a} = {d}",
             f"In hours and minutes: {d} ÷ 60 = {dh} remainder {dm}",
             f"So the time that passes is {dh} {hw} {dm} {mw}"]
    ans = f"{dh} {hw} {dm} {mw}"
    instr, pid = phrase(rng, sk, DIFF_T, a=_hm(a), b=_hm(b))
    return Example(instr, lines, ans, ans, FAM, sk, level, f"{b} - {a} == {dh} * 60 + {dm}", f"clk-|{a}|{b}", pid)


SKILLS = [
    Skill("unit_conversion", FAM, gen_conversion, (1, 2, 3, 4), 0.7, lambda L: {1: 800, 2: 2e4, 3: 6e4}.get(L, 2e4)),
    Skill("clock_time", FAM, gen_clock, (2, 3), 0.4, lambda L: {2: 1.5e5, 3: 2e5}[L]),
]
