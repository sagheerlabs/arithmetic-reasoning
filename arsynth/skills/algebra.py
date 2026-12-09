"""Algebra. Every equation line is checked by the verifier by substituting the solution.

  linear_equation  L1 x ± a = b | L2 ax = b, ax + b = c | L3 ax + b = cx + d (negative solutions)
                   L4 a(x + b) = c(x - d) + e | L5 x/a + x/b = c and (x + a)/b = (x - c)/d (fraction solutions)
  system_2x2       L4 small coefficients | L5 larger, negative coefficients, elimination with two multipliers
  substitution     L2 2 terms, 1 variable | L3 3 terms, 2 variables with negatives | L4 4 terms with powers
"""
from __future__ import annotations

import math
from fractions import Fraction

from ..core import Example, Rng, fmt, fmt_frac
from .arithmetic import Retry
from .base import Skill, phrase

FAM = "algebra"
VARS = ["x", "y", "n", "k", "t", "m"]


def term(c: Fraction, v: str, first: bool = False) -> str:
    """Render c·v as part of an expression ('3x', '- x', '+ 2/3x' avoided -> uses (2/3)x)."""
    c = Fraction(c)
    if c == 0:
        return ""
    sign = "-" if c < 0 else "+"
    a = abs(c)
    body = (v if a == 1 else f"{fmt_frac(a)}{v}") if a.denominator == 1 else f"({fmt_frac(a)}){v}"
    if first:
        return f"-{body}" if c < 0 else body
    return f" {sign} {body}"


def const(c: Fraction, first: bool = False) -> str:
    c = Fraction(c)
    if c == 0 and not first:
        return ""
    if first:
        return fmt_frac(c)
    return f" {'-' if c < 0 else '+'} {fmt_frac(abs(c))}"


def lin(a: Fraction, b: Fraction, v: str) -> str:
    """a·v + b"""
    if a == 0:
        return fmt_frac(b)
    return term(a, v, True) + const(b)


def _step(lines: list[str], text: str, a, b, c, d, v):
    """Append 'text: a v + b = c v + d'."""
    lines.append(f"{text}: {lin(a, b, v)} = {lin(c, d, v)}")


def _solve_both_sides(lines, a, b, c, d, v) -> Fraction:
    """Solve a v + b = c v + d with one operation per line."""
    if c != 0:
        if c > 0:
            _step(lines, f"Subtract {term(c, v, True)} from both sides", a - c, b, 0, d, v)
        else:
            _step(lines, f"Add {term(-c, v, True)} to both sides", a - c, b, 0, d, v)
        a, c = a - c, 0
    if a == 0:
        raise Retry
    if b != 0:
        if b > 0:
            _step(lines, f"Subtract {fmt_frac(b)} from both sides", a, 0, 0, d - b, v)
        else:
            _step(lines, f"Add {fmt_frac(-b)} to both sides", a, 0, 0, d - b, v)
        d, b = d - b, 0
    if a != 1:
        sol = d / a
        lines.append(f"Divide both sides by {fmt_frac(a) if a > 0 else '(' + fmt_frac(a) + ')'}: "
                     f"{v} = {fmt_frac(d)} ÷ {fmt_frac(a) if a > 0 else '(' + fmt_frac(a) + ')'} = {fmt_frac(sol)}")
        return sol
    lines.append(f"So {v} = {fmt_frac(d)}")
    return d


LIN = ["Solve for {v}: {eq}", "Solve {eq}.", "Find {v} if {eq}.", "What value of {v} makes {eq} true?",
       "Solve the equation {eq} for {v}.", "Find the value of {v} that satisfies {eq}."]


def _wrap(eq: str) -> str:
    return eq


