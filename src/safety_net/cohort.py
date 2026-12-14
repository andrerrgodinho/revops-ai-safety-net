"""Close rate that does not lie.

Two common ways a close rate gets inflated:

* Mixing cohorts. Deals imported from an old CRM arrive with their
  history already decided, often skewed toward wins that someone bothered
  to keep. Pool them with fresh pipeline and the headline rate drifts up.
* Ignoring open deals. ``won / (won + lost)`` silently drops every deal
  that has not closed yet, which flatters young pipelines.

This module measures each cohort separately, only counts deals old enough
to have had a fair chance to close (the maturity window), and reports the
rate as a floor together with the share of deals that still had no
outcome at maturity. Some of those may still win, so the true rate is at
least the floor, not exactly it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Literal

Outcome = Literal["won", "lost", "open"]


@dataclass(frozen=True)
class Deal:
    id: str
    cohort: str
    created_at: date
    outcome: Outcome
    closed_at: date | None = None


@dataclass(frozen=True)
class CohortRate:
    cohort: str
    matured_deals: int
    won_within_window: int
    without_outcome: int
    close_rate_floor: float
    share_without_outcome: float


def naive_close_rate(deals: Iterable[Deal]) -> float:
    """won / (won + lost), all cohorts pooled, open deals ignored. Shown for contrast."""
    deals = list(deals)
    won = sum(1 for d in deals if d.outcome == "won")
    lost = sum(1 for d in deals if d.outcome == "lost")
    return won / (won + lost) if won + lost else 0.0


def close_rate_at_maturity(
    deals: Iterable[Deal],
    as_of: date,
    maturity_days: int = 180,
    pooled: bool = False,
) -> dict[str, CohortRate]:
    """Close rate per cohort, counting only deals created at least `maturity_days` before `as_of`.

    A deal counts as won only if it was won inside its own window. A deal
    still open at the end of the window, or closed after it, counts as
    without outcome. With ``pooled=True`` everything is reported under a
    single "all" key, which is useful to show how mixing cohorts moves the
    number.
    """
    window = timedelta(days=maturity_days)
    groups: dict[str, list[Deal]] = {}
    for deal in deals:
        if deal.created_at + window > as_of:
            continue  # too young to judge
        key = "all" if pooled else deal.cohort
        groups.setdefault(key, []).append(deal)

    results: dict[str, CohortRate] = {}
    for cohort, items in sorted(groups.items()):
        won = 0
        no_outcome = 0
        for d in items:
            closed_in_window = d.closed_at is not None and d.closed_at <= d.created_at + window
            if d.outcome == "won" and closed_in_window:
                won += 1
            elif d.outcome == "open" or not closed_in_window:
                no_outcome += 1
        n = len(items)
        results[cohort] = CohortRate(
            cohort=cohort,
            matured_deals=n,
            won_within_window=won,
            without_outcome=no_outcome,
            close_rate_floor=won / n if n else 0.0,
            share_without_outcome=no_outcome / n if n else 0.0,
        )
    return results
