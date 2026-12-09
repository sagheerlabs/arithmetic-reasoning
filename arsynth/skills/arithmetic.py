"""Whole-number and decimal arithmetic with pencil-and-paper traces.

Level ranges (operands):
  addition       L1 1-2 digits | L2 3 digits or 1-place decimals | L3 4-5 digits, 2-place decimals, 3 addends
                 L4 6-7 digits, 3-place decimals, 3 addends of 5-6 digits | L5 8-12 digits, 4 addends of 6-8 digits
  subtraction    same digit bands; negative results from L3; forced zero-borrow chains at L4-L5
  multiplication L1 tables / 2-digit x 1-digit | L2 3x1, 2x2 | L3 3-4 x 2, decimals | L4 4-5 x 3-4 | L5 6-8 x 4-5
  division       L1 facts | L2 3-digit / 1-digit | L3 4-5 / 1-2 (remainder, decimal) | L4 6-8 / 2-3 | L5 9-12 / 3-5
  signed         L2 one op, 2-digit | L3 one op, 3-digit | L4 chains of 4 | L5 chains of 6
  order_of_ops   L1 2 ops | L2 2-3 ops, brackets | L3 3-4 ops | L4 5-6 ops, powers, negatives | L5 7-9 ops
  comparison     L1 integers | L2 decimals | L3 fractions | L4 order 4 mixed values | L5 order 6 incl. percents
  rounding       L1 nearest ten | L2 nearest hundred / decimal places
"""
from __future__ import annotations

from fractions import Fraction

from ..core import Example, F, Rng, decimal_places, fmt, lit
from ..scratch import column_add, column_sub, long_div, long_mul, place_name
from .base import Skill, neg, phrase

FAM = "arithmetic"


class Retry(Exception):
    pass


# ------------------------------------------------------------------------------------------------ addition
ADD2 = [
    "What is {a} + {b}?", "Calculate {a} + {b}.", "Add {a} and {b}.", "Find the sum of {a} and {b}.",
    "Compute {a} plus {b}.", "What do you get when you add {a} to {b}?", "Work out {a} + {b}.",
    "Evaluate {a} + {b}.", "What is the total of {a} and {b}?", "{a} + {b} = ?", "Find {a} + {b}.",
    "What is {a} plus {b}?",
]
ADDN = [
    "What is {expr}?", "Find the sum of {lst}.", "Add {lst}.", "Calculate {expr}.", "What is the total of {lst}?",
    "Work out {expr}.",
]


def _lst(xs: list[str]) -> str:
    return ", ".join(xs[:-1]) + " and " + xs[-1]


def gen_addition(rng: Rng, level: int) -> Example:
    r = rng.random()
    if level == 1:
        nums = [rng.digits_pos(rng.randint(1, 2)), rng.digits_pos(rng.randint(1, 2))]
    elif level == 2:
        if r < 0.3:
            nums = [rng.decimal(rng.randint(1, 3), 1), rng.decimal(rng.randint(1, 3), rng.randint(0, 1))]
        else:
            nums = [rng.digits_pos(3), rng.digits_pos(rng.randint(2, 3))]
    elif level == 3:
        if r < 0.5:
            nums = [rng.digits_pos(rng.randint(4, 5)), rng.digits_pos(rng.randint(3, 5))]
        elif r < 0.75:
            nums = [rng.decimal(rng.randint(2, 4), rng.randint(1, 2)), rng.decimal(rng.randint(1, 4), rng.randint(0, 2))]
        else:
            nums = [rng.digits_pos(rng.randint(3, 4)) for _ in range(3)]
    elif level == 4:
        if r < 0.45:
            nums = [rng.digits_pos(rng.randint(6, 7)), rng.digits_pos(rng.randint(5, 7))]
        elif r < 0.7:
            nums = [rng.decimal(rng.randint(4, 6), rng.randint(2, 3)), rng.decimal(rng.randint(3, 6), rng.randint(1, 3))]
        else:
            nums = [rng.digits_pos(rng.randint(5, 6)) for _ in range(3)]
    else:
        if r < 0.45:
            nums = [rng.digits_pos(rng.randint(8, 12)), rng.digits_pos(rng.randint(7, 12))]
        elif r < 0.7:
            nums = [rng.decimal(rng.randint(6, 9), 3), rng.decimal(rng.randint(5, 9), rng.randint(1, 3))]
        else:
            nums = [rng.digits_pos(rng.randint(6, 8)) for _ in range(4)]
    nums = [F(x) for x in nums]
    total = sum(nums, Fraction(0))
    strs = [fmt(x) for x in nums]
    lines: list[str] = []
    run = nums[0]
    for i, x in enumerate(nums[1:]):
        if len(nums) > 2:
            lines.append(f"Step {i + 1}: add {fmt(x)} to the running total {fmt(run)}.")
        lines += column_add(run, x)
        run += x
    if len(nums) > 2:
        lines.append(f"{' + '.join(strs)} = {fmt(total)}")
    if len(nums) == 2:
        instr, pid = phrase(rng, "addition", ADD2, a=strs[0], b=strs[1])
    else:
        instr, pid = phrase(rng, "addition", ADDN, expr=" + ".join(strs), lst=_lst(strs))
    tags = ["decimal"] if any(x.denominator != 1 for x in nums) else []
    return Example(instr, lines, fmt(total), fmt(total), FAM, "addition", level,
                   f"{' + '.join(lit(x) for x in nums)} == {lit(total)}", "addition|" + "|".join(strs), pid, tags)


