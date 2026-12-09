"""Descriptive statistics.

  L1 mean of 3 one/two-digit numbers (whole answer) | L2 mean of 5, median of an odd list, range
  L3 median of an even list, mode, mean with a decimal answer | L4 missing value for a target mean
  L5 combined mean of two groups / weighted mean
"""
from __future__ import annotations

from fractions import Fraction

from ..core import Example, Rng, fmt, lit
from .arithmetic import Retry
from .base import Skill, phrase

FAM = "statistics"
MEAN = ["What is the mean of {l}?", "Find the average of {l}.", "Calculate the mean of these numbers: {l}.",
        "What is the arithmetic mean of {l}?"]
MED = ["What is the median of {l}?", "Find the median of {l}.", "Find the middle value (median) of {l}."]
RNG = ["What is the range of {l}?", "Find the range of the numbers {l}."]
MODE = ["What is the mode of {l}?", "Which value is the mode of {l}?"]
MISS = ["The mean of {k} numbers is {m}. {kk} of them are {l}. What is the last number?",
        "{k} numbers have an average of {m}. If {kk} of them are {l}, what is the remaining number?"]
COMB = ["A group of {n1} students has a mean score of {m1}, and another group of {n2} students has a mean score of {m2}. "
        "What is the mean score of all {n} students?",
        "{n1} boxes have an average weight of {m1} kg and {n2} boxes have an average weight of {m2} kg. "
        "What is the average weight of all {n} boxes, in kg?"]


def _sum_lines(xs) -> tuple[list[str], Fraction]:
    lines = []
    run = Fraction(xs[0])
    for x in xs[1:]:
        lines.append(f"{fmt(run)} + {fmt(x)} = {fmt(run + x)}")
        run += x
    return lines, run


def _lst(xs) -> str:
    return ", ".join(fmt(x) for x in xs)


