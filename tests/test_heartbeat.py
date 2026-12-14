from datetime import datetime, timedelta

from safety_net.heartbeat import Expectation, Run, RunStatus, SlotState, alerts, check

DAY = timedelta(days=1)
START = datetime(2026, 1, 1, 6, 0)


def daily(job="digest"):
    return Expectation(job=job, every=DAY, grace=timedelta(hours=2))


def test_successful_runs_are_present():
    runs = [Run("digest", START + i * DAY + timedelta(minutes=5), RunStatus.SUCCESS) for i in range(3)]
    reports = check([daily()], runs, START, START + 3 * DAY, now=START + 3 * DAY)
    assert [r.state for r in reports] == [SlotState.PRESENT] * 3
    assert alerts(reports) == []


def test_failed_run_is_not_presence():
    # The bug this module exists for: a run that started counts as "seen",
    # but it failed. It must be reported as a failure, not as present.
    runs = [Run("digest", START + timedelta(minutes=5), RunStatus.FAILED)]
    reports = check([daily()], runs, START, START + DAY, now=START + DAY)
    assert reports[0].state is SlotState.FAILED
    assert len(alerts(reports)) == 1

    naive_present = any(r.started_at >= START for r in runs)  # "it started, so it is alive"
    assert naive_present  # the naive check would have stayed green


def test_retry_that_succeeds_clears_the_slot():
    runs = [
        Run("digest", START + timedelta(minutes=5), RunStatus.FAILED),
        Run("digest", START + timedelta(minutes=40), RunStatus.SUCCESS),
    ]
    reports = check([daily()], runs, START, START + DAY, now=START + DAY)
    assert reports[0].state is SlotState.PRESENT
    assert reports[0].runs_seen == 2


def test_silence_is_reported_as_missing():
    # Four quiet days: no errors anywhere, just nothing.
    runs = [Run("digest", START + timedelta(minutes=5), RunStatus.SUCCESS)]
    reports = check([daily()], runs, START, START + 5 * DAY, now=START + 5 * DAY)
    states = [r.state for r in reports]
    assert states == [SlotState.PRESENT] + [SlotState.MISSING] * 4
    assert len(alerts(reports)) == 4


def test_slot_inside_grace_period_is_not_judged_yet():
    reports = check([daily()], [], START, START + DAY, now=START + timedelta(hours=1))
    assert reports == []


def test_running_is_neither_alert_nor_presence():
    runs = [Run("digest", START + timedelta(minutes=5), RunStatus.RUNNING)]
    reports = check([daily()], runs, START, START + DAY, now=START + timedelta(hours=3))
    assert reports[0].state is SlotState.RUNNING
    assert alerts(reports) == []


def test_jobs_are_judged_independently():
    runs = [Run("digest", START + timedelta(minutes=5), RunStatus.SUCCESS)]
    reports = check([daily("digest"), daily("call_reader")], runs, START, START + DAY, now=START + DAY)
    by_job = {r.job: r.state for r in reports}
    assert by_job == {"digest": SlotState.PRESENT, "call_reader": SlotState.MISSING}