# --------------------------------------------------------------------------------------------- subtraction
SUB = [
    "What is {a} - {b}?", "Subtract {b} from {a}.", "Calculate {a} minus {b}.", "Compute {a} - {b}.",
    "Evaluate {a} - {b}.", "{a} - {b} = ?", "What is {b} less than {a}?", "Work out {a} - {b}.",
    "Find {a} - {b}.", "What do you get when you subtract {b} from {a}?", "What is {a} minus {b}?",
]


def _with_zeros(rng: Rng, d: int) -> int:
    """A d-digit number with a run of zeros, to force borrowing across zeros."""
    s = list(str(rng.digits_pos(d)))
    start = rng.randint(1, max(1, d - 2))
    for i in range(start, min(d, start + rng.randint(2, max(2, d - 1)))):
        s[i] = "0"
    return int("".join(s))


def gen_subtraction(rng: Rng, level: int) -> Example:
    r = rng.random()
    neg_ok = level >= 3 and rng.chance(0.3)
    if level == 1:
        a = rng.digits_pos(2)
        b = rng.randint(1, a)
    elif level == 2:
        if r < 0.3:
            a, b = rng.decimal(rng.randint(2, 3), 1), rng.decimal(rng.randint(1, 2), rng.randint(0, 1))
        else:
            a, b = rng.digits_pos(3), rng.digits_pos(rng.randint(2, 3))
    elif level == 3:
        if r < 0.3:
            a, b = rng.decimal(rng.randint(2, 4), rng.randint(1, 2)), rng.decimal(rng.randint(1, 4), rng.randint(1, 2))
        else:
            a, b = rng.digits_pos(rng.randint(4, 5)), rng.digits_pos(rng.randint(3, 5))
    elif level == 4:
        if r < 0.4:
            a, b = _with_zeros(rng, rng.randint(6, 7)), rng.digits_pos(rng.randint(4, 6))
        elif r < 0.65:
            a, b = rng.decimal(rng.randint(4, 6), rng.randint(2, 3)), rng.decimal(rng.randint(3, 6), rng.randint(1, 3))
        else:
            a, b = rng.digits_pos(rng.randint(6, 7)), rng.digits_pos(rng.randint(5, 7))
    else:
        if r < 0.4:
            a, b = _with_zeros(rng, rng.randint(8, 12)), rng.digits_pos(rng.randint(6, 10))
        elif r < 0.65:
            a, b = rng.decimal(rng.randint(6, 9), 3), rng.decimal(rng.randint(5, 9), rng.randint(1, 3))
        else:
            a, b = rng.digits_pos(rng.randint(8, 12)), rng.digits_pos(rng.randint(7, 12))
    a, b = F(a), F(b)
    if a == b:
        raise Retry
    if (a < b) and not neg_ok or (a > b and neg_ok):
        a, b = b, a
    sa, sb = fmt(a), fmt(b)
    if a >= b:
        lines = column_sub(a, b)
        pool = SUB
    else:
        lines = [f"{sa} < {sb}, so the result is negative: {sa} - {sb} = -({sb} - {sa})"]
        lines += column_sub(b, a)
        lines.append(f"{sa} - {sb} = {fmt(a - b)}")
        pool = SUB[:6]
    instr, pid = phrase(rng, "subtraction", pool, a=sa, b=sb)
    tags = (["decimal"] if a.denominator != 1 or b.denominator != 1 else []) + (["negative"] if a < b else [])
    return Example(instr, lines, fmt(a - b), fmt(a - b), FAM, "subtraction", level,
                   f"{lit(a)} - {lit(b)} == {lit(a - b)}", f"subtraction|{sa}|{sb}", pid, tags)


# ------------------------------------------------------------------------------------------ multiplication
MUL = [
    "What is {a} × {b}?", "Calculate {a} × {b}.", "Multiply {a} by {b}.", "Find the product of {a} and {b}.",
    "Compute {a} times {b}.", "What do you get when you multiply {a} by {b}?", "Work out {a} × {b}.",
    "Evaluate {a} × {b}.", "{a} × {b} = ?", "What is {a} times {b}?", "Find {a} × {b}.",
]


