"""Reject AI-written notes that make claims without a source.

When an LLM summarises sales calls into a CRM note, the risky output is
not the obviously wrong sentence. It is the plausible one that no call
ever supported. This validator makes every claim carry a citation to the
call it came from, and rejects the note if any claim does not.

Citation format: ``[call:ID]`` anywhere in the line, for example
``Budget approved for Q3 [call:8812]``.

Lines that are only structure (empty lines, markdown headings and labels
that end with a colon) are not claims and need no citation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

CITATION = re.compile(r"\[call:([A-Za-z0-9_-]+)\]")


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    uncited: tuple[str, ...]
    unknown_sources: tuple[str, ...]

    def reasons(self) -> list[str]:
        out = [f"uncited claim: {line}" for line in self.uncited]
        out += [f"citation to a call that was not provided: {cid}" for cid in self.unknown_sources]
        return out


def _is_structure(line: str) -> bool:
    stripped = line.strip()
    return not stripped or stripped.startswith("#") or (stripped.endswith(":") and CITATION.search(stripped) is None)


def validate_note(text: str, source_ids: Iterable[str]) -> ValidationResult:
    """Check that every claim cites a call, and only calls we actually gave the model."""
    known = {str(s) for s in source_ids}
    uncited: list[str] = []
    unknown: list[str] = []
    for line in text.splitlines():
        if _is_structure(line):
            continue
        cited = CITATION.findall(line)
        if not cited:
            uncited.append(line.strip())
            continue
        for cid in cited:
            if cid not in known and cid not in unknown:
                unknown.append(cid)
    return ValidationResult(ok=not uncited and not unknown, uncited=tuple(uncited), unknown_sources=tuple(unknown))
