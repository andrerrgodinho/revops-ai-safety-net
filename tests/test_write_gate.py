import json

import pytest

from safety_net.crm import InMemoryCRM
from safety_net.write_gate import GateError, PlannedWrite, VerificationError, WriteGate

WRITES = [PlannedWrite("deal-1", "Budget approved [call:1]"), PlannedWrite("deal-2", "Champion confirmed [call:2]")]


def test_plan_is_a_dry_run():
    crm = InMemoryCRM()
    gate = WriteGate(crm)
    plan = gate.plan(WRITES)
    assert crm.notes == {}
    assert plan.token in plan.preview()
    assert "nothing written yet" in plan.preview()


def test_apply_requires_the_matching_token():
    crm = InMemoryCRM()
    gate = WriteGate(crm)
    plan = gate.plan(WRITES)
    with pytest.raises(GateError):
        gate.apply(plan, "not-the-token")
    assert crm.notes == {}


def test_token_does_not_carry_over_to_a_changed_batch():
    gate = WriteGate(InMemoryCRM())
    plan = gate.plan(WRITES)
    tampered = plan.__class__(run_id=plan.run_id, writes=plan.writes + (PlannedWrite("deal-3", "x [call:3]"),), token=plan.token)
    with pytest.raises(GateError):
        gate.apply(tampered, plan.token)


def test_approved_batch_is_written_and_journaled():
    crm = InMemoryCRM()
    gate = WriteGate(crm)
    plan = gate.plan(WRITES)
    applied = gate.apply(plan, plan.token)
    assert len(applied) == 2
    assert {n["record_id"] for n in crm.notes.values()} == {"deal-1", "deal-2"}
    assert all(e.run_id == plan.run_id for e in gate.journal)


def test_write_that_did_not_land_rolls_back_the_run():
    crm = InMemoryCRM()
    gate = WriteGate(crm)
    plan = gate.plan(WRITES)
    # First write lands, second one "succeeds" without storing anything.
    original_create = crm.create_note
    calls = {"n": 0}

    def flaky_create(record_id, body):
        calls["n"] += 1
        if calls["n"] == 2:
            crm.drop_next_writes = 1
        return original_create(record_id, body)

    crm.create_note = flaky_create
    with pytest.raises(VerificationError):
        gate.apply(plan, plan.token)
    assert crm.notes == {}  # the first, real write was undone too
    assert gate.journal == []


def test_rollback_by_run_id_only_touches_that_run():
    crm = InMemoryCRM()
    gate = WriteGate(crm)
    first = gate.plan(WRITES[:1])
    second = gate.plan(WRITES[1:])
    gate.apply(first, first.token)
    gate.apply(second, second.token)
    assert gate.rollback(first.run_id) == 1
    assert [n["record_id"] for n in crm.notes.values()] == ["deal-2"]


def test_journal_file_survives_and_reflects_rollback(tmp_path):
    path = tmp_path / "journal.jsonl"
    crm = InMemoryCRM()
    gate = WriteGate(crm, journal_path=path)
    plan = gate.plan(WRITES)
    gate.apply(plan, plan.token)
    entries = [json.loads(line) for line in path.read_text().splitlines()]
    assert [e["run_id"] for e in entries] == [plan.run_id, plan.run_id]  # plain JSON lines, readable anywhere
    gate.rollback(plan.run_id)
    assert path.read_text() == ""
