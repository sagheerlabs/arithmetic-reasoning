from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..core import Example, Rng, fill


@dataclass(frozen=True)
class Skill:
    name: str
    family: str
    generate: Callable[[Rng, int], Example]
    levels: tuple[int, ...]
    weight: float = 1.0
    # rough count of distinct problems per level; build caps requests at 25% of this
    space: Callable[[int], float] = lambda level: 1e12
    # Share of samples the level floor may reject. Keep tiny unless the floor is *meant* to filter out easy
    # instances of an otherwise uniform generator (e.g. short Euclid chains), never to remove whole code paths.
    floor_tolerance: float = 0.05


def phrase(rng: Rng, skill: str, phrases: list[str], **kw) -> tuple[str, str]:
    i = rng.randrange(len(phrases))
    return fill(phrases[i], kw), f"{skill}.p{i}"


def neg(x: str) -> str:
    """Parenthesise a negative operand that follows an operator."""
    return f"({x})" if x.startswith("-") else x
