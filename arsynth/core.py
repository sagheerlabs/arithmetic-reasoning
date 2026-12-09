"""Core types shared by every generator: exact number formatting, the Example row, rng helpers, levels."""
from __future__ import annotations

import hashlib
import random
import re
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Iterable, Sequence

LEVELS = {1: "easy", 2: "medium", 3: "hard", 4: "very_hard", 5: "expert"}

# Global floor every row must meet for its level: (min_steps, max_digits_cap).
# Per-skill parameter ranges (documented in each skill module and measured in the card) do the rest.
BANDS = {1: (1, 2), 2: (2, 3), 3: (3, 5), 4: (5, 7), 5: (7, 12)}

Num = Fraction | int


def F(x, d=None) -> Fraction:
    """Exact Fraction from int, Fraction, or a decimal/fraction string. Never from float."""
    if isinstance(x, float) or isinstance(d, float):
        raise TypeError("floats are not allowed in arsynth")
    if d is not None:
        return Fraction(x, d)
    return x if isinstance(x, Fraction) else Fraction(x)


def is_terminating(x: Fraction) -> bool:
    d = x.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    return d == 1


def decimal_places(x: Fraction) -> int:
    """Number of decimal places of a terminating fraction."""
    k = 0
    while (x * 10**k).denominator != 1:
        k += 1
        if k > 30:
            raise ValueError(f"{x} does not terminate")
    return k


def fmt(x: Num) -> str:
    """Exact human formatting: integers plain, terminating decimals exact, otherwise a/b."""
    x = F(x)
    if x.denominator == 1:
        return str(x.numerator)
    if is_terminating(x):
        k = decimal_places(x)
        sign = "-" if x < 0 else ""
        n = abs(x.numerator * 10**k // x.denominator)
        s = str(n).rjust(k + 1, "0")
        return f"{sign}{s[:-k]}.{s[-k:]}"
    return f"{x.numerator}/{x.denominator}"


def fmt_frac(x: Num) -> str:
    """Always as a fraction a/b (or an integer)."""
    x = F(x)
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def fmt_money(x: Num) -> str:
    x = F(x)
    if x.denominator == 1:
        return f"${x.numerator}" if x >= 0 else f"-${-x.numerator}"
    if (x * 100).denominator != 1:
        raise ValueError(f"money value {x} has fractions of a cent")
    cents = abs(x.numerator * 100 // x.denominator)
    sign = "-" if x < 0 else ""
    return f"{sign}${cents // 100}.{cents % 100:02d}"


def fmt_money_plain(x: Num) -> str:
    """Money amount for use inside arithmetic lines (no $; 2 decimals when not whole)."""
    return fmt_money(x).replace("$", "")


def digits(n: Num) -> int:
    """Digits in the integer part of |n| (0 -> 1)."""
    n = abs(F(n))
    return len(str(n.numerator // n.denominator))


_NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def max_digits_in(text: str) -> int:
    best = 0
    for m in _NUM_RE.finditer(text):
        best = max(best, len(m.group(0).split(".")[0].lstrip("0") or "0"))
    return best


def count_steps(lines: Iterable[str]) -> int:
    """A step is a reasoning line that states a checkable relation."""
    return sum(1 for ln in lines if re.search(r"[=<>≤≥]", ln))


class Rng(random.Random):
    """random.Random with a few dataset-flavoured helpers."""

    def digits_int(self, d: int) -> int:
        """Uniform integer with exactly d digits (d >= 1)."""
        return self.randint(10 ** (d - 1) if d > 1 else 0, 10**d - 1)

    def digits_pos(self, d: int) -> int:
        return self.randint(10 ** (d - 1) if d > 1 else 1, 10**d - 1)

    def chance(self, p: float) -> bool:
        return self.random() < p

    def decimal(self, int_digits: int, places: int, positive: bool = True) -> Fraction:
        """A decimal with exactly int_digits integer digits and exactly `places` decimals (last digit != 0)."""
        ip = self.digits_pos(int_digits) if positive else self.digits_int(int_digits)
        if places == 0:
            return Fraction(ip)
        frac = self.randint(0, 10 ** (places - 1) - 1) * 10 + self.randint(1, 9)
        return Fraction(ip * 10**places + frac, 10**places)

    def pick(self, seq: Sequence):
        return seq[self.randrange(len(seq))]


def article_for(word: str) -> str:
    w = word.lstrip("$(")
    if w[:1].isdigit():  # "an 8%", "an 11-night", "an $18 fee"
        whole = re.match(r"[\d,]+", w).group(0).replace(",", "")
        return "an" if whole[0] == "8" or (whole[:2] in ("11", "18") and len(whole) % 3 == 2) else "a"
    return "an" if w[:1].lower() in "aeiou" else "a"


def fill(template: str, values: dict) -> str:
    """Format a template, choosing a/an from the word that lands after the article. Other text is left as written."""
    def fix(m):
        article = article_for(str(values[m.group(2)]))
        return (article.capitalize() if m.group(1)[0] == "A" else article) + " {" + m.group(2) + "}"

    return re.sub(r"\b([Aa]n?) \{(\w+)\}", fix, template).format(**values)


def stable_hash(key: str) -> int:
    return int.from_bytes(hashlib.blake2b(key.encode(), digest_size=8).digest(), "big")


def split_of(key: str) -> str:
    b = stable_hash(key) % 1000
    return "train" if b < 950 else ("validation" if b < 975 else "test")


@dataclass
class Example:
    instruction: str
    reasoning_lines: list[str]
    answer: str
    answer_value: str
    family: str
    skill: str
    level: int
    check: str
    key: str
    template_id: str = ""
    tags: list[str] = field(default_factory=list)

    @property
    def reasoning(self) -> str:
        return "\n".join(self.reasoning_lines)

    @property
    def num_steps(self) -> int:
        return count_steps(self.reasoning_lines)

    @property
    def max_digits(self) -> int:
        return max_digits_in(self.instruction)

    @property
    def id(self) -> str:
        return "ar2-" + format(stable_hash(self.key), "016x")

    def level_ok(self) -> bool:
        min_steps, digit_cap = BANDS[self.level]
        return self.num_steps >= min_steps and self.max_digits <= digit_cap

    def to_row(self) -> dict:
        text = f"{self.instruction}\n\n{self.reasoning}\n\nAnswer: {self.answer}"
        return {
            "id": self.id,
            "instruction": self.instruction,
            "reasoning": self.reasoning,
            "answer": self.answer,
            "answer_value": self.answer_value,
            "text": text,
            "messages": [
                {"role": "user", "content": self.instruction},
                {"role": "assistant", "content": f"{self.reasoning}\n\nAnswer: {self.answer}"},
            ],
            "family": self.family,
            "skill": self.skill,
            "difficulty": LEVELS[self.level],
            "level": self.level,
            "num_steps": self.num_steps,
            "max_digits": self.max_digits,
            "template_id": self.template_id,
            "tags": list(self.tags),
            "check": self.check,
        }


def lit(x: Num) -> str:
    """Literal usable inside a check expression (exact)."""
    x = F(x)
    if x.denominator == 1:
        return f"({x.numerator})" if x < 0 else str(x.numerator)
    s = fmt(x) if is_terminating(x) else f"{x.numerator}/{x.denominator}"
    return f"({s})"
