from __future__ import annotations

from ..core import Example, Rng
from .base import Skill

_RETRYABLE = (ValueError, ZeroDivisionError, IndexError, AssertionError, OverflowError)


def _load() -> dict[str, Skill]:
    from . import algebra, arithmetic, fractions, numbers, percent, sequences, stats, units, words

    reg: dict[str, Skill] = {}
    for mod in (arithmetic, fractions, percent, numbers, algebra, sequences, stats, units, words):
        for s in mod.SKILLS:
            assert s.name not in reg, s.name
            reg[s.name] = s
    return reg


_REG: dict[str, Skill] | None = None


def registry() -> dict[str, Skill]:
    global _REG
    if _REG is None:
        _REG = _load()
    return _REG


class GenerationFailed(RuntimeError):
    pass


def generate(skill: Skill, rng: Rng, level: int, tries: int = 200, stats: dict | None = None) -> Example:
    """Generate one example that meets the level floor. Retries on rejected samples.

    `stats` (optional) counts why samples were rejected: 'retry' (generator constraint) and 'floor' (level floor).
    A high 'floor' count means the floor is silently reshaping the distribution and the generator must be fixed.
    """
    from .arithmetic import Retry

    last = None
    for _ in range(tries):
        try:
            ex = skill.generate(rng, level)
        except (Retry, *_RETRYABLE) as e:  # noqa: PERF203
            last = e
            if stats is not None:
                stats["retry"] = stats.get("retry", 0) + 1
            continue
        if ex.level_ok():
            if stats is not None:
                stats["ok"] = stats.get("ok", 0) + 1
            return ex
        if stats is not None:
            stats["floor"] = stats.get("floor", 0) + 1
        last = f"level floor: steps={ex.num_steps} digits={ex.max_digits}"
    raise GenerationFailed(f"{skill.name} L{level}: {last!r}")


def estimate_space(skill: Skill, level: int, seed: int = 0, n: int = 800) -> float:
    """Capture-recapture (Lincoln-Petersen) estimate of how many distinct problems a cell can produce.

    Non-uniform generators make this an underestimate, which is the safe direction for capping requests.
    """
    a, b = Rng(seed * 7919 + 1), Rng(seed * 7919 + 2)
    s1 = {generate(skill, a, level).key for _ in range(n)}
    s2 = {generate(skill, b, level).key for _ in range(n)}
    m = len(s1 & s2)
    if m == 0:
        return float(len(s1) * len(s2))  # lower bound when no recaptures
    return len(s1) * len(s2) / m