def gen_linear(rng: Rng, level: int) -> Example:
    v = rng.pick(VARS)
    lines: list[str] = []
    if level == 1:
        sol = Fraction(rng.randint(1, 99))
        a = rng.randint(1, 50)
        if rng.chance(0.5):
            eq = f"{v} + {a} = {fmt(sol + a)}"
            lines.append(f"Subtract {a} from both sides: {v} = {fmt(sol + a)} - {a} = {fmt(sol)}")
        else:
            if sol <= a:
                raise Retry
            eq = f"{v} - {a} = {fmt(sol - a)}"
            lines.append(f"Add {a} to both sides: {v} = {fmt(sol - a)} + {a} = {fmt(sol)}")
        if max(len(str(sol + a)), len(str(a))) > 2:
            raise Retry
    elif level == 2:
        sol = Fraction(rng.randint(1, 60))
        a, b = rng.randint(2, 12), rng.randint(0, 99)
        c = a * sol + b
        if c > 999:
            raise Retry
        eq = f"{lin(a, b, v)} = {fmt(c)}"
        lines.append(f"Start with {eq}")
        sol2 = _solve_both_sides(lines, Fraction(a), Fraction(b), Fraction(0), Fraction(c), v)
        assert sol2 == sol
    elif level == 3:
        sol = Fraction(rng.randint(-40, 60))
        a, c = rng.randint(-12, 15), rng.randint(-12, 15)
        if a == c or a == 0 or c == 0:
            raise Retry
        b = rng.randint(-99, 99)
        d = a * sol + b - c * sol
        eq = f"{lin(a, b, v)} = {lin(c, d, v)}"
        lines.append(f"Start with {eq}")
        _solve_both_sides(lines, Fraction(a), Fraction(b), Fraction(c), Fraction(d), v)
    elif level == 4:
        sol = Fraction(rng.randint(-30, 40))
        a, b, c, dd = rng.randint(2, 9), rng.randint(-20, 20), rng.randint(2, 9), rng.randint(-20, 20)
        if a == c or b == 0 or dd == 0:
            raise Retry
        e = a * (sol + b) - c * (sol - dd)
        lhs = f"{a}({v}{const(Fraction(b))})"
        rhs = f"{c}({v}{const(Fraction(-dd))}){const(Fraction(e))}"
        eq = f"{lhs} = {rhs}"
        lines.append(f"Start with {eq}")
        A, B = Fraction(a), Fraction(a * b)
        C, D = Fraction(c), Fraction(-c * dd + e)
        lines.append(f"Expand the brackets: {lin(A, B, v)} = {lin(C, Fraction(-c * dd), v)}{const(Fraction(e))}")
        if e != 0:
            lines.append(f"Combine the numbers on the right: {lin(C, Fraction(-c * dd), v)}{const(Fraction(e))} = {lin(C, D, v)}")
        _solve_both_sides(lines, A, B, C, D, v)
    else:
        if rng.chance(0.5):
            # x/p + x/q + x/r = c
            p, q, r = sorted(rng.sample(range(2, 10), 3))
            L = math.lcm(p, q, r)
            sol = Fraction(L * rng.randint(1, 12))
            if rng.chance(0.4):
                sol = Fraction(rng.randint(1, 300), rng.randint(2, 7))
            rhs = sol / p + sol / q + sol / r
            eq = f"{v}/{p} + {v}/{q} + {v}/{r} = {fmt_frac(rhs)}"
            lines.append(f"Start with {eq}")
            lines.append(f"Multiply every term by {L}, the least common multiple of {p}, {q} and {r}.")
            lines.append(f"{L} ÷ {p} = {L // p}, {L} ÷ {q} = {L // q} and {L} ÷ {r} = {L // r}")
            lines.append(f"{L} × {fmt_frac(rhs)} = {fmt_frac(rhs * L)}")
            lines.append(f"So: {L // p}{v} + {L // q}{v} + {L // r}{v} = {fmt_frac(rhs * L)}")
            k = L // p + L // q + L // r
            lines.append(f"Collect like terms: {L // p} + {L // q} + {L // r} = {k}, so {k}{v} = {fmt_frac(rhs * L)}")
            _solve_both_sides(lines, Fraction(k), Fraction(0), Fraction(0), rhs * L, v)
        else:
            # (v + a)/b = (v - c)/d + e
            a, b, c, d, e = rng.randint(1, 20), rng.randint(2, 9), rng.randint(1, 20), rng.randint(2, 9), rng.randint(1, 9)
            if b == d:
                raise Retry
            bd = b * d
            sol = Fraction(bd * e - b * c - d * a, d - b)
            eq = f"({v} + {a})/{b} = ({v} - {c})/{d} + {e}"
            lines.append(f"Start with {eq}")
            lines.append(f"Multiply both sides by {b} × {d} = {bd}: {d}({v} + {a}) = {b}({v} - {c}) + {bd * e}")
            lines.append(f"Expand the brackets: {lin(Fraction(d), Fraction(d * a), v)} = {lin(Fraction(b), Fraction(-b * c), v)} + {bd * e}")
            lines.append(f"Combine the numbers on the right: {lin(Fraction(b), Fraction(-b * c), v)} + {bd * e} = "
                         f"{lin(Fraction(b), Fraction(bd * e - b * c), v)}")
            _solve_both_sides(lines, Fraction(d), Fraction(d * a), Fraction(b), Fraction(bd * e - b * c), v)
    lhs_s, rhs_s = eq.split(" = ")
    lines.append(f"Check: substituting {v} = {fmt_frac(sol)} into both sides gives "
                 f"{_sub(lhs_s, v, sol)} = {fmt_frac(_ev(lhs_s, v, sol))} and {_sub(rhs_s, v, sol)} = {fmt_frac(_ev(rhs_s, v, sol))}")
    lines.append(f"{v} = {fmt_frac(sol)}")
    ans = f"{v} = {fmt_frac(sol)}"
    instr, pid = phrase(rng, "linear_equation", LIN, v=v, eq=eq)
    if not instr.endswith((".", "?")):
        instr += "."
    check = f"{v} = ({fmt_frac(sol)}) | {_py(lhs_s)} == {_py(rhs_s)} and {v} == ({fmt_frac(sol)})"
    tags = (["negative"] if sol < 0 else []) + (["fraction"] if sol.denominator != 1 else [])
    return Example(instr, lines, ans, fmt_frac(sol), FAM, "linear_equation", level, check, f"lin|{eq}", pid, tags)


