"""Sequences.

  L1 next term, +d (d <= 9) | L2 next term, -d or ×r | L3 next term: quadratic (second differences),
  Fibonacci-like, or alternating +a/×b | L4 nth term of an arithmetic sequence (n up to 200) or sum of the
  first n terms | L5 nth term of a quadratic sequence via a, b, c or sum of an arithmetic series (n up to 1000)
"""
from __future__ import annotations

from fractions import Fraction

from ..core import Example, Rng, fmt_frac
from .arithmetic import Retry
from .base import Skill, phrase

FAM = "sequences"
NEXT = ["What is the next number in the sequence {s}, ...?", "Find the next term: {s}, ...",
        "What comes next in the pattern {s}, ...?", "Continue the sequence {s}, ... What is the next term?"]
NTH = ["What is the {o} term of the sequence {s}, ...?", "Find the {o} term of {s}, ...",
       "The sequence {s}, ... continues in the same way. What is its {o} term?"]
SUMN = ["What is the sum of the first {n} terms of {s}, ...?", "Add up the first {n} terms of the sequence {s}, ...",
        "Find the total of the first {n} terms of {s}, ..."]


def _ord(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _fix(s: str) -> str:
    return s if s.endswith(("?", ".")) else s + "?"


def _diffs(xs: list[int]) -> tuple[list[str], list[int]]:
    lines, ds = [], []
    for a, b in zip(xs, xs[1:]):
        lines.append(f"{b} - {a if a >= 0 else '(' + str(a) + ')'} = {b - a}")
        ds.append(b - a)
    return lines, ds


def gen_sequence(rng: Rng, level: int) -> Example:
    sk = "sequences"
    if level in (1, 2):
        kind = "add" if level == 1 else rng.pick(["sub", "mul"])
        if kind == "add":
            a, d = rng.randint(1, 50), rng.randint(2, 9)
            xs = [a + i * d for i in range(4)]
        elif kind == "sub":
            d = rng.randint(3, 25)
            a = rng.randint(4 * d, 999)
            xs = [a - i * d for i in range(4)]
        else:
            r = rng.randint(2, 4)
            a = rng.randint(1, 20)
            xs = [a * r**i for i in range(4)]
            if xs[-1] * r > 999:
                raise Retry
        if kind == "mul":
            lines = [f"{b} ÷ {a} = {b // a}" for a, b in zip(xs, xs[1:])]
            lines.append(f"Each term is {r} times the one before.")
            nxt = xs[-1] * r
            lines.append(f"Next term: {xs[-1]} × {r} = {nxt}")
        else:
            lines, ds = _diffs(xs)
            step = ds[0]
            lines.append(f"The difference is always {step}.")
            nxt = xs[-1] + step
            lines.append(f"Next term: {xs[-1]} {'+' if step > 0 else '-'} {abs(step)} = {nxt}")
        s = ", ".join(map(str, xs))
        seq = xs + [nxt]
        op = "/" if kind == "mul" else "-"
        check = " == ".join(f"({b} {op} ({a}))" for a, b in zip(seq, seq[1:]))
        instr, pid = phrase(rng, sk, NEXT, s=s)
        return Example(_fix(instr), lines, str(nxt), str(nxt), FAM, sk, level, check, f"seq|{s}", pid)
    if level == 3:
        kind = rng.pick(["quad", "fib", "alt"])
        if kind == "quad":
            a, b, c = rng.randint(1, 9), rng.randint(-30, 30), rng.randint(-50, 50)
            xs = [a * n * n + b * n + c for n in range(1, 6)]
            lines, ds = _diffs(xs)
            lines.append("The differences " + ", ".join(map(str, ds)) + " are not constant, so look at their differences.")
            l2, dd = _diffs(ds)
            lines += l2
            lines.append(f"The second difference is always {dd[0]}.")
            nd = ds[-1] + dd[0]
            lines.append(f"Next difference: {ds[-1]} + {dd[0]} = {nd}")
            nxt = xs[-1] + nd
            lines.append(f"Next term: {xs[-1]} + {nd if nd >= 0 else '(' + str(nd) + ')'} = {nxt}")
            seq = xs + [nxt]
            check = " == ".join(f"(({seq[i + 2]}) - 2 * ({seq[i + 1]}) + ({seq[i]}))" for i in range(len(seq) - 2))
        elif kind == "fib":
            x0, x1 = rng.randint(1, 40), rng.randint(1, 40)
            xs = [x0, x1]
            for _ in range(4):
                xs.append(xs[-1] + xs[-2])
            lines = [f"{xs[i]} + {xs[i + 1]} = {xs[i + 2]}" for i in range(len(xs) - 2)]
            lines.append("Each term is the sum of the two before it.")
            nxt = xs[-1] + xs[-2]
            lines.append(f"Next term: {xs[-2]} + {xs[-1]} = {nxt}")
            check = " and ".join(f"{xs[i]} + {xs[i + 1]} == {(xs + [nxt])[i + 2]}" for i in range(len(xs) - 1))
        else:
            p, q = rng.randint(1, 15), rng.randint(2, 3)
            xs = [rng.randint(1, 30)]
            for i in range(5):
                xs.append(xs[-1] + p if i % 2 == 0 else xs[-1] * q)
            lines = []
            for i, (a, b) in enumerate(zip(xs, xs[1:])):
                lines.append(f"{a} + {p} = {b}" if i % 2 == 0 else f"{a} × {q} = {b}")
            lines.append(f"The pattern alternates: add {p}, then multiply by {q}.")
            nxt = xs[-1] + p if len(xs) % 2 == 1 else xs[-1] * q
            op = f"+ {p}" if len(xs) % 2 == 1 else f"× {q}"
            lines.append(f"Next term: {xs[-1]} {op} = {nxt}")
            check = f"{xs[-1]} {op.replace('×', '*')} == {nxt}"
        s = ", ".join(map(str, xs))
        instr, pid = phrase(rng, sk, NEXT, s=s)
        return Example(_fix(instr), lines, str(nxt), str(nxt), FAM, sk, level, check, f"seq|{s}", pid)
    if level == 4:
        a, d = rng.randint(-50, 100), rng.randint(-15, 25)
        if d == 0:
            raise Retry
        xs = [a + i * d for i in range(4)]
        n = rng.randint(20, 200)
        lines, ds = _diffs(xs)
        lines.append(f"The common difference is {d} and the first term is {a}.")
        lines.append(f"Check the rule on the 4th term: {a} + 3 × {d if d > 0 else '(' + str(d) + ')'} = {xs[3]}")
        if rng.chance(0.55):
            v = a + (n - 1) * d
            lines += [f"The {_ord(n)} term is first term + ({n} - 1) × difference.",
                      f"{n} - 1 = {n - 1}",
                      f"{n - 1} × {d if d > 0 else '(' + str(d) + ')'} = {(n - 1) * d}",
                      f"{a} + {(n - 1) * d if (n - 1) * d >= 0 else '(' + str((n - 1) * d) + ')'} = {v}"]
            s = ", ".join(map(str, xs))
            instr, pid = phrase(rng, sk, NTH, s=s, o=_ord(n))
            return Example(_fix(instr), lines, str(v), str(v), FAM, sk, level, f"{a} + ({n} - 1) * ({d}) == {v}",
                           f"nth|{s}|{n}", pid)
        last = a + (n - 1) * d
        total = Fraction(n * (a + last), 2)
        lines += [f"The {_ord(n)} term: {a} + ({n} - 1) × {d if d > 0 else '(' + str(d) + ')'} = {last}",
                  f"The sum is the number of terms times (first + last), divided by 2.",
                  f"{a} + {last if last >= 0 else '(' + str(last) + ')'} = {a + last}",
                  f"{n} × {a + last if a + last >= 0 else '(' + str(a + last) + ')'} = {n * (a + last)}",
                  f"{n * (a + last)} ÷ 2 = {fmt_frac(total)}"]
        s = ", ".join(map(str, xs))
        instr, pid = phrase(rng, sk, SUMN, s=s, n=n)
        return Example(_fix(instr), lines, fmt_frac(total), fmt_frac(total), FAM, sk, level,
                       f"{n} * ({a} + ({last})) / 2 == {fmt_frac(total)}", f"sumn|{s}|{n}", pid)
    # level 5: nth term of a quadratic sequence
    A, B, C = rng.randint(1, 5), rng.randint(-9, 12), rng.randint(-15, 20)
    xs = [A * k * k + B * k + C for k in range(1, 5)]
    n = rng.randint(25, 300)
    lines, ds = _diffs(xs)
    l2, dd = _diffs(ds)
    lines += l2
    lines += [f"The second difference is {dd[0]}, so the sequence is an^2 + bn + c with a = {dd[0]} ÷ 2 = {A}.",
              f"Subtract {A}n^2 from each term: " + ", ".join(
                  f"{x} - {A} × {k}^2 = {x - A * k * k}" for k, x in zip(range(1, 5), xs)),
              f"What is left goes up by {B} each time, so b is {B}.",
              f"c is the first leftover minus b: {xs[0] - A} - {B if B >= 0 else '(' + str(B) + ')'} = {C}",
              f"So the {_ord(n)} term is {A} × {n}^2 + {B if B >= 0 else '(' + str(B) + ')'} × {n} + {C if C >= 0 else '(' + str(C) + ')'}",
              f"{n}^2 = {n * n}",
              f"{A} × {n * n} = {A * n * n}",
              f"{B if B >= 0 else '(' + str(B) + ')'} × {n} = {B * n}"]
    v = A * n * n + B * n + C
    lines.append(f"{A * n * n} + {B * n if B * n >= 0 else '(' + str(B * n) + ')'} + {C if C >= 0 else '(' + str(C) + ')'} = {v}")
    lines[-9] = lines[-9].replace("an^2 + bn + c with a = ", "of the form an^2 + bn + c, and a is ")
    s = ", ".join(map(str, xs))
    instr, pid = phrase(rng, sk, NTH, s=s, o=_ord(n))
    return Example(_fix(instr), lines, str(v), str(v), FAM, sk, level, f"{A} * {n}**2 + ({B}) * {n} + ({C}) == {v}",
                   f"qnth|{s}|{n}", pid)


SKILLS = [Skill("sequences", FAM, gen_sequence, (1, 2, 3, 4, 5), 0.8, lambda L: {1: 400, 2: 6e3}.get(L, 1e9))]
