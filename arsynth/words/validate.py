"""Structural validation for word-problem templates (seed or LLM-drafted)."""
from __future__ import annotations

import re

from .schemas import Schema

PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
PRONOUNS = re.compile(r"\b(he|she|him|her|his|hers|himself|herself)\b", re.I)
# "Mira brings 8 guests": is Mira one of the people? Such wording cannot be answered for sure.
UNCLEAR_HEADCOUNT = re.compile(
    r"\b(leads?|leading|brings?|bringing|invit\w+|gathers?|gathering|coordinates?|houses|takes?|taking|hosts?|guides?|"
    r"joins?|accompanies|treats?)\b[^.?]*\{ppl\}|\{name\d?\}[^.?]*\b(and|with)\s+\{ppl\}", re.I)
ENTITY_KEYS = {"name", "name2", "name3", "item", "items", "item2", "items2", "container", "containers", "place"}


def validate_template(text: str, schema: Schema) -> str | None:
    """Return an error message, or None if the template is usable."""
    if not isinstance(text, str):
        return "not a string"
    if not 30 <= len(text) <= 520:
        return "length out of range"
    if not text.rstrip().endswith("?"):
        return "must end with a question mark"
    if text.count("?") != 1:
        return "exactly one question"
    bare = PLACEHOLDER.sub("", text)  # placeholder names like {name2} may contain digits
    for lit in schema.literals:
        bare = bare.replace(lit, "")
    if re.search(r"\d", bare):
        return "contains a literal digit"
    if text.count("{") != text.count("}"):
        return "unbalanced braces"
    used = PLACEHOLDER.findall(text)
    for u in used:
        if u not in ENTITY_KEYS and u not in schema.shown:
            return f"unknown placeholder {{{u}}}"
    missing = [s for s in schema.shown if s not in used]
    if missing:
        return f"missing number slots {missing}"
    for s in schema.shown:
        if used.count(s) > 2:
            return f"slot {s} used too often"
    if "{name" in text and UNCLEAR_HEADCOUNT.search(text):
        return "unclear whether the named person is counted"
    if PRONOUNS.search(text):
        return "uses gendered pronouns"
    if "$" in text or "%" in text:
        return "stray $ or % (formatting is added automatically)"
    if "name" not in used and "place" not in used and "{name" not in text and schema.entities and "name" in schema.entities:
        pass
    try:
        text.format(**{k: "x" for k in ENTITY_KEYS | set(schema.shown)})
    except (KeyError, IndexError, ValueError) as e:
        return f"format error {e!r}"
    return None