def _py(expr: str) -> str:
    import re

    e = expr.replace("×", "*")
    e = re.sub(r"(\d|\))\s*([a-z(])", r"\1*\2", e)
    return e


def _sub(expr: str, v: str, val: Fraction) -> str:
    import re

    s = fmt_frac(val)
    rep = f"({s})"
    out = re.sub(rf"(\d|\))\s*{v}", rf"\1 × {rep}", expr)
    out = re.sub(rf"(?<![a-z]){v}(?![a-z])", rep, out)
    out = re.sub(r"(\d)\(", r"\1 × (", out)
    return out


def _ev(expr: str, v: str, val: Fraction) -> Fraction:
    from ..verify import exact_eval  # evaluation helper only (exact arithmetic), not generator logic

    return exact_eval(_py(expr), {v: val})


# ------------------------------------------------------------------------------------------------ systems
SYS = ["Solve the system: {e1} and {e2}.", "Find {x} and {y} if {e1} and {e2}.",
       "Solve the simultaneous equations {e1} and {e2}.", "{e1} and {e2}. What are {x} and {y}?"]


def gen_system(rng: Rng, level: int) -> Example:
    x, y = rng.pick([("x", "y"), ("a", "b"), ("m", "n"), ("p", "q")])
    cmax = 6 if level == 4 else 12
    X, Y = rng.randint(-15 if level == 5 else 0, 20), rng.randint(-15 if level == 5 else 0, 20)
    a1, b1, a2, b2 = (rng.randint(-cmax if level == 5 else 1, cmax) for _ in range(4))
    if 0 in (a1, b1, a2, b2) or a1 * b2 - a2 * b1 == 0:
        raise Retry
    c1, c2 = a1 * X + b1 * Y, a2 * X + b2 * Y

    def eqs(a, b, c):
        return f"{term(Fraction(a), x, True)}{term(Fraction(b), y)} = {c}"

    e1, e2 = eqs(a1, b1, c1), eqs(a2, b2, c2)
    lines = [f"Equation 1: {e1}", f"Equation 2: {e2}"]
    L = abs(b1 * b2) // math.gcd(b1, b2)
    m1, m2 = L // b1, L // b2  # make y coefficients equal to L (with sign)
    A1, C1, A2, C2 = a1 * m1, c1 * m1, a2 * m2, c2 * m2
    if m1 == 1 and m2 == 1:
        lines.append(f"The {y} coefficients already match, so subtract the equations directly.")
    else:
        lines.append(f"Make the {y} coefficients match: multiply equation 1 by {neg(m1)} and equation 2 by {neg(m2)}")
        lines.append(f"{eqs(A1, L, C1)}")
        lines.append(f"{eqs(A2, L, C2)}")
    lines.append(f"Subtract the second from the first to remove {y}: {term(Fraction(A1 - A2), x, True)} = {C1 - C2}")
    if A1 - A2 != 1:
        lines.append(f"{x} = {C1 - C2} ÷ {neg(A1 - A2)} = {X}")
    lines.append(f"Substitute {x} = {X} into equation 1: {neg(a1)} × {neg(X)}{term(Fraction(b1), y)} = {c1}")
    lines.append(f"{a1 * X}{term(Fraction(b1), y)} = {c1}")
    rest = c1 - a1 * X
    lines.append(f"{term(Fraction(b1), y, True)} = {c1} - {neg(a1 * X)} = {rest}")
    if b1 != 1:
        lines.append(f"{y} = {rest} ÷ {neg(b1)} = {Y}")
    lines.append(f"Check in equation 2: {neg(a2)} × {neg(X)} + {neg(b2)} × {neg(Y)} = {c2}")
    ans = f"{x} = {X}, {y} = {Y}"
    lines.append(ans)
    instr, pid = phrase(rng, "system_2x2", SYS, e1=e1, e2=e2, x=x, y=y)
    check = f"{x} = {X}; {y} = {Y} | {_py(e1.split(' = ')[0])} == {c1} and {_py(e2.split(' = ')[0])} == {c2}"
    return Example(instr, lines, ans, ans, FAM, "system_2x2", level, check, f"sys|{e1}|{e2}", pid)


