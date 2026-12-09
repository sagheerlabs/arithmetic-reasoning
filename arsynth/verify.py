"""Independent verifier.

It works only from the rendered row (instruction / reasoning / answer / check strings). It deliberately does not
import any generator code, so a bug in a generator cannot hide itself here.

Rules (any failure drops the row):
  1. Every relation (=, <, >, ≤, ≥) in the reasoning must have an arithmetic expression on both sides and hold
     exactly (Fractions). Chains like `a = b = c` are checked pairwise. Variables are allowed only if the
     row's `check` binds them (algebra rows), and are substituted.
  2. Column-work lines `13 → write 3, carry 1` must satisfy 13 = 10·1 + 3; `carry 1 → write 1` must match.
  3. `a / b = q remainder r` must satisfy a = b·q + r with 0 ≤ r < b.
  4. `check` must evaluate to True.
  5. `answer_value` must appear in the last reasoning line and in `answer`.
  6. Hygiene: no float artefacts, no trailing zeros (except $ amounts outside the reasoning),
     no template braces, question punctuation, integer answers where tagged `integer_answer`.
  7. Level floor: recomputed num_steps / max_digits match the row and the level band.
"""
from __future__ import annotations

import ast
import math
import operator
import re
from fractions import Fraction
from functools import lru_cache

from .core import BANDS  # plain table only; no generator code

_ARITH = set("0123456789.+-*/()^ ")
_REL_CHARS = "=<>≤≥"
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


class VerifyError(Exception):
    pass


# --------------------------------------------------------------------------------------------- exact eval
def _isprime(n: Fraction) -> bool:
    if n.denominator != 1 or n < 2:
        return False
    n = n.numerator
    if n % 2 == 0:
        return n == 2
    i = 3
    while i * i <= n:
        if n % i == 0:
            return False
        i += 2
    return True


def _round_half_up(x: Fraction, places: Fraction = Fraction(0)) -> Fraction:
    k = int(places)
    scaled = abs(x) * 10**k
    q = math.floor(scaled + Fraction(1, 2))
    return Fraction(q if x >= 0 else -q, 10**k)


def _sqrt_exact(x: Fraction) -> Fraction:
    if x < 0:
        raise VerifyError("sqrt of negative")
    n, d = math.isqrt(x.numerator), math.isqrt(x.denominator)
    if n * n != x.numerator or d * d != x.denominator:
        raise VerifyError(f"sqrt({x}) is not exact")
    return Fraction(n, d)


def _median(*xs: Fraction) -> Fraction:
    s = sorted(xs)
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2


def _gcd(*xs):
    g = 0
    for x in xs:
        if x.denominator != 1:
            raise VerifyError("gcd of non-integer")
        g = math.gcd(g, x.numerator)
    return Fraction(g)


def _lcm(*xs):
    v = 1
    for x in xs:
        if x.denominator != 1:
            raise VerifyError("lcm of non-integer")
        v = v * x.numerator // math.gcd(v, x.numerator)
    return Fraction(v)


_FUNCS = {
    "gcd": _gcd,
    "lcm": _lcm,
    "isprime": _isprime,
    "round": _round_half_up,
    "sqrt": _sqrt_exact,
    "median": _median,
    "abs": abs,
    "floor": lambda x: Fraction(math.floor(x)),
}
_BIN = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
}
_CMP = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


_NUM_LIT = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


@lru_cache(maxsize=65536)
def _frac(text: str) -> Fraction:
    """Fractions are immutable, so one parsed copy per literal can be shared."""
    return Fraction(text)


@lru_cache(maxsize=4096)
def _parse(src: str):
    """Parse an expression whose number literals were replaced by _n0, _n1 ... The tree depends only on the
    expression's shape, never on the numbers, so rows with the same shape share one parse. None = syntax error."""
    try:
        return ast.parse(src.strip(), mode="eval")
    except SyntaxError:
        return None


def exact_eval(expr: str, names: dict[str, Fraction] | None = None):
    """Evaluate an arithmetic / boolean expression exactly. Number literals become Fractions."""
    consts: dict[str, Fraction] = {}

    def sub(m):
        k = f"_n{len(consts)}"
        consts[k] = _frac(m.group(0))
        return k

    src = _NUM_LIT.sub(sub, expr.replace("^", "**"))
    env = dict(names or {})
    env.update(consts)
    tree = _parse(src)
    if tree is None:
        raise VerifyError(f"syntax: {expr!r}")
    return _ev(tree, env, expr)


