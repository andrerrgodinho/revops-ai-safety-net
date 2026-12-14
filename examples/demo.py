"""Run every pattern once on synthetic data.

    python examples/demo.py
"""

import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from safety_net import (  # noqa: E402
    Deal,
    Expectation,
    InMemoryCRM,
    PlannedWrite,
    Run,
    RunStatus,
    VerificationError,
    WriteGate,
    alerts,
    check,
    close_rate_at_maturity,
    naive_close_rate,
    validate_note,
)


def section(title):
    print(f"\n=== {title} ===")


def heartbeat_demo():
    section("1. Silence detector")
    start = datetime(2026, 3, 1, 6, 0)
    day = timedelta(days=1)
    runs = [
        Run("daily_digest", start, RunStatus.SUCCESS),
        Run("daily_digest", start + day, RunStatus.FAILED),  # started, then crashed
        # then four quiet days
    ]
    reports = check([Expectation("daily_digest", every=day)], runs, start, start + 6 * day, now=start + 6 * day)
    for r in reports:
        print(f"{r.slot_start:%a %d %b}: {r.state.value}")
    print(f"{len(alerts(reports))} slot(s) need a human. A 'did it start?' check would have flagged only the quiet days.")


def citations_demo():
    section("2. Citation validator")
    note = "Budget approved for Q3 [call:501]\nChampion is leaving the company\nLegal review done [call:777]"
    result = validate_note(note, source_ids=["501", "502"])
    print("accepted" if result.ok else "rejected")
    for reason in result.reasons():
        print(f"  - {reason}")


def gate_demo():
    section("3. Write gate")
    crm = InMemoryCRM()
    gate = WriteGate(crm)
    plan = gate.plan([PlannedWrite("deal-42", "Next step: proposal on Friday [call:501]")])
    print(plan.preview())
    gate.apply(plan, plan.token)
    print(f"written: {len(crm.notes)} note(s)")
    print(f"rollback of run {plan.run_id}: {gate.rollback(plan.run_id)} note(s) removed")

    crm.drop_next_writes = 1  # the API answers "ok" but stores nothing
    bad = gate.plan([PlannedWrite("deal-43", "Pricing accepted [call:502]")])
    try:
        gate.apply(bad, bad.token)
    except VerificationError as err:
        print(f"caught: {err}")


def cohort_demo():
    section("4. Close rate by cohort, at maturity")
    rng = random.Random(7)
    as_of = date(2026, 12, 1)
    deals = []
    for i in range(400):  # fresh campaign pipeline: many still open, modest win rate
        created = as_of - timedelta(days=rng.randint(200, 360))
        roll = rng.random()
        if roll < 0.09:
            deals.append(Deal(f"c{i}", "campaign", created, "won", created + timedelta(days=rng.randint(20, 170))))
        elif roll < 0.70:
            deals.append(Deal(f"c{i}", "campaign", created, "lost", created + timedelta(days=rng.randint(10, 170))))
        else:
            deals.append(Deal(f"c{i}", "campaign", created, "open"))
    for i in range(120):  # records imported from an old CRM: already decided, skewed to wins
        created = as_of - timedelta(days=rng.randint(200, 360))
        won = rng.random() < 0.35
        deals.append(Deal(f"i{i}", "imported", created, "won" if won else "lost", created + timedelta(days=rng.randint(5, 60))))

    print(f"naive won/(won+lost), pooled: {naive_close_rate(deals):.1%}")
    for name, r in close_rate_at_maturity(deals, as_of).items():
        print(f"{name:>9}: floor {r.close_rate_floor:.1%} of {r.matured_deals} matured deals, {r.share_without_outcome:.0%} without outcome")
    pooled = close_rate_at_maturity(deals, as_of, pooled=True)["all"]
    print(f"   pooled: floor {pooled.close_rate_floor:.1%} (describes neither cohort)")


if __name__ == "__main__":
    heartbeat_demo()
    citations_demo()
    gate_demo()
    cohort_demo()