def mul_lines(a: Fraction, b: Fraction) -> list[str]:
    """Trace for a × b (non-negative, decimals allowed)."""
    ka, kb = decimal_places(a), decimal_places(b)
    A, B = int(a * 10**ka), int(b * 10**kb)
    big, small = (A, B) if A >= B else (B, A)
    lines = []
    if ka or kb:
        lines.append(f"Multiply without the decimal points first: {A} × {B}.")
    elif (big, small) != (A, B) and big >= 10:
        lines.append(f"Multiplication can be done in either order, so work out {big} × {small}.")
    lines += long_mul(big, small) if big >= 10 or ka or kb else long_mul(A, B)
    if ka or kb:
        p = a * b
        k = ka + kb
        lines.append(
            f"{fmt(a)} has {ka} decimal place{'s' if ka != 1 else ''} and {fmt(b)} has {kb}, so the product has {k}: "
            f"{A * B} ÷ {10 ** k} = {fmt(p)}"
        )
        lines.append(f"{fmt(a)} × {fmt(b)} = {fmt(p)}")
    elif (big, small) != (A, B) and big >= 10:
        lines.append(f"{A} × {B} = {A * B}")
    return lines


def gen_multiplication(rng: Rng, level: int) -> Example:
    r = rng.random()
    if level == 1:
        a, b = (rng.randint(2, 9), rng.randint(2, 12)) if r < 0.6 else (rng.digits_pos(2), rng.randint(2, 9))
    elif level == 2:
        a, b = (rng.digits_pos(3), rng.randint(2, 9)) if r < 0.5 else (rng.digits_pos(2), rng.digits_pos(2))
    elif level == 3:
        if r < 0.25:
            a, b = rng.decimal(rng.randint(1, 3), 1), rng.decimal(rng.randint(1, 2), 1)
        else:
            a, b = rng.digits_pos(rng.randint(3, 4)), rng.digits_pos(2)
    elif level == 4:
        if r < 0.25:
            a, b = rng.decimal(rng.randint(2, 4), rng.randint(1, 2)), rng.decimal(rng.randint(1, 3), rng.randint(1, 2))
        else:
            a, b = rng.digits_pos(rng.randint(4, 5)), rng.digits_pos(rng.randint(3, 4))
    else:
        if r < 0.2:
            a, b = rng.decimal(rng.randint(4, 6), rng.randint(2, 3)), rng.decimal(rng.randint(3, 4), rng.randint(1, 2))
        else:
            a, b = rng.digits_pos(rng.randint(6, 8)), rng.digits_pos(rng.randint(4, 5))
    a, b = F(a), F(b)
    if rng.chance(0.35):
        a, b = b, a
    p = a * b
    instr, pid = phrase(rng, "multiplication", MUL, a=fmt(a), b=fmt(b))
    tags = ["decimal"] if a.denominator != 1 or b.denominator != 1 else []
    return Example(instr, mul_lines(a, b), fmt(p), fmt(p), FAM, "multiplication", level,
                   f"{lit(a)} * {lit(b)} == {lit(p)}", f"multiplication|{fmt(a)}|{fmt(b)}", pid, tags)


# ------------------------------------------------------------------------------------------------ division
DIV_EXACT = [
    "What is {a} ÷ {b}?", "Divide {a} by {b}.", "Calculate {a} ÷ {b}.", "What is {a} divided by {b}?",
    "Compute {a} ÷ {b}.", "How many times does {b} go into {a}?", "Work out {a} ÷ {b}.", "Find {a} ÷ {b}.",
]
DIV_REM = [
    "Divide {a} by {b}. Give the quotient and the remainder.",
    "What is {a} ÷ {b}, as a quotient and remainder?",
    "Find the quotient and remainder when {a} is divided by {b}.",
    "Use long division to find {a} ÷ {b}. Give the quotient and the remainder.",
    "What are the quotient and remainder of {a} ÷ {b}?",
]
DIV_DEC = [
    "What is {a} ÷ {b}? Give the exact decimal answer.",
    "Divide {a} by {b} and write the result as a decimal.",
    "Calculate {a} ÷ {b} as an exact decimal.",
    "Find the exact decimal value of {a} ÷ {b}.",
]


def _two_five(n: int) -> tuple[int, int]:
    """Split n into (2^i 5^j part, rest)."""
    tf = 1
    while n % 2 == 0:
        n //= 2
        tf *= 2
    while n % 5 == 0:
        n //= 5
        tf *= 5
    return tf, n


