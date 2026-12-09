# Contributing

Thanks for helping. The one rule that matters: **no row may ever be wrong**. Everything below serves that.

## Setup

```powershell
git clone https://github.com/sagheerlabs/arithmetic-reasoning
cd arithmetic-reasoning
pip install -e ".[dev]"
python -m pytest              # a few minutes; ARSYNTH_TEST_N=50 for a quick run
python -m ruff check .
```

## Adding or changing a skill

1. Write `generate(rng, level) -> Example` in the right module under `arsynth/skills/`.
2. Put every arithmetic step on its own line as `expr = value`. Do not use `=` in prose lines.
3. Give a `check` expression that references the answer.
4. Register the skill in that module's `SKILLS` with its levels and weight.
5. Add its solver to `tools/oracle.py`. The oracle must not reuse generator code.
6. Run the tests. They check verification, the oracle, level floors (`floor_tolerance`) and variety for every
   registered skill automatically, and the build tests check that a stopped and resumed build equals one run.

Rules the code enforces and reviewers look for:

- **Exact arithmetic only.** Use `Fraction` through `core.F`. Floats raise `TypeError` by design.
- **Deterministic.** The same seed must give the same rows. Draw randomness only from the `Rng` you are given.
- **Levels mean something.** Difficulty must rise with level, and the level floor must not silently remove code paths.

## Word-problem wording

Wording lives in `arsynth/words/templates/llm.json`. Add a wording you disliked to `rejected.txt` rather than
editing the JSON by hand. To redraft, see "Extending it" in the [README](README.md). Never commit an API key:
tools read `OPENCODE_API_KEY` from the environment and `.gitignore` excludes `.env` files.

## Pull requests

- Keep a change focused, and say what it does to the generated distribution if anything.
- Changing generator output changes the dataset for a given seed. Note it in `CHANGELOG.md`.
- Tests and `ruff check .` must pass. CI runs both on Linux and Windows.

By contributing you agree your work is released under the [Apache-2.0 license](LICENSE), and you agree to follow the
[Code of Conduct](CODE_OF_CONDUCT.md).
