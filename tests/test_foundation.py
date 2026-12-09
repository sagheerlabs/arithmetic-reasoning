from fractions import Fraction

import pytest

from arsynth.core import Example, Rng, fmt, fmt_money
from arsynth.scratch import column_add, column_sub, long_div, long_mul
from arsynth.verify import check_line, exact_eval, verify_row


def test_fmt():
    assert fmt(Fraction(1, 4)) == "0.25"
    assert fmt(Fraction(1, 3)) == "1/3"
    assert fmt(Fraction(-10, 2)) == "-5"
    assert fmt(Fraction(123, 10)) == "12.3"
    assert fmt(Fraction(-1, 20)) == "-0.05"
    assert fmt_money(Fraction(25, 2)) == "$12.50"
    with pytest.raises(TypeError):
        fmt(0.5)


def _row(lines, answer, av, check, level=1, instruction="What is 2 + 3?"):
    return Example(instruction, lines, answer, av, "t", "t", level, check, "k").to_row()


def test_row_shape():
    r = _row(["2 + 3 = 5"], "5", "5", "2 + 3 == 5")
    assert r["text"] == "What is 2 + 3?\n\n2 + 3 = 5\n\nAnswer: 5"
    assert r["messages"][0] == {"role": "user", "content": "What is 2 + 3?"}
    assert verify_row(r) == []


def test_verifier_catches_wrong_steps():
    assert check_line("7431 × 24 ÷ 100 = 1783.4", {})[0]
    assert not check_line("7431 × 24 ÷ 100 = 1783.44", {})[0]
    assert check_line("ones: 5 + 8 = 13 → write 2, carry 1", {})[0]
    assert check_line("carry 2 → write 1", {})[0]
    assert not check_line("-3 + -5 = -8", {})[0]
    assert not check_line("(-4) × 3 = -12", {})[0]
    assert not check_line("2 × (746 + 805) = 2 × 1551 = 3102", {})[0]
    assert check_line("2 × (746 + 805) = 2 × 1551 = 3103", {})[0]
    assert not check_line("3x − 7 = 2x + 9", {"x": Fraction(16)})[0]
    assert check_line("3x − 7 = 2x + 9", {"x": Fraction(15)})[0]
    assert check_line("Total = 5", {})[0]  # uncheckable relation is an error
    assert not check_line("7763506128 / 8856 = 876638 remainder 0", {})[0]
    assert check_line("7763506128 / 8856 = 876638 remainder 1", {})[0]
    assert not check_line("Take the leading digits: 77635 ≥ 8856", {})[0]
    assert check_line("77635 < 8856", {})[0]


def test_verifier_row_rules():
    good = _row(["2 + 3 = 5"], "5", "5", "2 + 3 == 5")
    assert verify_row(good) == []
    assert verify_row({**good, "answer_value": "6", "answer": "6"})
    assert any("trailing zero" in e for e in verify_row(_row(["2 + 3 = 5.0"], "5.0", "5.0", "2 + 3 == 5")))
    assert verify_row({**good, "check": "2 + 3 == 6"})
    assert verify_row({**good, "num_steps": 3})


def test_exact_eval_functions():
    assert exact_eval("gcd(84, 126) == 42") is True
    assert exact_eval("round(57.345, 2) == 57.35") is True
    assert exact_eval("median(3, 9, 4, 1) == 3.5") is True
    assert exact_eval("0.1 + 0.2 == 0.3") is True


def _ok(lines, names=None):
    errs = []
    for ln in lines:
        errs += check_line(ln, names or {})[0]
    return errs


def test_scratchpads_random():
    rng = Rng(7)
    for _ in range(1500):
        a = rng.decimal(rng.randint(1, 9), rng.randint(0, 3))
        b = rng.decimal(rng.randint(1, 9), rng.randint(0, 3))
        assert _ok(column_add(a, b)) == []
        hi, lo = max(a, b), min(a, b)
        assert _ok(column_sub(hi, lo)) == []
        x, y = rng.randint(0, 10**7), rng.randint(0, 10**5)
        lines = long_mul(x, y)
        assert _ok(lines) == [] and lines[-1] == f"{x} × {y} = {x * y}"
        d = rng.randint(1, 9999)
        lines, q, r, _ = long_div(x, d)
        assert _ok(lines) == [] and (q, r) == divmod(x, d)


