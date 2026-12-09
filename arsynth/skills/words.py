"""Word problems as skills: one skill per schema."""
from __future__ import annotations

from ..core import Rng
from ..words.render import Reject, load_templates, render
from ..words.schemas import SCHEMAS
from .arithmetic import Retry
from .base import Skill

FAM = "word_problems"


def _make(schema):
    def gen(rng: Rng, level: int):
        tpls = load_templates()[schema.id]
        try:
            return render(schema, rng.pick(tpls), rng, level)
        except Reject as e:
            raise Retry(str(e)) from e

    return gen


# word problems are 45% of the default mix; weight per schema keeps families balanced
SKILLS = [Skill("word_" + s.id, FAM, _make(s), s.levels, 0.9) for s in SCHEMAS]
