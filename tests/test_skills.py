import os
from collections import defaultdict

import pytest

from arsynth.core import Rng
from arsynth.skills import estimate_space, generate, registry
from arsynth.verify import verify_row

N = int(os.environ.get("ARSYNTH_TEST_N", "150"))
SMALL_BY_NATURE = {("powers_roots", 3), ("powers_roots", 4)}
CASES = [(name, lvl) for name, s in registry().items() for lvl in s.levels]


@pytest.mark.parametrize("name,level", CASES, ids=[f"{n}-L{l}" for n, l in CASES])
def test_skill_level(name, level):
    skill = registry()[name]
    rng = Rng(hash((name, level)) & 0xFFFFFFFF)
    keys = set()
    for _ in range(N):
        ex = generate(skill, rng, level)
        row = ex.to_row()
        errs = verify_row(row)
        assert errs == [], f"{name} L{level}\n{row['instruction']}\n{row['reasoning']}\nANSWER {row['answer']}\n{errs}"
        keys.add(ex.key)


@pytest.mark.parametrize("name,level", [c for c in CASES if c[1] >= 3], ids=[f"{n}-L{l}" for n, l in CASES if l >= 3])
def test_hard_levels_have_plenty_of_distinct_problems(name, level):
    """Hard levels must not be a handful of problems repeated: at least ~5k distinct ones (estimated)."""
    if (name, level) in SMALL_BY_NATURE:
        pytest.skip("finite by nature (perfect squares/cubes); the builder caps requests at 25% of the space")
    assert estimate_space(registry()[name], level, n=300) > 5_000


def test_steps_grow_with_level():
    """Difficulty must actually rise: mean steps or digits increase with level for every skill."""
    for name, skill in registry().items():
        rng = Rng(1)
        stats = defaultdict(list)
        for lvl in skill.levels:
            for _ in range(60):
                ex = generate(skill, rng, lvl)
                stats[lvl].append(ex.num_steps * 10 + ex.max_digits)
        means = [sum(stats[l]) / len(stats[l]) for l in skill.levels]
        assert all(b >= a for a, b in zip(means, means[1:])), f"{name}: difficulty not monotone {means}"


@pytest.mark.parametrize("name,level", CASES, ids=[f"{n}-L{l}" for n, l in CASES])
def test_level_floor_does_not_reshape_distribution(name, level):
    """If many samples fail the level floor, retries silently bias which code paths appear. Keep it under 5%."""
    skill = registry()[name]
    rng = Rng(99)
    stats = {}
    for _ in range(200):
        generate(skill, rng, level, stats=stats)
    rate = stats.get("floor", 0) / (stats.get("floor", 0) + stats["ok"])
    assert rate < skill.floor_tolerance, f"{name} L{level}: {rate:.0%} of samples rejected by the level floor"
