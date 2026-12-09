# Changelog

All notable changes are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.0.0] - 2026-12-09

First public release of the generator behind the Arithmetic-Reasoning v2 dataset.

### Added
- 55 skills in 9 families with pencil-and-paper traces and five measured difficulty levels.
- 30 word-problem schemas with 1,253 wording templates (LLM-drafted and machine-validated).
- Independent verifier (`arsynth/verify.py`), second-answer-key oracle, dataset audit and mutation test in `tools/`.
- Resumable, parallel, hash-split parquet builder (`python -m arsynth.build`).
- Dataset card generator whose numbers are all measured from the build report.
