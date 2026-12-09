"""Number theory.

  powers_roots        L1 squares 2-12 | L2 squares 13-31, cubes 2-9 | L3 square roots <= 4 digits, small powers
                      L4 square roots of 5-6 digit squares, cube roots of up to 6-digit cubes
  gcd_lcm             L2 2-digit | L3 3-digit, gcd or lcm | L4 4-6 digit | L5 three numbers
  prime_factorization L2 <= 999 | L3 <= 5 digits | L4 <= 7 digits with primes up to 97
"""
from __future__ import annotations

import math

from ..core import Example, Rng
from ..scratch import euclid_lines, long_mul
from .arithmetic import Retry
from .base import Skill, phrase

FAM = "number_theory"
PRIMES = [p for p in range(2, 100) if all(p % q for q in range(2, int(p**0.5) + 1))]


def _ord(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# ---------------------------------------------------------------------------------------- powers and roots
SQ = ["What is {b} squared?", "What is {b}^2?", "Calculate {b}^2.", "Find the square of {b}.", "Work out {b} × {b}."]
CU = ["What is {b} cubed?", "What is {b}^3?", "Calculate {b}^3.", "Find the cube of {b}."]
PW = ["What is {b}^{e}?", "Calculate {b} to the power of {e}.", "Evaluate {b}^{e}."]
SR = ["What is the square root of {n}?", "Find √{n}.", "Calculate the square root of {n}.",
      "{n} is a perfect square. What is its square root?"]
CR = ["What is the cube root of {n}?", "Find ∛{n}.", "{n} is a perfect cube. What is its cube root?"]


def gen_powers_roots(rng: Rng, level: int) -> Example:
    sk = "powers_roots"
    if level == 1:
        b = rng.randint(2, 12)
        lines = [f"{b}^2 = {b} × {b} = {b * b}"]
        instr, pid = phrase(rng, sk, SQ, b=b)
        return Example(instr, lines, str(b * b), str(b * b), FAM, sk, level, f"{b}**2 == {b * b}", f"sq|{b}", pid)
    if level == 2:
        if rng.chance(0.6):
            b = rng.randint(13, 31)
            lines = [f"{b}^2 means {b} × {b}."] + long_mul(b, b)
            instr, pid = phrase(rng, sk, SQ, b=b)
            return Example(instr, lines, str(b * b), str(b * b), FAM, sk, level, f"{b}**2 == {b * b}", f"sq|{b}", pid)
        b = rng.randint(2, 9)
        lines = [f"{b}^3 means {b} × {b} × {b}.", f"{b} × {b} = {b * b}", f"{b * b} × {b} = {b ** 3}"]
        instr, pid = phrase(rng, sk, CU, b=b)
        return Example(instr, lines, str(b**3), str(b**3), FAM, sk, level, f"{b}**3 == {b ** 3}", f"cu|{b}", pid)
    if level == 3:
        if rng.chance(0.35):
            b, e = rng.pick([(2, rng.randint(5, 12)), (3, rng.randint(4, 7)), (4, rng.randint(3, 6)),
                             (5, rng.randint(3, 6)), (6, 4), (7, 4)])
            lines = [f"{b}^{e} means multiplying {e} copies of {b}."]
            v = b
            for _ in range(e - 1):
                lines.append(f"{v} × {b} = {v * b}")
                v *= b
            lines.append(f"{b}^{e} = {v}")
            instr, pid = phrase(rng, sk, PW, b=b, e=e)
            return Example(instr, lines, str(v), str(v), FAM, sk, level, f"{b}**{e} == {v}", f"pw|{b}|{e}", pid)
        if rng.chance(0.3):
            r = rng.randint(11, 46)
            n = r**3
            t = r // 10 * 10
            lines = [f"{t} × {t} × {t} = {t ** 3} ≤ {n} < {t + 10} × {t + 10} × {t + 10} = {(t + 10) ** 3}, "
                     f"so the cube root is at least {t} and below {t + 10}"]
            lines += _last_digit_search(n, r, t, 3)
            instr, pid = phrase(rng, sk, CR, n=n)
            return Example(instr, lines, str(r), str(r), FAM, sk, level, f"{r}**3 == {n}", f"cr|{n}", pid)
        r = rng.randint(11, 99)
        n = r * r
        lo = r // 10 * 10
        lines = [f"{lo} × {lo} = {lo * lo} ≤ {n} < {lo + 10} × {lo + 10} = {(lo + 10) ** 2}, "
                 f"so the square root is at least {lo} and below {lo + 10}"]
        lines += _last_digit_search(n, r, lo, 2)
        instr, pid = phrase(rng, sk, SR, n=n)
        return Example(instr, lines, str(r), str(r), FAM, sk, level, f"sqrt({n}) == {r}", f"sr|{n}", pid)
    # level 4: square roots of 7-digit perfect squares, narrowing thousands -> hundreds -> tens
    r = rng.randint(1000, 3162)
    n = r * r
    th, h, t = r // 1000 * 1000, r // 100 * 100, r // 10 * 10
    lines = [f"{th} × {th} = {th * th} ≤ {n} < {th + 1000} × {th + 1000} = {(th + 1000) ** 2}",
             f"{h} × {h} = {h * h} ≤ {n} < {h + 100} × {h + 100} = {(h + 100) ** 2}",
             f"{t} × {t} = {t * t} ≤ {n} < {t + 10} × {t + 10} = {(t + 10) ** 2}, "
             f"so the square root is at least {t} and below {t + 10}"]
    lines += _last_digit_search(n, r, t, 2)
    instr, pid = phrase(rng, sk, SR, n=n)
    return Example(instr, lines, str(r), str(r), FAM, sk, level, f"sqrt({n}) == {r}", f"sr|{n}", pid)


def _last_digit_search(n: int, r: int, t: int, e: int) -> list[str]:
    """Try every candidate allowed by the last digit (always all of them, so traces never depend on luck)."""
    last = n % 10
    cands = [d for d in range(10) if d**e % 10 == last]
    word = "square" if e == 2 else "cube"
    lines = [f"{n} ends in {last}, and only numbers ending in {' or '.join(map(str, cands))} have a {word} ending in {last}"]
    for d in cands:
        c = t + d
        expr = " × ".join([str(c)] * e)
        verdict = "which matches" if c == r else ("too small" if c**e < n else "too big")
        lines.append(f"Try {c}: {expr} = {c ** e}, {verdict}")
    lines.append(f"So the {word} root of {n} is {r}, because {' × '.join([str(r)] * e)} = {n}")
    return lines


# ------------------------------------------------------------------------------------------------ gcd/lcm
GCD = ["What is the greatest common divisor of {a} and {b}?", "Find the GCD of {a} and {b}.",
       "What is the highest common factor of {a} and {b}?", "Find the greatest common factor of {a} and {b}."]
LCM = ["What is the least common multiple of {a} and {b}?", "Find the LCM of {a} and {b}.",
       "What is the lowest common multiple of {a} and {b}?", "Find the smallest number that both {a} and {b} divide."]
GCD3 = ["What is the greatest common divisor of {a}, {b} and {c}?", "Find the GCD of {a}, {b} and {c}."]
LCM3 = ["What is the least common multiple of {a}, {b} and {c}?", "Find the LCM of {a}, {b} and {c}."]


def _gcd_block(a: int, b: int) -> tuple[list[str], int]:
    lines, g = euclid_lines(a, b)
    lines.append(f"Check: {a} ÷ {g} = {a // g} and {b} ÷ {g} = {b // g}")
    lines.append(f"The greatest common divisor of {a} and {b} is {g}")
    return lines, g


def _lcm_block(a: int, b: int) -> tuple[list[str], int]:
    lines, g = euclid_lines(a, b)
    l = a // g * b
    lines.append(f"The LCM is {a} × {b} ÷ {g}. First {a} ÷ {g} = {a // g}")
    lines.append(f"Then {a // g} × {b} = {l}")
    return lines, l


def gen_gcd_lcm(rng: Rng, level: int) -> Example:
    sk = "gcd_lcm"
    dig = {2: (1, 9, 2, 12), 3: (2, 30, 3, 60), 4: (3, 300, 10, 999), 5: (2, 60, 2, 40)}[level]
    gmin, gmax, xmin, xmax = dig
    want_lcm = level >= 3 and rng.chance(0.5)
    if level == 5:
        g = rng.randint(gmin, gmax)
        xs = [rng.randint(xmin, xmax) for _ in range(3)]
        if len(set(xs)) < 3:
            raise Retry
        a, b, c = (g * x for x in xs)
        if want_lcm:
            l1, m = _lcm_block(a, b)
            l2, m2 = _lcm_block(m, c)
            lines = [f"First find the LCM of {a} and {b}."] + l1 + [f"Now find the LCM of {m} and {c}."] + l2
            lines.append(f"So the least common multiple of {a}, {b} and {c} is {m2}")
            instr, pid = phrase(rng, sk, LCM3, a=a, b=b, c=c)
            return Example(instr, lines, str(m2), str(m2), FAM, sk, level, f"lcm({a}, {b}, {c}) == {m2}",
                           f"lcm3|{a}|{b}|{c}", pid)
        l1, g1 = _gcd_block(a, b)
        l2, g2 = _gcd_block(g1, c) if g1 != c else ([], g1)
        lines = [f"First find the GCD of {a} and {b}."] + l1 + [f"Now find the GCD of {g1} and {c}."] + l2
        lines.append(f"So the greatest common divisor of {a}, {b} and {c} is {g2}")
        instr, pid = phrase(rng, sk, GCD3, a=a, b=b, c=c)
        return Example(instr, lines, str(g2), str(g2), FAM, sk, level, f"gcd({a}, {b}, {c}) == {g2}",
                       f"gcd3|{a}|{b}|{c}", pid)
    g = rng.randint(gmin, gmax)
    x, y = rng.randint(xmin, xmax), rng.randint(xmin, xmax)
    if x == y:
        raise Retry
    a, b = g * x, g * y
    cap = {2: 99, 3: 999, 4: 999999}[level]
    if max(a, b) > cap or (level == 4 and max(a, b) < 1000):
        raise Retry
    if want_lcm:
        lines, l = _lcm_block(a, b)
        instr, pid = phrase(rng, sk, LCM, a=a, b=b)
        return Example(instr, lines, str(l), str(l), FAM, sk, level, f"lcm({a}, {b}) == {l}", f"lcm|{a}|{b}", pid)
    lines, gg = _gcd_block(a, b)
    instr, pid = phrase(rng, sk, GCD, a=a, b=b)
    return Example(instr, lines, str(gg), str(gg), FAM, sk, level, f"gcd({a}, {b}) == {gg}", f"gcd|{a}|{b}", pid)


# --------------------------------------------------------------------------------------- prime factorisation
PF = ["Find the prime factorization of {n}.", "Write {n} as a product of prime factors.",
      "What is the prime factorization of {n}?", "Express {n} as a product of primes.",
      "Break {n} into its prime factors."]


def _pf_string(factors: list[int]) -> str:
    out = []
    for p in sorted(set(factors)):
        k = factors.count(p)
        out.append(f"{p}^{k}" if k > 1 else str(p))
    return " × ".join(out)


def _factor(n: int, pmax: int) -> list[int] | None:
    out = []
    for p in PRIMES:
        if p > pmax:
            break
        while n % p == 0:
            out.append(p)
            n //= p
    return out if n == 1 else None


def gen_prime_factorization(rng: Rng, level: int) -> Example:
    """Pick n uniformly in the level's range and keep it if it factors over small primes (uniform over valid n)."""
    sk = "prime_factorization"
    lo, hi, pmax, kmin = {2: (12, 999, 13, 3), 3: (1000, 99999, 97, 4), 4: (100000, 9999999, 97, 5)}[level]
    for _ in range(4000):
        n = rng.randint(lo, hi)
        factors = _factor(n, pmax)
        if factors and len(factors) >= kmin:
            break
    else:
        raise Retry
    lines = [f"Divide by the smallest prime that goes in, again and again."]
    cur = n
    for p in factors:
        if cur == p and p > 7 and p * p > cur:
            lines.append(f"{cur} is prime, because no prime up to {math.isqrt(cur)} divides it "
                         f"({math.isqrt(cur) + 1} × {math.isqrt(cur) + 1} = {(math.isqrt(cur) + 1) ** 2} > {cur})")
            lines[-1] = lines[-1].replace("(", "and ").replace(")", "")
            break
        lines.append(f"{cur} ÷ {p} = {cur // p}")
        cur //= p
    pf = _pf_string(factors)
    lines.append(f"{n} = {pf}")
    instr, pid = phrase(rng, sk, PF, n=n)
    primes = " and ".join(f"isprime({p})" for p in sorted(set(factors)))
    return Example(instr, lines, pf, pf, FAM, sk, level, f"{pf.replace('×', '*').replace('^', '**')} == {n} and {primes}",
                   f"pf|{n}", pid)


SKILLS = [
    Skill("powers_roots", FAM, gen_powers_roots, (1, 2, 3, 4), 0.6, lambda L: {1: 11, 2: 27, 3: 170, 4: 2100}[L]),
    Skill("gcd_lcm", FAM, gen_gcd_lcm, (2, 3, 4, 5), 0.6, lambda L: {2: 600}.get(L, 1e8), floor_tolerance=0.35),
    Skill("prime_factorization", FAM, gen_prime_factorization, (2, 3, 4), 0.4, lambda L: {2: 120, 3: 3000}.get(L, 1e6)),
]