def test_scratch_edge_cases():
    assert _ok(column_sub(10000, 1)) == []
    assert _ok(column_add(Fraction("12.5"), Fraction("3.75"))) == []
    assert column_add(Fraction("12.5"), Fraction("3.75"))[-1] == "12.5 + 3.75 = 16.25"
    lines, q, r, _ = long_div(7763506128, 8856)
    assert (q, r) == (876638, 0) and _ok(lines) == []
    lines, q, r, v = long_div(1234, 16, places=4)
    assert v == Fraction(1234, 16) and _ok(lines) == []


def test_template_validator():
    from arsynth.words.schemas import BY_ID
    from arsynth.words.validate import validate_template

    s = BY_ID["two_items_change"]
    ok = "{name} buys {q1} {items} for {p1} each and {q2} {items2} for {p2} each, paying with {paid}. How much change does {name} get?"
    assert validate_template(ok, s) is None  # digits inside placeholder names are fine
    assert validate_template(ok.replace("{q1}", "3"), s)  # literal number / missing slot
    assert validate_template(ok.replace("{paid}", "{cash}"), s)  # unknown slot
    assert validate_template(ok.replace("?", "."), s)  # no question
    assert validate_template(ok.replace("{name} get", "she get"), s)  # gendered pronoun
    for sid, schema in BY_ID.items():
        for t in schema.seeds:
            from arsynth.words.render import normalize_template
            assert validate_template(normalize_template(schema, t), schema) is None, (sid, t)


def test_build_cell_writes_in_batches(tmp_path, monkeypatch):
    """Workers must flush rows to disk as they go, without losing or repeating any."""
    import pyarrow.parquet as pq

    from arsynth import build

    monkeypatch.setattr(build, "FLUSH_ROWS", 50)
    stats = build.run_cell(("addition", 3, 230, 1, str(tmp_path), {"train": 2, "validation": 1, "test": 1}, 1e9))
    files = list(tmp_path.rglob("*.parquet"))
    ids = [i for f in files for i in pq.read_table(f).column("id").to_pylist()]
    assert len({f.name for f in files}) == 5  # 230 rows / 50 per batch, plus the remainder
    assert len(ids) == stats["rows"] == 230
    assert len(set(ids)) == 230


def test_leader_and_group_wording_is_rejected():
    """'Mira brings 8 participants' leaves it unclear whether Mira is one of the people being paid for."""
    from arsynth.words.schemas import BY_ID
    from arsynth.words.validate import validate_template

    s = BY_ID["trip_budget"]
    tail = " for {nights} nights with {budget}. Rooms are {room} per night, meals {meal} per person per day and tickets {ticket} each. How much is left?"
    assert validate_template("{name} brings {ppl} guests" + tail, s) == "unclear whether the named person is counted"
    assert validate_template("{name} and {ppl} friends travel" + tail, s) == "unclear whether the named person is counted"
    assert validate_template("{name} plans a trip for {ppl} people" + tail, s) is None
    assert validate_template("A camp hosts {ppl} students" + tail, s) is None


def test_word_problems_never_show_a_count_of_one():
    """A count of 1 would read '1 hours' or '1 crayons'."""
    from arsynth.core import Rng
    from arsynth.words.render import Reject, sample
    from arsynth.words.schemas import SCHEMAS

    rng = Rng(5)
    for s in SCHEMAS:
        counts = [n for n in s.shown if s.slots[n].kind == "int"]
        for level in s.levels:
            ok = 0
            for _ in range(600):
                try:
                    env = sample(s, rng, level)
                except Reject:
                    continue
                ok += 1
                assert all(env[n] != 1 for n in counts), (s.id, level)
            assert ok > 0, (s.id, level)


