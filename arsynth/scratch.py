"""Pencil-and-paper trace builders. Every line containing a relation is machine-checkable."""
from __future__ import annotations

from fractions import Fraction

from .core import F, decimal_places, fmt

_INT_PLACES = [
    "ones", "tens", "hundreds", "thousands", "ten-thousands", "hundred-thousands", "millions",
    "ten-millions", "hundred-millions", "billions", "ten-billions", "hundred-billions", "trillions",
    "ten-trillions", "hundred-trillions",
]
_DEC_PLACES = ["tenths", "hundredths", "thousandths", "ten-thousandths", "hundred-thousandths"]


def place_name(exp: int) -> str:
    if exp >= 0:
        return _INT_PLACES[exp] if exp < len(_INT_PLACES) else f"10^{exp} place"
    return _DEC_PLACES[-exp - 1]


def _scale(*xs: Fraction) -> tuple[int, list[int]]:
    k = max(decimal_places(F(x)) for x in xs)
    return k, [int(F(x) * 10**k) for x in xs]


def column_add(a, b) -> list[str]:
    """a + b for non-negative terminating decimals, right to left with carries."""
    a, b = F(a), F(b)
    assert a >= 0 and b >= 0
    k, (A, B) = _scale(a, b)
    sa, sb = str(A), str(B)
    n = max(len(sa), len(sb))
    lines = [f"Line up the place values and add column by column, right to left: {fmt(a)} + {fmt(b)}"]
    carry = 0
    for p in range(n):
        da = int(sa[-1 - p]) if p < len(sa) else None
        db = int(sb[-1 - p]) if p < len(sb) else None
        terms = [d for d in (da, db) if d is not None] + ([carry] if carry else [])
        name = place_name(p - k)
        s = sum(terms)
        if len(terms) == 1:
            lines.append(f"{name}: {s} → write {s}")
            carry = 0
            continue
        expr = " + ".join(map(str, terms))
        if s >= 10:
            lines.append(f"{name}: {expr} = {s} → write {s % 10}, carry {s // 10}")
            carry = s // 10
        else:
            lines.append(f"{name}: {expr} = {s} → write {s}")
            carry = 0
    if carry:
        lines.append(f"{place_name(n - k)}: carry {carry} → write {carry}")
    lines.append(f"{fmt(a)} + {fmt(b)} = {fmt(a + b)}")
    return lines


def column_sub(a, b) -> list[str]:
    """a - b with a >= b >= 0, right to left with borrowing."""
    a, b = F(a), F(b)
    assert a >= b >= 0
    k, (A, B) = _scale(a, b)
    sa, sb = str(A), str(B)
    lines = [f"Line up the place values and subtract column by column, right to left: {fmt(a)} - {fmt(b)}"]
    borrow = 0
    for p in range(len(sa)):
        ta = int(sa[-1 - p])
        tb = int(sb[-1 - p]) if p < len(sb) else 0
        name = place_name(p - k)
        parts = []
        eff = ta
        if borrow:
            eff = ta - 1
            parts.append(f"{ta} - 1 = {eff} after the borrow")
        if eff < tb:
            parts.append(f"{eff} < {tb}, borrow 10: {eff} + 10 = {eff + 10}; {eff + 10} - {tb} = {eff + 10 - tb}")
            borrow = 1
        else:
            if p >= len(sb) and not borrow:
                parts.append(f"{eff} → write {eff}")
            else:
                parts.append(f"{eff} - {tb} = {eff - tb}")
            borrow = 0
        lines.append(f"{name}: " + "; ".join(parts))
    assert borrow == 0
    lines.append(f"{fmt(a)} - {fmt(b)} = {fmt(a - b)}")
    return lines


def times_one_digit(a: int, d: int, conclude: bool = True) -> str:
    """One line: a × d digit by digit with carries (d in 2..9)."""
    sa = str(a)
    segs = []
    carry = 0
    for ch in reversed(sa):
        x = int(ch)
        v = x * d + carry
        expr = f"{x} × {d}" + (f" + {carry}" if carry else "")
        if v >= 10:
            segs.append(f"{expr} = {v} → write {v % 10}, carry {v // 10}")
        else:
            segs.append(f"{expr} = {v} → write {v}")
        carry = v // 10
    if carry:
        segs.append(f"carry {carry} → write {carry}")
    return f"{a} × {d}: " + "; ".join(segs) + (f"; so {a} × {d} = {a * d}" if conclude else "")


