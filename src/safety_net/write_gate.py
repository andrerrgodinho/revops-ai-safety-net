"""A gate between an AI agent and the CRM.

Three rules, in order:

1. Dry run first. Planning a batch writes nothing; it produces a preview
   and an approval token.
2. Explicit approval. Applying a batch requires the token from that exact
   preview, so a person (or a later step that checked the preview) has to
   hand it back. Change the batch and the token no longer matches.
3. Verify the effect, not the reply. After each write the gate reads the
   record back. If the CRM said "ok" but the note is not there, the whole
   run is rolled back and the gate raises.

Every applied write is journaled under a run id, so any run can be undone
later with one call.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .crm import CRM


class GateError(Exception):
    """The batch was not approved, or the approval does not match it."""


class VerificationError(Exception):
    """A write reported success but could not be read back."""


@dataclass(frozen=True)
class PlannedWrite:
    record_id: str
    body: str


@dataclass(frozen=True)
class Plan:
    run_id: str
    writes: tuple[PlannedWrite, ...]
    token: str

    def preview(self) -> str:
        lines = [f"Run {self.run_id}: {len(self.writes)} note(s), nothing written yet."]
        for i, w in enumerate(self.writes, 1):
            first_line = w.body.strip().splitlines()[0] if w.body.strip() else "(empty)"
            lines.append(f"  {i}. record {w.record_id}: {first_line}")
        lines.append(f"To apply, approve with token {self.token}")
        return "\n".join(lines)


@dataclass
class JournalEntry:
    run_id: str
    record_id: str
    note_id: str


@dataclass
class WriteGate:
    crm: CRM
    journal_path: Path | None = None
    journal: list[JournalEntry] = field(default_factory=list)

    @staticmethod
    def _token(run_id: str, writes: tuple[PlannedWrite, ...]) -> str:
        payload = json.dumps([run_id, [asdict(w) for w in writes]], sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()[:8]

    def plan(self, writes: list[PlannedWrite]) -> Plan:
        run_id = uuid.uuid4().hex[:12]
        frozen = tuple(writes)
        return Plan(run_id=run_id, writes=frozen, token=self._token(run_id, frozen))

    def apply(self, plan: Plan, approval_token: str) -> list[JournalEntry]:
        if approval_token != self._token(plan.run_id, plan.writes):
            raise GateError("approval token does not match this batch; re-plan and review the preview")
        applied: list[JournalEntry] = []
        for write in plan.writes:
            note_id = self.crm.create_note(write.record_id, write.body)
            entry = JournalEntry(run_id=plan.run_id, record_id=write.record_id, note_id=note_id)
            self._record(entry)
            applied.append(entry)
            stored = self.crm.get_note(note_id)
            if stored is None or stored.get("body", "").strip() != write.body.strip():
                undone = self.rollback(plan.run_id)
                raise VerificationError(
                    f"note {note_id} on record {write.record_id} was not found after writing; "
                    f"run {plan.run_id} rolled back ({undone} note(s) removed)"
                )
        return applied

    def rollback(self, run_id: str) -> int:
        """Delete every note written by `run_id`. Returns how many were removed."""
        removed = 0
        for entry in [e for e in self.journal if e.run_id == run_id]:
            if self.crm.get_note(entry.note_id) is not None:
                self.crm.delete_note(entry.note_id)
                removed += 1
            self.journal.remove(entry)
        self._rewrite_journal()
        return removed

    def _record(self, entry: JournalEntry) -> None:
        self.journal.append(entry)
        if self.journal_path is not None:
            with self.journal_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(asdict(entry)) + "\n")

    def _rewrite_journal(self) -> None:
        if self.journal_path is None:
            return
        with self.journal_path.open("w", encoding="utf-8") as fh:
            for entry in self.journal:
                fh.write(json.dumps(asdict(entry)) + "\n")