def test_articles_follow_the_filled_word_and_leave_other_text_alone():
    from arsynth.words.render import fill

    assert fill("Buy a {item}.", {"item": "apple"}) == "Buy an apple."
    assert fill("An {item} costs {p}.", {"item": "pencil", "p": "$2"}) == "A pencil costs $2."
    for value, article in (("8%", "an"), ("80%", "an"), ("11%", "an"), ("18", "an"), ("10%", "a"), ("$8", "an"), ("110", "a")):
        assert fill("with a {v} fee", {"v": value}) == f"with {article} {value} fee"
    assert fill("plus a one-time {p} fee for plan A and plan B", {"p": "$10"}) == "plus a one-time $10 fee for plan A and plan B"


def test_distractor_is_never_right_before_the_question_or_a_pronoun():
    from arsynth.core import Rng
    from arsynth.words.render import _insert_distractor

    story = "Lea packs books. Lina packs more books. They split them all. How many does each get?"
    for seed in range(50):
        out = _insert_distractor(story, "There are 57 people outside.", Rng(seed))
        assert "outside. How many" not in out and "outside. They" not in out
        assert out.endswith("They split them all. How many does each get?") or out.endswith("How many does each get?")


def test_ambiguous_problem_types_state_their_rule():
    from arsynth.core import Rng
    from arsynth.words.render import Reject, load_templates, render
    from arsynth.words.schemas import BY_ID

    def first_accepted(schema, template, rng):
        for _ in range(500):  # the sampler rejects draws such as non-whole counts
            try:
                return render(schema, template, rng, 5)
            except Reject:
                pass
        raise AssertionError(f"no valid draw for {template[0]}")

    rng = Rng(3)
    for sid, phrase in (("bakery_profit", "cost of baking every item"), ("trip_budget", "as many days as there are nights")):
        for template in load_templates()[sid]:
            instr = first_accepted(BY_ID[sid], template, rng).instruction
            assert phrase in instr and instr.endswith("?"), instr


def test_every_goods_category_has_sensible_places():
    from arsynth.words.entities import GOODS, PLACES, PLACES_FOR

    for category in {g[2] for g in GOODS}:
        assert PLACES_FOR[category] and set(PLACES_FOR[category]) <= set(PLACES)
    assert "hardware store" not in PLACES_FOR["food"]


def test_rejected_templates_are_not_loaded():
    from arsynth.words.render import REJECTED_FILE, load_templates

    rejected = {line.strip() for line in REJECTED_FILE.read_text(encoding="utf-8").splitlines() if line.strip()}
    loaded = {t for items in load_templates().values() for _, t in items}
    assert len(rejected) >= 3 and not rejected & loaded


def test_build_stopped_and_resumed_matches_one_run(tmp_path):
    """A build cut into many pieces (including mid-cell leftovers) gives the same rows as one run."""
    import pyarrow.parquet as pq

    from arsynth import build

    def ids(out):
        return sorted(i for f in (out / "parquet").glob("*.parquet") for i in pq.read_table(f).column("id").to_pylist())

    whole = build.build(3000, tmp_path / "whole", seed=5, workers=2, shard_rows=1000)
    pieces = tmp_path / "pieces"
    calls = 0
    while True:
        calls += 1
        assert calls < 200
        try:
            report = build.build(3000, pieces, seed=5, workers=2, shard_rows=1000, resume=True, time_budget=1.5)
            break
        except build.Unfinished:
            if calls == 1:  # leave junk as a killed cell would, for a cell that has not finished
                name, level = next((c[0], c[1]) for c in __import__("json").loads(
                    (pieces / "_staging" / "plan.json").read_text())["cells"]
                    if not (pieces / "_staging" / "_done" / f"{c[0]}-L{c[1]}.json").exists())
                d = pieces / "_staging" / "train" / "b0000"
                d.mkdir(parents=True, exist_ok=True)
                (d / f"{name}-L{level}-0000.parquet").write_bytes(b"not parquet")
    assert calls > 1
    assert ids(pieces) == ids(tmp_path / "whole")
    assert report["total_rows"] == whole["total_rows"]
    assert not (pieces / "_staging").exists()


