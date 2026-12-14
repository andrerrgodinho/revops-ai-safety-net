"""Minimal HubSpot adapter for the write gate.

A thin example of plugging the gate into HubSpot's CRM v3 API with only
the standard library. It is not exercised by the test suite: check the
association type and how your portal stores note bodies before using it
against real data, and start with the gate's dry run.

Auth: a private app token in the HUBSPOT_TOKEN environment variable, with
the notes and the target object scopes.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

API = "https://api.hubapi.com"

# HubSpot-defined association type for note -> deal. Use the matching id
# for companies or contacts if you attach notes there instead.
NOTE_TO_DEAL = 214


class HubSpotNotesCRM:
    def __init__(self, token: str | None = None, association_type_id: int = NOTE_TO_DEAL) -> None:
        self.token = token or os.environ["HUBSPOT_TOKEN"]
        self.association_type_id = association_type_id

    def _request(self, method: str, path: str, body: dict | None = None) -> dict | None:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            API + path,
            data=data,
            method=method,
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return None
            raise

    def create_note(self, record_id: str, body: str) -> str:
        payload = {
            "properties": {"hs_note_body": body, "hs_timestamp": str(int(time.time() * 1000))},
            "associations": [
                {
                    "to": {"id": record_id},
                    "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": self.association_type_id}],
                }
            ],
        }
        created = self._request("POST", "/crm/v3/objects/notes", payload)
        return str(created["id"])

    def get_note(self, note_id: str) -> dict | None:
        found = self._request("GET", f"/crm/v3/objects/notes/{note_id}?properties=hs_note_body")
        if found is None:
            return None
        return {"id": str(found["id"]), "record_id": None, "body": found["properties"].get("hs_note_body") or ""}

    def delete_note(self, note_id: str) -> None:
        self._request("DELETE", f"/crm/v3/objects/notes/{note_id}")