def _ev(n, env, expr):
    if isinstance(n, ast.Expression):
        return _ev(n.body, env, expr)
    if isinstance(n, ast.Name):
        if n.id in env:
            return env[n.id]
        raise VerifyError(f"unknown name {n.id!r} in {expr!r}")
    if isinstance(n, ast.BinOp):
        if isinstance(n.op, ast.Pow):
            b, e = _ev(n.left, env, expr), _ev(n.right, env, expr)
            if e.denominator != 1 or abs(e) > 64:
                raise VerifyError("bad exponent")
            return b ** int(e)
        op = _BIN.get(type(n.op))
        if op is None:
            raise VerifyError(f"operator not allowed in {expr!r}")
        l, r = _ev(n.left, env, expr), _ev(n.right, env, expr)
        if isinstance(n.op, (ast.Div, ast.Mod, ast.FloorDiv)) and r == 0:
            raise VerifyError("division by zero")
        return op(l, r)
    if isinstance(n, ast.UnaryOp):
        v = _ev(n.operand, env, expr)
        if isinstance(n.op, ast.USub):
            return -v
        if isinstance(n.op, ast.UAdd):
            return v
        if isinstance(n.op, ast.Not):
            return not v
        raise VerifyError("unary op not allowed")
    if isinstance(n, ast.Compare):
        left = _ev(n.left, env, expr)
        for op, comp in zip(n.ops, n.comparators):
            right = _ev(comp, env, expr)
            if not _CMP[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(n, ast.BoolOp):
        vals = [_ev(v, env, expr) for v in n.values]
        return all(vals) if isinstance(n.op, ast.And) else any(vals)
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
        return _FUNCS[n.func.id](*[_ev(a, env, expr) for a in n.args])
    if isinstance(n, ast.Tuple):
        return tuple(_ev(e, env, expr) for e in n.elts)
    raise VerifyError(f"construct not allowed in {expr!r}: {type(n).__name__}")


# --------------------------------------------------------------------------------------------- line checks
def normalize(s: str) -> str:
    return (
        s.replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace("–", "-")
        .replace("$", "")
        .replace("²", "^2")
        .replace("³", "^3")
    )


@lru_cache(maxsize=256)
def _imp_patterns(v: str):
    return (re.compile(rf"(\d|\))\s*([{v}(])"), re.compile(rf"([{v}])\s*(\(|\d)"),
            re.compile(rf"([{v}])\s*([{v}])"))


def _implicit_mul(expr: str, var_chars: set[str]) -> str:
    if not var_chars:
        return expr
    p1, p2, p3 = _imp_patterns("".join(sorted(var_chars)))
    expr = p1.sub(r"\1*\2", expr)
    expr = p2.sub(r"\1*\2", expr)
    expr = p3.sub(r"\1*\2", expr)
    return expr


def _balance(expr: str, from_left: bool) -> str:
    """Trim unmatched parentheses that were swallowed from surrounding prose."""
    while True:
        depth, bad = 0, False
        for c in expr:
            depth += c == "("
            depth -= c == ")"
            if depth < 0:
                bad = True
                break
        if not bad and depth == 0:
            return expr
        if from_left and expr.startswith("("):
            expr = expr[1:].strip()
        elif not from_left and expr.endswith(")"):
            expr = expr[:-1].strip()
        elif expr.endswith(")") and depth < 0:
            expr = expr[:-1].strip()
        elif expr.startswith("(") and depth > 0:
            expr = expr[1:].strip()
        else:
            return expr


def _tail(seg: str, allowed: set[str], var_chars: set[str]) -> str:
    i = len(seg)
    while i > 0 and seg[i - 1] in allowed:
        i -= 1
    out = seg[i:]
    # a variable letter glued to a preceding word letter is part of that word ("box", "next")
    if i > 0 and seg[i - 1].isalpha():
        out = out.lstrip("".join(var_chars))
    out = out.strip().lstrip(".").strip()
    return _balance(out, from_left=True)


def _head(seg: str, allowed: set[str], var_chars: set[str]) -> str:
    i = 0
    while i < len(seg) and seg[i] in allowed:
        i += 1
    out = seg[:i]
    if i < len(seg) and seg[i].isalpha():
        out = out.rstrip("".join(var_chars))
    out = out.strip().rstrip(".").strip()
    return _balance(out, from_left=False)


_REL_SPLIT = re.compile(r"(<=|>=|=|<|>|≤|≥)")
_REL_FN = {
    "=": operator.eq,
    "<": operator.lt,
    ">": operator.gt,
    "≤": operator.le,
    "≥": operator.ge,
    "<=": operator.le,
    ">=": operator.ge,
}
_CARRY = re.compile(r"(-?\d+) → write (\d+), carry (\d+)")
_CARRY_ONLY = re.compile(r"carry (\d+) → write (\d+)")
_WRITE = re.compile(r"(-?\d+) → write (\d+)(?!\d|, carry)")
_REMAINDER = re.compile(r"(\d+) / (\d+) = (\d+) remainder (\d+)")


def check_line(line: str, names: dict[str, Fraction]) -> tuple[list[str], int]:
    """Returns (errors, number_of_relations_checked)."""
    errors: list[str] = []
    checked = 0
    s = normalize(line)
    var_chars = set(names)
    allowed = _ARITH | var_chars

    for m in _CARRY.finditer(s):
        n, d, c = map(int, m.groups())
        if d > 9 or n != 10 * c + d:
            errors.append(f"carry: {m.group(0)}")
    for m in _CARRY_ONLY.finditer(s):
        if m.group(1) != m.group(2):
            errors.append(f"carry-out: {m.group(0)}")
    for m in _WRITE.finditer(s):
        if m.group(1) != m.group(2):
            errors.append(f"write: {m.group(0)}")

    def rem(m):
        nonlocal checked
        a, b, q, r = map(int, m.groups())
        checked += 1
        if not (0 <= r < b and a == b * q + r):
            errors.append(f"remainder: {m.group(0)}")
        return " ; "

    s = _REMAINDER.sub(rem, s)

    parts = _REL_SPLIT.split(s)
    segs, ops = parts[0::2], parts[1::2]
    for i, op in enumerate(ops):
        left = _tail(segs[i], allowed, var_chars)
        right = _head(segs[i + 1], allowed, var_chars)
        if not left or not right:
            errors.append(f"uncheckable relation {op!r} in line: {line!r}")
            continue
        try:
            lv = exact_eval(_implicit_mul(left, var_chars), names)
            rv = exact_eval(_implicit_mul(right, var_chars), names)
        except (VerifyError, ZeroDivisionError, TypeError) as e:
            errors.append(f"unparseable ({e}) in line: {line!r}")
            continue
        checked += 1
        if not _REL_FN[op](lv, rv):
            errors.append(f"false: {left} {op} {right}  (lhs={lv}, rhs={rv}) in line: {line!r}")
    return errors, checked


# --------------------------------------------------------------------------------------------- row checks
def parse_check(check: str) -> tuple[dict[str, Fraction], str]:
    names: dict[str, Fraction] = {}
    if "|" in check:
        binds, expr = check.split("|", 1)
        for b in binds.split(";"):
            b = b.strip()
            if not b:
                continue
            k, v = b.split("=", 1)
            k = k.strip()
            if not re.fullmatch(r"[a-z]", k):
                raise VerifyError(f"bad binding name {k!r}")
            names[k] = Fraction(exact_eval(v.strip()))
    else:
        expr = check
    return names, expr.strip()


def _hygiene(row: dict) -> list[str]:
    errs = []
    for fld in ("instruction", "reasoning", "answer", "answer_value"):
        t = row[fld]
        if re.search(r"\d\.\d{10,}", t):
            errs.append(f"float artefact in {fld}")
        if "{" in t or "}" in t:
            errs.append(f"template brace in {fld}")
        if re.search(r"\b(nan|inf|None)\b", t):
            errs.append(f"bad token in {fld}")
        for m in re.finditer(r"(\$?)(\d+\.\d+)", t):
            if m.group(2).endswith("0") and not (m.group(1) and fld != "reasoning"):
                errs.append(f"trailing zero {m.group(0)!r} in {fld}")
        if re.search(r"\d,\d{3}", t):
            errs.append(f"thousands separator in {fld}")
    if not row["instruction"].rstrip().endswith(("?", ".")):
        errs.append("instruction must end with ? or .")
    if "integer_answer" in row.get("tags", []):
        try:
            if Fraction(row["answer_value"]).denominator != 1:
                errs.append("integer_answer tag but non-integer answer")
        except ValueError:
            errs.append("integer_answer tag but answer_value not a number")
    return errs


def verify_row(row: dict) -> list[str]:
    errors: list[str] = []
    try:
        names, expr = parse_check(row["check"])
    except (VerifyError, ValueError, ZeroDivisionError) as e:
        return [f"bad check: {e}"]

    lines = [ln for ln in row["reasoning"].split("\n") if ln.strip()]
    if not lines:
        return ["empty reasoning"]
    steps = 0
    for ln in lines:
        errs, n = check_line(ln, names)
        errors.extend(errs)
        if re.search(r"[=<>≤≥]", ln):
            steps += 1

    try:
        if exact_eval(expr, names) is not True:
            errors.append(f"check is false: {row['check']}")
    except (VerifyError, ZeroDivisionError, TypeError) as e:
        errors.append(f"check unparseable: {e}")

    av = row["answer_value"]
    pat = r"(?<![\d.])" + re.escape(av) + r"(?![\d])"
    if not re.search(pat, lines[-1]):
        errors.append(f"answer_value {av!r} not in last line {lines[-1]!r}")
    if not re.search(pat, row["answer"].replace("$", "")) and av not in row["answer"]:
        errors.append(f"answer_value {av!r} not in answer {row['answer']!r}")
    # answer_value must also be mentioned by the check (ties the check to this answer)
    av_nums = _NUMBER.findall(av)
    if av_nums and not any(re.search(r"(?<![\d.])" + re.escape(t) + r"(?![\d])", row["check"]) for t in av_nums):
        errors.append("check does not reference the answer")

    errors.extend(_hygiene(row))

    md = 0
    for m in _NUMBER.finditer(row["instruction"]):
        md = max(md, len(m.group(0).split(".")[0].lstrip("0") or "0"))
    if steps != row["num_steps"]:
        errors.append(f"num_steps mismatch {steps} vs {row['num_steps']}")
    if md != row["max_digits"]:
        errors.append(f"max_digits mismatch {md} vs {row['max_digits']}")
    min_steps, cap = BANDS[row["level"]]
    if steps < min_steps:
        errors.append(f"level {row['level']} needs >= {min_steps} steps, has {steps}")
    if md > cap:
        errors.append(f"level {row['level']} allows <= {cap} digits, has {md}")
    return errors
