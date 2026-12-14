"""Silence detection for scheduled jobs.

A scheduled job that stops running rarely raises an error. It just goes
quiet, and nobody notices until a number looks wrong weeks later.

This module checks the slots in which a job was expected to run against
the runs that were actually recorded, and reports for every slot whether
the job succeeded, failed, is still running or never ran.

The rule that matters: a slot only counts as present when a run in it
finished successfully. A run that started and then failed is a failure,
not presence. Treating "started" as "present" hides failures behind a
green check, which is the exact bug this module exists to prevent.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Iterable


class RunStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    RUNNING = "running"


class SlotState(str, Enum):
    PRESENT = "present"
    FAILED = "failed"
    RUNNING = "running"
    MISSING = "missing"


@dataclass(frozen=True)
class Run:
    job: str
    started_at: datetime
    status: RunStatus


@dataclass(frozen=True)
class Expectation:
    """How often a job should run, and how late it may start."""

    job: str
    every: timedelta
    grace: timedelta = timedelta(hours=1)


@dataclass(frozen=True)
class SlotReport:
    job: str
    slot_start: datetime
    state: SlotState
    runs_seen: int


def expected_slots(expectation: Expectation, start: datetime, end: datetime) -> list[datetime]:
    """Slot start times from `start` (inclusive) to `end` (exclusive)."""
    if expectation.every <= timedelta(0):
        raise ValueError("Expectation.every must be positive")
    slots = []
    current = start
    while current < end:
        slots.append(current)
        current += expectation.every
    return slots


def _state_for(runs: list[Run]) -> SlotState:
    statuses = {run.status for run in runs}
    if RunStatus.SUCCESS in statuses:
        return SlotState.PRESENT
    if RunStatus.RUNNING in statuses:
        return SlotState.RUNNING
    if RunStatus.FAILED in statuses:
        return SlotState.FAILED
    return SlotState.MISSING


def check(
    expectations: Iterable[Expectation],
    runs: Iterable[Run],
    start: datetime,
    end: datetime,
    now: datetime,
) -> list[SlotReport]:
    """Judge every expected slot between `start` and `end`.

    A slot with no runs is only reported once its grace period has passed,
    so a job that is merely late today is not flagged as missing.
    """
    runs = list(runs)
    reports: list[SlotReport] = []
    for expectation in expectations:
        job_runs = [run for run in runs if run.job == expectation.job]
        for slot_start in expected_slots(expectation, start, end):
            slot_end = slot_start + expectation.every
            in_slot = [run for run in job_runs if slot_start <= run.started_at < slot_end]
            if not in_slot and now < slot_start + expectation.grace:
                continue  # not due yet
            reports.append(
                SlotReport(
                    job=expectation.job,
                    slot_start=slot_start,
                    state=_state_for(in_slot),
                    runs_seen=len(in_slot),
                )
            )
    return reports


def alerts(reports: Iterable[SlotReport]) -> list[SlotReport]:
    """Slots that need a human: failed or missing."""
    return [r for r in reports if r.state in (SlotState.FAILED, SlotState.MISSING)]