def gen_division(rng: Rng, level: int) -> Example:
    da, db = {1: (0, 0), 2: (3, 1), 3: ((4, 5), (1, 2)), 4: ((6, 7), (2, 3)), 5: ((9, 12), (3, 5))}[level]
    mode = "exact"
    if level == 1:
        b, q = rng.randint(2, 9), rng.randint(2, 12)
        a = b * q
        lines = [f"{b} × {q} = {a}, so {a} ÷ {b} = {q}"]
        instr, pid = phrase(rng, "division", DIV_EXACT, a=a, b=b)
        return Example(instr, lines, str(q), str(q), FAM, "division", level, f"{a} / {b} == {q}",
                       f"division|{a}|{b}", pid)
    if level == 2:
        b = rng.randint(2, 9)
        q = rng.randint(max(12, -(-100 // b)), 999 // b)
        a = b * q
    else:
        b = rng.digits_pos(rng.randint(*db))
        if b < 2:
            raise Retry
        r = rng.random()
        lo, hi = 10 ** (rng.randint(*da) - 1), None
        hi = lo * 10 - 1
        if r < 0.35:
            q = rng.randint(-(-lo // b), hi // b)
            a = b * q
        elif r < 0.75:
            mode = "remainder"
            a = rng.randint(lo, hi)
            if a % b == 0:
                raise Retry
        else:
            mode = "decimal"
            tf, rest = _two_five(b)
            places = max(_two_five_exp(tf))
            if tf == 1 or places > (3 if level < 5 else 4):
                raise Retry
            m = rng.randint(-(-lo // rest), hi // rest)
            a = rest * m
            if a % b == 0:
                raise Retry
    places = 4 if mode == "decimal" else 0
    lines, q, rem, value = long_div(a, b, places)
    if mode == "exact":
        lines.append(f"{a} ÷ {b} = {q}")
        ans = av = str(q)
        check = f"{a} / {b} == {q}"
        instr, pid = phrase(rng, "division", DIV_EXACT, a=a, b=b)
    elif mode == "remainder":
        lines.append(f"Check: {b} × {q} + {rem} = {a}")
        lines.append(f"{a} ÷ {b} = {q} remainder {rem}")
        ans = av = f"{q} remainder {rem}"
        check = f"{b} * {q} + {rem} == {a} and {rem} < {b}"
        instr, pid = phrase(rng, "division", DIV_REM, a=a, b=b)
    else:
        lines.append(f"{a} ÷ {b} = {fmt(value)}")
        ans = av = fmt(value)
        check = f"{a} / {b} == {lit(value)}"
        instr, pid = phrase(rng, "division", DIV_DEC, a=a, b=b)
    tags = {"remainder": ["remainder"], "decimal": ["decimal"]}.get(mode, [])
    return Example(instr, lines, ans, av, FAM, "division", level, check, f"division|{a}|{b}|{mode}", pid, tags)


def _two_five_exp(tf: int) -> tuple[int, int]:
    i = j = 0
    while tf % 2 == 0:
        tf //= 2
        i += 1
    while tf % 5 == 0:
        tf //= 5
        j += 1
    return i, j


# ---------------------------------------------------------------------------------------- signed integers
SIGNED = [
    "What is {e}?", "Calculate {e}.", "Evaluate {e}.", "Simplify {e}.", "Work out {e}.", "Find the value of {e}.",
    "Compute {e}.",
]


def _signed_pair(x: int, op: str, y: int) -> tuple[list[str], int]:
    sx, sy = str(x), neg(str(y))
    lines = []
    if op == "-":
        lines.append(f"Subtracting a number is the same as adding its opposite: {sx} - {sy} = {sx} + {neg(str(-y))}")
        y, op, sy = -y, "+", neg(str(-y))
    if op == "+":
        res = x + y
        if x < 0 and y < 0:
            lines.append(f"Both numbers are negative, so add their sizes and keep the minus sign: {-x} + {-y} = {-x - y}")
        elif x >= 0 and y >= 0:
            pass
        else:
            big, small = max(abs(x), abs(y)), min(abs(x), abs(y))
            sign_from = x if abs(x) >= abs(y) else y
            lines.append(f"The signs differ, so subtract the smaller size from the larger: {big} - {small} = {big - small}")
            if big == small:
                lines.append("The sizes are equal, so the result is 0")
            else:
                lines.append(f"The larger size belongs to {sign_from}, so the result is "
                             f"{'negative' if sign_from < 0 else 'positive'}")
        lines.append(f"{sx} + {sy} = {res}")
        return lines, res
    if op == "×":
        res = x * y
        sign = "negative" if (x < 0) != (y < 0) and res != 0 else "positive"
        rule = "one factor is negative" if (x < 0) != (y < 0) else ("both factors are negative" if x < 0 else "both factors are positive")
        lines.append(f"Multiply the sizes: {abs(x)} × {abs(y)} = {abs(res)}")
        lines.append(f"Since {rule}, the product is {sign}: {sx} × {sy} = {res}")
        return lines, res
    res = Fraction(x, y)
    assert res.denominator == 1
    res = int(res)
    rule = "exactly one number is negative" if (x < 0) != (y < 0) else "the signs match"
    lines.append(f"Divide the sizes: {abs(x)} ÷ {abs(y)} = {abs(res)}")
    lines.append(f"Since {rule}, the quotient is {'negative' if res < 0 else 'positive'}: {sx} ÷ {sy} = {res}")
    return lines, res


def gen_signed(rng: Rng, level: int) -> Example:
    size = {2: 99, 3: 999, 4: 999, 5: 9999}[level]
    nterms = {2: 2, 3: 3, 4: rng.randint(4, 5), 5: rng.randint(6, 7)}[level]
    # A chain uses one precedence class only (+/- or ×/÷), so working left to right is correct.
    # Mixed-precedence expressions belong to order_of_operations.
    ops_pool = ["+", "-"] if level == 2 or rng.chance(0.6) else ["×", "÷"]
    if ops_pool == ["×", "÷"]:
        size = {3: 30, 4: 30, 5: 60}[level]
        nterms = {3: 3, 4: 4, 5: 5}[level]

    def val():
        v = rng.randint(1, size)
        return -v if rng.chance(0.5) else v

    terms = [val()]
    ops = []
    run = terms[0]
    for _ in range(nterms - 1):
        op = rng.pick(ops_pool)
        if op == "÷":
            cap = 12 if level == 3 else size
            divs = [d for d in range(2, min(abs(run), cap) + 1) if run % d == 0] if run else []
            if not divs:
                op = "×"
            else:
                y = rng.pick(divs) * (-1 if rng.chance(0.5) else 1)
        if op == "×" and level == 3:
            y = rng.randint(2, 12) * (-1 if rng.chance(0.5) else 1)
        elif op != "÷":
            y = val()
        if op == "×" and abs(run * y) > 10**7:
            raise Retry
        ops.append(op)
        terms.append(y)
        run = {"+": run + y, "-": run - y, "×": run * y, "÷": run // y if y else 0}[op]
    if not any(t < 0 for t in terms):
        terms[rng.randrange(len(terms))] *= -1
        # recompute with the flipped sign
    expr = str(terms[0]) + "".join(f" {o} {neg(str(t))}" for o, t in zip(ops, terms[1:]))
    lines = []
    if len(terms) > 2:
        lines.append("Work from left to right, one operation at a time.")
    run = terms[0]
    for o, t in zip(ops, terms[1:]):
        if o == "÷" and (t == 0 or run % t):
            raise Retry
        pl, run = _signed_pair(run, o, t)
        lines += pl
    if len(terms) > 2:
        lines.append(f"{expr} = {run}")
    instr, pid = phrase(rng, "signed_numbers", SIGNED, e=expr)
    check = expr.replace("×", "*").replace("÷", "/") + f" == {lit(run)}"
    return Example(instr, lines, str(run), str(run), FAM, "signed_numbers", level, check,
                   f"signed|{expr}", pid, ["negative"])


# ------------------------------------------------------------------------------------- order of operations
OOO = [
    "What is {e}?", "Evaluate {e}.", "Calculate {e}.", "Work out {e}.", "Find the value of {e}.",
    "Simplify {e}.", "Compute {e}, using the order of operations.", "What is the value of {e}?",
]
_PREC = {"+": 1, "-": 1, "×": 2, "÷": 2, "^": 3}


class Node:
    __slots__ = ("op", "l", "r", "v")

    def __init__(self, op=None, l=None, r=None, v=None):
        self.op, self.l, self.r, self.v = op, l, r, v

    @property
    def leaf(self):
        return self.op is None


def _render(n: Node, parent_prec=0, right=False) -> str:
    if n.leaf:
        s = fmt(n.v)
        return f"({s})" if n.v < 0 else s
    p = _PREC[n.op]
    if n.op == "^":
        s = f"{_render(n.l, 4)}^{_render(n.r, 4)}"
    else:
        s = f"{_render(n.l, p)} {n.op} {_render(n.r, p, True)}"
    if p < parent_prec or (p == parent_prec and right):
        return f"({s})"
    return s


def _value(n: Node) -> Fraction:
    if n.leaf:
        return n.v
    a, b = _value(n.l), _value(n.r)
    return {"+": a + b, "-": a - b, "×": a * b, "÷": a / b if b else None, "^": a ** int(b)}[n.op]


def _reduce_once(n: Node) -> bool:
    """Evaluate the leftmost operation whose operands are both numbers. Returns True if something changed."""
    if n.leaf:
        return False
    if n.l.leaf and n.r.leaf:
        n.v, n.op, n.l, n.r = _value(n), None, None, None
        return True
    return _reduce_once(n.l) or _reduce_once(n.r)


def _small_divisors(v: int, cap: int) -> list[int]:
    v = abs(v)
    return [d for d in range(2, min(cap, v) + 1) if v % d == 0]


def gen_order_of_operations(rng: Rng, level: int) -> Example:
    n_ops = {1: 2, 2: rng.randint(2, 3), 3: rng.randint(3, 4), 4: rng.randint(5, 6), 5: rng.randint(7, 9)}[level]
    leaf_max = {1: 20, 2: 99, 3: 999, 4: 999, 5: 9999}[level]
    mul_cap = {1: 9, 2: 12, 3: 30, 4: 30, 5: 60}[level]
    root_max = {1: 60, 2: 300, 3: 3000, 4: 5000, 5: 30000}[level]
    allow_neg = level >= 4
    allow_pow = level >= 4

    def make(k: int, v: int) -> Node:
        if k == 0:
            if abs(v) > leaf_max or (v < 0 and not allow_neg) or v == 0:
                raise Retry
            if allow_pow and rng.chance(0.25):
                for e in (3, 2):
                    b = round(abs(v) ** (1 / e)) if v > 0 else 0
                    for bb in (b - 1, b, b + 1):
                        if bb >= 2 and bb**e == v:
                            return Node("^", Node(v=Fraction(bb)), Node(v=Fraction(e)))
            return Node(v=Fraction(v))
        kl = rng.randint(0, k - 1)
        kr = k - 1 - kl
        ops = ["+", "-", "×", "÷"]
        rng.shuffle(ops)
        for op in ops:
            if op == "+":
                if v >= 0:
                    r = rng.randint(0, v) if not allow_neg else rng.randint(-leaf_max // 2, max(v, 1))
                else:
                    r = rng.randint(v, -1)
                return Node("+", make(kl, v - r), make(kr, r))
            if op == "-":
                r = rng.randint(1, max(2, min(leaf_max, abs(v) + 10)))
                if allow_neg and rng.chance(0.3):
                    r = -r
                if not allow_neg and v + r < 0:
                    continue
                return Node("-", make(kl, v + r), make(kr, r))
            if op == "×":
                ds = _small_divisors(v, mul_cap) if v else []
                if not ds:
                    continue
                d = rng.pick(ds)
                if rng.chance(0.5):
                    return Node("×", make(kl, v // d), make(kr, d))
                return Node("×", make(kl, d), make(kr, v // d))
            if op == "÷":
                d = rng.randint(2, mul_cap)
                if abs(v * d) > root_max * 4:
                    continue
                return Node("÷", make(kl, v * d), make(kr, d))
        raise Retry

    v0 = rng.randint(1 if not allow_neg else -root_max // 3, root_max)
    tree = make(n_ops, v0)
    expr = _render(tree)
    lines = []
    cur = expr
    while not tree.leaf:
        _reduce_once(tree)
        nxt = _render(tree)
        if tree.leaf:
            nxt = fmt(tree.v)
        lines.append(f"{cur} = {nxt}")
        cur = nxt
    ans = fmt(tree.v)
    if len(lines) < n_ops:
        raise Retry
    instr, pid = phrase(rng, "order_of_operations", OOO, e=expr)
    check = expr.replace("×", "*").replace("÷", "/").replace("^", "**") + f" == {lit(tree.v)}"
    tags = (["negative"] if "(-" in expr or tree.v < 0 else []) + (["power"] if "^" in expr else [])
    return Example(instr, lines, ans, ans, FAM, "order_of_operations", level, check, f"ooo|{expr}", pid, tags)


# ---------------------------------------------------------------------------------------------- comparison
def _digit_compare(a: Fraction, b: Fraction) -> list[str]:
    """Compare two non-negative terminating decimals place by place."""
    k = max(decimal_places(a), decimal_places(b))
    A, B = int(a * 10**k), int(b * 10**k)
    sa, sb = str(A).rjust(k + 1, "0"), str(B).rjust(k + 1, "0")
    n = max(len(sa), len(sb))
    sa, sb = sa.rjust(n, "0"), sb.rjust(n, "0")
    lines = []
    if len(str(int(a))) != len(str(int(b))):
        ia, ib = int(a), int(b)
        rel = ">" if ia > ib else "<"
        lines.append(f"Compare the whole-number parts: {ia} {rel} {ib}")
        return lines
    for i in range(n):
        x, y = sa[i], sb[i]
        name = place_name(n - 1 - i - k)
        if x == y:
            if i >= n - k - 1 or x != "0":
                lines.append(f"{name} digits: {x} = {y}")
            continue
        rel = ">" if x > y else "<"
        lines.append(f"{name} digits: {x} {rel} {y}")
        break
    return lines


CMP_WHICH = ["Which is larger, {a} or {b}?", "Which number is greater: {a} or {b}?", "Which is bigger, {a} or {b}?"]
CMP_WHICH_S = ["Which is smaller, {a} or {b}?", "Which number is less: {a} or {b}?"]
CMP_YN = ["Is {a} greater than {b}?", "Is {a} larger than {b}?"]
CMP_YN_S = ["Is {a} less than {b}?", "Is {a} smaller than {b}?"]
ORDER = [
    "Order these numbers from smallest to largest: {lst}.", "Put {lst} in increasing order.",
    "Arrange {lst} from least to greatest.", "Sort these numbers in ascending order: {lst}.",
]
ORDER_D = ["Order these numbers from largest to smallest: {lst}.", "Arrange {lst} from greatest to least.",
           "Sort these numbers in descending order: {lst}."]


def _finish_pair(rng, level, a_s, b_s, a, b, lines, kind_key):
    mode = rng.randrange(4)
    big_s, small_s = (a_s, b_s) if a > b else (b_s, a_s)
    rel = ">" if a > b else "<"
    if mode == 0:
        instr, pid = phrase(rng, "comparison", CMP_WHICH, a=a_s, b=b_s)
        ans = big_s
        lines.append(f"So {a_s} {rel} {b_s}, and the larger number is {big_s}")
    elif mode == 1:
        instr, pid = phrase(rng, "comparison", CMP_WHICH_S, a=a_s, b=b_s)
        ans = small_s
        lines.append(f"So {a_s} {rel} {b_s}, and the smaller number is {small_s}")
    elif mode == 2:
        instr, pid = phrase(rng, "comparison", CMP_YN, a=a_s, b=b_s)
        ans = "Yes" if a > b else "No"
        lines.append(f"So {a_s} {rel} {b_s}, and the answer is {ans}")
    else:
        instr, pid = phrase(rng, "comparison", CMP_YN_S, a=a_s, b=b_s)
        ans = "Yes" if a < b else "No"
        lines.append(f"So {a_s} {rel} {b_s}, and the answer is {ans}")
    check = f"{a_s} {rel} {b_s}"
    return Example(instr, lines, ans, ans, FAM, "comparison", level, check, f"cmp|{kind_key}|{a_s}|{b_s}|{mode}", pid)


def gen_comparison(rng: Rng, level: int) -> Example:
    if level == 1:
        a, b = F(rng.randint(1, 99)), F(rng.randint(1, 99))
        if a == b:
            raise Retry
        return _finish_pair(rng, level, fmt(a), fmt(b), a, b, _digit_compare(a, b), "int")
    if level == 2:
        ip = rng.randint(0, 9)
        a = F(ip) + F(rng.randint(1, 99), 100)
        b = F(ip) + F(rng.randint(1, 9), 10)
        if a == b:
            raise Retry
        if rng.chance(0.5):
            a, b = b, a
        return _finish_pair(rng, level, fmt(a), fmt(b), a, b, _digit_compare(a, b), "dec")
    if level == 3:
        p, q = rng.randint(1, 15), rng.randint(2, 16)
        r, s = rng.randint(1, 15), rng.randint(2, 16)
        if p * s == r * q or p >= q * 3 or r >= s * 3:
            raise Retry
        a, b = F(p, q), F(r, s)
        a_s, b_s = f"{p}/{q}", f"{r}/{s}"
        lines = [f"Cross-multiply: {p} × {s} = {p * s} and {r} × {q} = {r * q}",
                 f"{p * s} {'>' if p * s > r * q else '<'} {r * q}"]
        return _finish_pair(rng, level, a_s, b_s, a, b, lines, "frac")
    # ordering
    n = 5 if level == 4 else 7
    kinds = [rng.pick([0, 0, 3]) for _ in range(n - 1)] + [rng.pick([1, 2])]
    rng.shuffle(kinds)
    vals: list[tuple[str, Fraction]] = []
    seen = set()
    while len(vals) < n:
        kind = kinds[len(vals)]
        sgn = -1 if rng.chance(0.3) else 1
        if kind == 0:
            q = rng.pick([2, 4, 5, 8, 10, 20, 25])
            p = rng.randint(1, 3 * q)
            v = F(sgn * p, q)
            s = f"{'-' if sgn < 0 else ''}{p}/{q}"
            if F(p, q).denominator != q:  # only fractions already in lowest terms
                continue
        elif kind == 1:
            v = sgn * rng.decimal(rng.randint(1, 1), rng.randint(1, 3))
            s = fmt(v)
        elif kind == 2:
            v = F(sgn * rng.randint(0, 9))
            s = fmt(v)
        else:
            pct = rng.randint(1, 250)
            v = F(pct, 100)
            s = f"{pct}%"
        if v in seen:
            continue
        seen.add(v)
        vals.append((s, v))
    lines = ["Write every number as a decimal so they are easy to compare."]
    for s, v in vals:
        if "/" in s:
            lines.append(f"{s} = {fmt(v)}")
        elif s.endswith("%"):
            lines.append(f"{s[:-1]}% means {s[:-1]} ÷ 100 = {fmt(v)}")
    desc = rng.chance(0.4)
    ordered = sorted(vals, key=lambda t: t[1], reverse=desc)
    rel = " > " if desc else " < "
    lines.append(rel.join(fmt(v) for _, v in ordered))
    ans = ", ".join(s for s, _ in ordered)
    lines.append(f"So the order is {ans}")
    lst = ", ".join(s for s, _ in vals)
    instr, pid = phrase(rng, "comparison", ORDER_D if desc else ORDER, lst=lst)
    check = rel.join(f"({fmt(v) if not s.endswith('%') else s[:-1] + '/100'})" for s, v in ordered)
    return Example(instr, lines, ans, ans, FAM, "comparison", level, check + " and " + _ref(ordered),
                   "cmp|order|" + lst + f"|{desc}", pid)


def _ref(ordered) -> str:
    # tie the check to the literal answer tokens: e.g. 3/8 == 0.375
    parts = []
    for s, v in ordered:
        t = s[:-1] + "/100" if s.endswith("%") else s
        parts.append(f"{t} == {lit(v)}")
    return " and ".join(parts)


# ------------------------------------------------------------------------------------------------ rounding
ROUND_INT = ["Round {n} to the nearest {u}.", "What is {n} rounded to the nearest {u}?", "Round {n} to the nearest {u}."]
ROUND_DEC = ["Round {n} to {k} decimal place{s}.", "What is {n} rounded to {k} decimal place{s}?",
             "Write {n} correct to {k} decimal place{s}."]


def gen_rounding(rng: Rng, level: int) -> Example:
    if level == 1:
        n = F(rng.randint(11, 99))
        unit, k = 10, None
    else:
        if rng.chance(0.5):
            n = F(rng.randint(101, 999))
            unit, k = 100, None
        else:
            k = rng.randint(1, 2)
            n = rng.decimal(rng.randint(1, 3), k + rng.randint(1, 2))
            unit = F(1, 10**k)
    unit = F(unit)
    trunc = (n // unit) * unit
    rest = n - trunc
    nxt_unit = unit / 10
    nd = int((rest / nxt_unit))  # the digit right after the rounding place
    if rest == 0:
        raise Retry
    lines = []
    if k is None:
        uname = {10: "ten", 100: "hundred"}[int(unit)]
        lines.append(f"The digit after the {place_name(len(str(int(unit))) - 1)} place is {nd}.")
    else:
        uname = None
        lines.append(f"The digit after the {place_name(-k)} place is {nd}.")
    if nd >= 5:
        res = trunc + unit
        lines.append(f"{nd} ≥ 5, so round up.")
        lines.append(f"{fmt(n)} - {fmt(rest)} + {fmt(unit)} = {fmt(res)}")
    else:
        res = trunc
        lines.append(f"{nd} < 5, so round down.")
        lines.append(f"{fmt(n)} - {fmt(rest)} = {fmt(res)}")
    if k and decimal_places(res) != k:
        raise Retry
    if k is None:
        instr, pid = phrase(rng, "rounding", ROUND_INT, n=fmt(n), u=uname)
        check = f"round({lit(n)} / {fmt(unit)}) * {fmt(unit)} == {lit(res)}"
    else:
        instr, pid = phrase(rng, "rounding", ROUND_DEC, n=fmt(n), k=k, s="s" if k > 1 else "")
        check = f"round({lit(n)}, {k}) == {lit(res)}"
    return Example(instr, lines, fmt(res), fmt(res), FAM, "rounding", level, check, f"round|{fmt(n)}|{unit}", pid)


SKILLS = [
    Skill("addition", FAM, gen_addition, (1, 2, 3, 4, 5), 1.0, lambda L: {1: 8e3, 2: 1e6}.get(L, 1e12)),
    Skill("subtraction", FAM, gen_subtraction, (1, 2, 3, 4, 5), 1.0, lambda L: {1: 4e3, 2: 5e5}.get(L, 1e12)),
    Skill("multiplication", FAM, gen_multiplication, (1, 2, 3, 4, 5), 1.0, lambda L: {1: 1.5e3, 2: 1.5e4}.get(L, 1e12)),
    Skill("division", FAM, gen_division, (1, 2, 3, 4, 5), 1.0, lambda L: {1: 100, 2: 1.5e3}.get(L, 1e12)),
    Skill("signed_numbers", FAM, gen_signed, (2, 3, 4, 5), 0.8, lambda L: {2: 4e4}.get(L, 1e12)),
    Skill("order_of_operations", FAM, gen_order_of_operations, (1, 2, 3, 4, 5), 1.2, lambda L: {1: 2e4}.get(L, 1e12)),
    Skill("comparison", FAM, gen_comparison, (1, 2, 3, 4, 5), 0.5, lambda L: {1: 4e4, 2: 4e4, 3: 1.5e5}.get(L, 1e12)),
    Skill("rounding", FAM, gen_rounding, (1, 2), 0.4, lambda L: {1: 90, 2: 1e5}.get(L, 1e12)),
]