def test_math_rows_use_the_right_article_before_numbers():
    """'a 88% increase' and 'After a 8% increase' are wrong."""
    import re

    from arsynth.core import Rng
    from arsynth.skills import generate, registry

    rng = Rng(11)
    wrong = re.compile(r"\b[Aa] (8[\d.]*%|1[18]%)|\b[Aa]n (?!8|1[18]%)\d")
    skill = registry()["percent_change"]
    for level in skill.levels:
        for _ in range(1500):
            ex = generate(skill, rng, level)
            text = f"{ex.instruction}\n{ex.reasoning}\n{ex.answer}"
            assert not wrong.search(text), text


def test_small_rows_read_naturally():
    from arsynth.core import Rng
    from arsynth.skills import generate, registry

    rng = Rng(2)
    for _ in range(400):
        ex = generate(registry()["multiplication"], rng, 1)
        if all(int(x) < 10 for x in ex.key.split("|")[1:3]):  # single digits: just state the product
            assert len(ex.reasoning.splitlines()) == 1, ex.reasoning
        assert len(set(ex.reasoning.splitlines())) == len(ex.reasoning.splitlines())
        mean = generate(registry()["statistics"], rng, 1)
        if mean.instruction.count(",") and "mean" in mean.instruction and len(mean.reasoning.splitlines()) == 3:
            assert " and " in mean.instruction, mean.instruction


def test_card_reports_later_checks_and_counts_templates_once(tmp_path):
    import json

    from arsynth import build, card
    from arsynth.words.render import load_templates

    build.build(2000, tmp_path, seed=1, workers=2, shard_rows=5000)
    text = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert f"{sum(map(len, load_templates().values())):,} templates over" in text
    assert "Re-checked from the released files" not in text and "{" not in text.split("## Use it")[0]
    (tmp_path / "audit").mkdir()
    (tmp_path / "audit" / "report.json").write_text(json.dumps(
        {"verified": 2000, "failures": 0, "duplicate_ids": 0, "leaks": 0}), encoding="utf-8")
    card.write_card(tmp_path, json.loads((tmp_path / "build_report.json").read_text(encoding="utf-8")),
                    json.loads((tmp_path / "card_samples.json").read_text(encoding="utf-8")))
    assert "2,000 rows re-verified, 0 failures" in (tmp_path / "README.md").read_text(encoding="utf-8")


def test_no_one_parts_and_no_false_between():
    import re

    from arsynth.core import Rng
    from arsynth.skills import generate, registry

    rng = Rng(31)
    for name in ("ratio", "powers_roots", "fraction_of_quantity"):
        skill = registry()[name]
        for level in skill.levels:
            for _ in range(600):
                text = generate(skill, rng, level).reasoning
                assert not re.search(r"(?<![\d.,])1 parts\b", text), text
                assert "root is between" not in text, text


def test_a_cell_stopped_many_times_matches_an_uninterrupted_one(tmp_path, monkeypatch):
    import pyarrow.parquet as pq

    from arsynth import build

    monkeypatch.setattr(build, "FLUSH_ROWS", 50)
    buckets = {"train": 2, "validation": 1, "test": 1}

    def ids(d):
        return sorted(i for f in d.rglob("*.parquet") for i in pq.read_table(f).column("id").to_pylist())

    for name, level in (("addition", 3), ("word_bill_split", 5)):
        whole, pieces = tmp_path / f"{name}-whole", tmp_path / f"{name}-pieces"
        a = build.run_cell((name, level, 430, 1, str(whole), buckets, 1e9))
        calls = 0
        while True:
            calls += 1
            b = build.run_cell((name, level, 430, 1, str(pieces), buckets, 1e9, 1.0))  # deadline long past
            if not b.get("partial"):
                break
            junk = pieces / "train" / "b0000"  # as if killed while writing the next batch
            junk.mkdir(parents=True, exist_ok=True)
            (junk / f"{name}-L{level}-{calls:04d}.parquet").write_bytes(b"not parquet")
        assert calls >= 8
        assert ids(pieces) == ids(whole)
        assert (b["rows"], b["dups"], b["mean_steps"]) == (a["rows"], a["dups"], a["mean_steps"])