def long_mul(a: int, b: int) -> list[str]:
    """a × b (non-negative ints) by partial products over the digits of b."""
    assert a >= 0 and b >= 0
    sb = str(b)
    if a < 10 and b < 10:
        return [f"{a} × {b} = {a * b}"]
    if len(sb) == 1:
        if b <= 1:
            return [f"{a} × {b} = {a * b}"]
        return [times_one_digit(a, b, conclude=False), f"{a} × {b} = {a * b}"]
    lines = [f"Multiply {a} by each digit of {b}, shift, then add the partial products."]
    partials = []
    for j, ch in enumerate(reversed(sb)):
        d = int(ch)
        if d == 0:
            lines.append(f"{place_name(j)} digit 0: {a} × 0 = 0")
            continue
        if d == 1:
            lines.append(f"{place_name(j)} digit 1: {a} × 1 = {a}")
        else:
            lines.append(f"{place_name(j)} digit {d}: " + times_one_digit(a, d))
        p = a * d
        if j:
            lines.append(f"shift {j} place{'s' if j > 1 else ''}: {p} × {10 ** j} = {p * 10 ** j}")
        partials.append(p * 10**j)
    total = partials[0]
    for p in partials[1:]:
        lines.append(f"add: {total} + {p} = {total + p}")
        total += p
    lines.append(f"{a} × {b} = {a * b}")
    return lines


def euclid_lines(a: int, b: int) -> tuple[list[str], int]:
    """Euclid's algorithm for gcd(a, b), one division per line."""
    a, b = max(a, b), min(a, b)
    lines = [f"Find the greatest common divisor of {a} and {b} with Euclid's algorithm:"]
    while b:
        q, r = divmod(a, b)
        lines.append(f"{a} = {q} × {b} + {r}")
        a, b = b, r
    lines.append(f"The last non-zero remainder is {a}, so the greatest common divisor is {a}")
    return lines, a


def simplify_lines(n: int, d: int, euclid: bool = False) -> tuple[list[str], int, int]:
    """Reduce n/d (d > 0) to lowest terms, showing the common factor (always via Euclid when euclid=True)."""
    import math

    g = math.gcd(abs(n), d)
    if g == 1 and not (euclid and n != 0 and d != 1):
        return [f"{n} and {d} have no common factor greater than 1, so {n}/{d} is in lowest terms"], n, d
    lines = []
    if g == 1:
        el, _ = euclid_lines(abs(n), d)
        return el + [f"So {n}/{d} is already in lowest terms"], n, d
    if euclid or max(abs(n), d) > 144:
        el, g = euclid_lines(abs(n), d)
        lines += el
    else:
        lines.append(f"{abs(n)} and {d} are both divisible by {g}")
    lines.append(f"Divide the top and bottom by {g}: {n} ÷ {g} = {n // g} and {d} ÷ {g} = {d // g}")
    rn, rd = n // g, d // g
    lines.append(f"{n}/{d} = {rn}/{rd}" if rd != 1 else f"{n}/{d} = {rn}")
    return lines, rn, rd


def long_div(a: int, b: int, places: int = 0) -> tuple[list[str], int, int, Fraction]:
    """Long division a ÷ b. Returns (lines, int_quotient, remainder, exact_value_if_decimal).

    With places > 0 the division continues past the decimal point until it terminates (must within `places`).
    The final line is left to the caller (remainder form vs decimal form).
    """
    assert a >= 0 and b >= 1
    sa = str(a)
    lines = [f"Long division: {a} ÷ {b}."]
    i = 0
    cur = 0
    while i < len(sa) and (cur < b or i == 0):
        cur = cur * 10 + int(sa[i])
        i += 1
        if cur >= b:
            break
    if cur >= b:
        lines.append(f"Take the leading digits: {cur} ≥ {b}")
    else:
        lines.append(f"{a} < {b}, so the whole-number part of the quotient is 0")
    qdigits = []

    def step(c: int) -> int:
        q = c // b
        lines.append(
            f"{c} ÷ {b}: {b} × {q} = {b * q} ≤ {c} < {b} × {q + 1} = {b * (q + 1)}; {c} - {b * q} = {c - b * q}"
        )
        qdigits.append(str(q))
        return c - b * q

    if cur >= b:
        r = step(cur)
    else:
        r = cur
        qdigits.append("0")
    while i < len(sa):
        nd = int(sa[i])
        i += 1
        lines.append(f"bring down {nd}: {r} × 10 + {nd} = {r * 10 + nd}")
        r = step(r * 10 + nd)
    q_int = int("".join(qdigits))
    lines.append(f"Whole-number quotient {q_int}, remainder {r} < {b}")
    value = Fraction(q_int)
    if places and r:
        lines.append("Write a decimal point and keep dividing:")
        dec = []
        while r and len(dec) < places:
            lines.append(f"bring down 0: {r} × 10 + 0 = {r * 10}")
            q = (r * 10) // b
            lines.append(
                f"{r * 10} ÷ {b}: {b} × {q} = {b * q} ≤ {r * 10} < {b} × {q + 1} = {b * (q + 1)}; "
                f"{r * 10} - {b * q} = {r * 10 - b * q}"
            )
            dec.append(q)
            r = r * 10 - b * q
        if r:
            raise ValueError("division does not terminate within places")
        value = Fraction(q_int) + sum(Fraction(d, 10 ** (n + 1)) for n, d in enumerate(dec))
    return lines, q_int, r, value
