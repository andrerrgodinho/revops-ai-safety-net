"""The small CRM surface the write gate needs, plus an in-memory fake."""

from __future__ import annotations

import itertools
from typing import Protocol


class CRM(Protocol):
    def create_note(self, record_id: str, body: str) -> str:
        """Attach a note to a record and return the new note id."""

    def get_note(self, note_id: str) -> dict | None:
        """Return ``{"id", "record_id", "body"}`` or None if it does not exist."""

    def delete_note(self, note_id: str) -> None:
        """Remove a note. Deleting a missing note is not an error."""


class InMemoryCRM:
    """A fake CRM for tests and demos.

    ``drop_next_writes`` simulates the nasty failure mode: the API answers
    with an id as if the write worked, but nothing is stored. A gate that
    trusts the return code would report success.
    """

    def __init__(self) -> None:
        self.notes: dict[str, dict] = {}
        self._ids = itertools.count(1)
        self.drop_next_writes = 0

    def create_note(self, record_id: str, body: str) -> str:
        note_id = f"n{next(self._ids)}"
        if self.drop_next_writes > 0:
            self.drop_next_writes -= 1
            return note_id
        self.notes[note_id] = {"id": note_id, "record_id": record_id, "body": body}
        return note_id

    def get_note(self, note_id: str) -> dict | None:
        return self.notes.get(note_id)

    def delete_note(self, note_id: str) -> None:
        self.notes.pop(note_id, None)