def neg(v) -> str:
    return f"({v})" if v < 0 else str(v)


# --------------------------------------------------------------------------------------------- substitution
SUBST = ["Evaluate {e} when {vals}.", "Find the value of {e} if {vals}.", "What is {e} when {vals}?",
         "Substitute {vals} into {e}. What do you get?"]


def gen_substitution(rng: Rng, level: int) -> Example:
    names = rng.sample(["a", "b", "c", "x", "y"], 2 if level >= 3 else 1)
    vals = {n: rng.randint(-9 if level >= 3 else 1, 12) for n in names}
    if 0 in vals.values():
        raise Retry
    nterms = {2: 2, 3: 3, 4: 4}[level]
    terms = []
    for _ in range(nterms):
        coef = rng.choice([c for c in range(-9 if level >= 3 else 2, 10) if c not in (-1, 0, 1)])
        mono = []
        while not mono:
            for n in names:
                pw = rng.randint(0, 2 if level in (2, 4) else 1)
                mono += [n] * pw
        terms.append((coef, mono))
    if all(not m for _, m in terms) or len({tuple(m) for _, m in terms}) < nterms:
        raise Retry

    def mono_s(m):
        out = ""
        for n in sorted(set(m)):
            k = m.count(n)
            out += n + (f"^{k}" if k > 1 else "")
        return out

    def term_s(c, m, first):
        body = mono_s(m)
        a = abs(c)
        core = (body if a == 1 and body else f"{a}{body}")
        if first:
            return ("-" if c < 0 else "") + core
        return f" {'-' if c < 0 else '+'} {core}"

    expr = "".join(term_s(c, m, i == 0) for i, (c, m) in enumerate(terms))
    vtxt = " and ".join(f"{n} = {vals[n]}" for n in names)
    lines = [f"Replace {' and '.join(f'{n} with {vals[n]}' for n in names)}."]
    total = 0
    pieces = []
    for c, m in terms:
        v = c * math.prod(vals[n] for n in m)
        if m:
            factors = ([] if c == 1 else [str(c) if c > 0 else f"({c})"]) + [f"({vals[n]})" if vals[n] < 0 else str(vals[n]) for n in m]
            if len(factors) > 1:
                lines.append(f"{term_s(c, m, True)}: {' × '.join(factors)} = {v}")
        pieces.append(v)
        total += v
    lines.append(" + ".join(f"({p})" if p < 0 else str(p) for p in pieces) + f" = {total}")
    instr, pid = phrase(rng, "substitution", SUBST, e=expr, vals=vtxt)
    py = " + ".join(f"({c})*" + "*".join(f"({vals[n]})" for n in m) if m else f"({c})" for c, m in terms)
    return Example(instr, lines, str(total), str(total), FAM, "substitution", level, f"{py} == {total}",
                   f"subst|{expr}|{vtxt}", pid)


SKILLS = [
    Skill("linear_equation", FAM, gen_linear, (1, 2, 3, 4, 5), 1.2, lambda L: {1: 6e3}.get(L, 1e9)),
    Skill("system_2x2", FAM, gen_system, (4, 5), 0.6),
    Skill("substitution", FAM, gen_substitution, (2, 3, 4), 0.5),
]