def gen_stats(rng: Rng, level: int) -> Example:
    sk = "statistics"
    if level == 1 or (level == 2 and rng.chance(0.4)):
        k = rng.pick([2, 3]) if level == 1 else 5
        xs = [rng.randint(1, 99 if level == 2 else 30) for _ in range(k)]
        if sum(xs) % k:
            raise Retry
        sl, tot = _sum_lines(xs)
        m = tot / k
        lines = [f"Add the {k} numbers."] + sl + [f"Divide by how many there are: {fmt(tot)} ÷ {k} = {fmt(m)}"]
        instr, pid = phrase(rng, sk, MEAN, l=_lst(xs) if k > 2 else f"{xs[0]} and {xs[1]}")
        return Example(instr, lines, fmt(m), fmt(m), FAM, sk, level, f"({' + '.join(map(str, xs))}) / {k} == {lit(m)}",
                       f"mean|{_lst(xs)}", pid)
    if level == 2:
        if rng.chance(0.5):
            k = rng.pick([5, 7])
            xs = [rng.randint(1, 99) for _ in range(k)]
            srt = sorted(xs)
            med = srt[k // 2]
            lines = [f"Put the numbers in order: {' ≤ '.join(map(str, srt))}",
                     f"There are {k} numbers, so the median is number ({k} + 1) ÷ 2 = {(k + 1) // 2} in the list.",
                     f"It sits in the middle: {srt[k // 2 - 1]} ≤ {med} ≤ {srt[k // 2 + 1]}",
                     f"The median is {med}"]
            instr, pid = phrase(rng, sk, MED, l=_lst(xs))
            return Example(instr, lines, str(med), str(med), FAM, sk, level, f"median({_lst(xs)}) == {med}",
                           f"med|{_lst(xs)}", pid)
        if rng.chance(0.5):
            base = rng.sample(range(1, 60), 5)
            mode = base[0]
            xs = base + [mode, mode] + [base[1]]
            rng.shuffle(xs)
            counts = {x: xs.count(x) for x in sorted(set(xs))}
            lines = ["Count how often each value appears: " + ", ".join(f"{x} appears {c} time{'s' if c > 1 else ''}"
                                                                       for x, c in counts.items()),
                     f"Check the counts add up to the list length: {' + '.join(str(c) for c in counts.values())} = {len(xs)}",
                     f"{mode} appears {counts[mode]} times, and {counts[mode]} > {max(c for x, c in counts.items() if x != mode)}, "
                     f"more than any other value",
                     f"The mode is {mode}"]
            instr, pid = phrase(rng, sk, MODE, l=_lst(xs))
            return Example(instr, lines, str(mode), str(mode), FAM, sk, level, f"{mode} == {mode} and {xs.count(mode)} == 3",
                           f"mode|{_lst(xs)}", pid)
        xs = [rng.randint(1, 999) for _ in range(rng.randint(5, 7))]
        hi, lo = max(xs), min(xs)
        lines = [f"In order: {' ≤ '.join(map(str, sorted(xs)))}",
                 f"The largest value is {hi} and the smallest is {lo}.",
                 f"Range: {hi} - {lo} = {hi - lo}",
                 f"Check: {lo} + {hi - lo} = {hi}"]
        instr, pid = phrase(rng, sk, RNG, l=_lst(xs))
        return Example(instr, lines, str(hi - lo), str(hi - lo), FAM, sk, level,
                       f"{hi} - {lo} == {hi - lo} and {hi} == {max(xs)} and {lo} == {min(xs)}", f"rng|{_lst(xs)}", pid)
    if level == 3:
        r = rng.random()
        if r < 0.5:
            k = rng.pick([6, 8, 10])
            xs = [rng.randint(1, 999) for _ in range(k)]
            srt = sorted(xs)
            a, b = srt[k // 2 - 1], srt[k // 2]
            med = Fraction(a + b, 2)
            lines = [f"Put the numbers in order: {' ≤ '.join(map(str, srt))}",
                     f"There are {k} numbers, so the median is the mean of numbers {k // 2} and {k // 2 + 1}: {a} and {b}.",
                     f"{a} + {b} = {a + b}",
                     f"{a + b} ÷ 2 = {fmt(med)}",
                     f"Check: {a} ≤ {fmt(med)} ≤ {b}, and the median is {fmt(med)}"]
            instr, pid = phrase(rng, sk, MED, l=_lst(xs))
            return Example(instr, lines, fmt(med), fmt(med), FAM, sk, level, f"median({_lst(xs)}) == {lit(med)}",
                           f"med|{_lst(xs)}", pid)
        k = rng.randint(4, 8)
        xs = [rng.randint(10, 999) for _ in range(k)]
        sl, tot = _sum_lines(xs)
        m = tot / k
        if (m * 1000).denominator != 1:
            raise Retry
        lines = [f"Add the {k} numbers."] + sl + [f"Divide by {k}: {fmt(tot)} ÷ {k} = {fmt(m)}"]
        instr, pid = phrase(rng, sk, MEAN, l=_lst(xs))
        return Example(instr, lines, fmt(m), fmt(m), FAM, sk, level, f"({' + '.join(map(str, xs))}) / {k} == {lit(m)}",
                       f"mean|{_lst(xs)}", pid)
    if level == 4:
        k = rng.randint(5, 9)
        m = rng.randint(20, 900)
        known = [rng.randint(max(1, m - 300), m + 300) for _ in range(k - 1)]
        last = m * k - sum(known)
        if last <= 0:
            raise Retry
        sl, tot = _sum_lines(known)
        lines = [f"The total of all {k} numbers is mean × count: {m} × {k} = {m * k}",
                 f"Add the {k - 1} known numbers."] + sl + [f"The last number: {m * k} - {fmt(tot)} = {last}",
                                                              f"Check: ({fmt(tot)} + {last}) ÷ {k} = {m}"]
        instr, pid = phrase(rng, sk, MISS, k=k, kk=k - 1, m=m, l=_lst(known))
        return Example(instr, lines, str(last), str(last), FAM, sk, level,
                       f"({' + '.join(map(str, known))} + {last}) / {k} == {m}", f"miss|{k}|{m}|{_lst(known)}", pid)
    ns = [rng.randint(5, 60) for _ in range(3)]
    ms = [rng.decimal(2, rng.randint(0, 1)) for _ in range(3)]
    tots = [n * m for n, m in zip(ns, ms)]
    n = sum(ns)
    T = sum(tots)
    m = T / n
    if (m * 10000).denominator != 1 or len(set(ms)) < 3:
        raise Retry
    lines = [f"Total for group {i + 1}: {ni} × {fmt(mi)} = {fmt(ti)}" for i, (ni, mi, ti) in enumerate(zip(ns, ms, tots))]
    lines += [f"Combined total: {fmt(tots[0])} + {fmt(tots[1])} = {fmt(tots[0] + tots[1])}",
              f"{fmt(tots[0] + tots[1])} + {fmt(tots[2])} = {fmt(T)}",
              f"Number in all groups: {ns[0]} + {ns[1]} + {ns[2]} = {n}",
              f"Combined mean: {fmt(T)} ÷ {n} = {fmt(m)}",
              f"Check: {fmt(min(ms))} ≤ {fmt(m)} ≤ {fmt(max(ms))}, so it lies between the group means",
              f"Check: {fmt(m)} × {n} = {fmt(T)}",
              f"So the mean of all {n} is {fmt(m)}"]
    instr = rng.pick([
        f"Three classes take a test. {ns[0]} students average {fmt(ms[0])}, {ns[1]} students average {fmt(ms[1])}, and {ns[2]} "
        f"students average {fmt(ms[2])}. What is the mean score of all {n} students?",
        f"A farm weighs three batches of melons: {ns[0]} melons with a mean of {fmt(ms[0])} kg, {ns[1]} with a mean of "
        f"{fmt(ms[1])} kg, and {ns[2]} with a mean of {fmt(ms[2])} kg. What is the mean weight of all {n} melons, in kg?",
        f"Three teams log their hours. {ns[0]} people average {fmt(ms[0])} hours, {ns[1]} people average {fmt(ms[1])} hours, "
        f"and {ns[2]} people average {fmt(ms[2])} hours. What is the average for all {n} people?"])
    chk = " + ".join(f"{a} * {lit(b)}" for a, b in zip(ns, ms))
    return Example(instr, lines, fmt(m), fmt(m), FAM, sk, level, f"({chk}) / {n} == {lit(m)}",
                   "comb3|" + "|".join(f"{a}:{fmt(b)}" for a, b in zip(ns, ms)), f"{sk}.comb3")


SKILLS = [Skill("statistics", FAM, gen_stats, (1, 2, 3, 4, 5), 0.6, lambda L: {1: 3e3}.get(L, 1e9))]
