"""The second answer key must agree with every (type, level), and must notice a wrong answer."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import oracle  # noqa: E402

from arsynth.core import Rng  # noqa: E402
from arsynth.skills import generate, registry  # noqa: E402

CELLS = [(n, l) for n, s in registry().items() for l in s.levels]


@pytest.mark.parametrize("name,level", CELLS)
def test_oracle_agrees(name, level):
    rng = Rng(1000 + level)
    rows = []
    for _ in range(40):
        ex = generate(registry()[name], rng, level)
        rows.append({"skill": name, "level": level, "instruction": ex.instruction, "answer_value": ex.answer_value,
                     "template_id": ex.template_id})
    n, bad, counts = oracle.check_rows(rows)
    assert not counts, bad[:2]
    wrong = dict(rows[0], answer_value=rows[0]["answer_value"] + "1")
    assert oracle.check_rows([wrong])[2], "a wrong answer went unnoticed"
