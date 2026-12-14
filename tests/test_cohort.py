from datetime import date, timedelta

from safety_net.cohort import Deal, close_rate_at_maturity, naive_close_rate

AS_OF = date(2026, 12, 1)
OLD = AS_OF - timedelta(days=300)


def deal(i, cohort, outcome, days_to_close=None, created=OLD):
    closed = created + timedelta(days=days_to_close) if days_to_close is not None else None
    return Deal(id=str(i), cohort=cohort, created_at=created, outcome=outcome, closed_at=closed)


def test_young_deals_are_excluded():
    young = deal(1, "campaign", "open", created=AS_OF - timedelta(days=30))
    assert close_rate_at_maturity([young], AS_OF) == {}


def test_win_after_the_window_counts_as_no_outcome():
    late_win = deal(1, "campaign", "won", days_to_close=200)
    rate = close_rate_at_maturity([late_win], AS_OF)["campaign"]
    assert rate.won_within_window == 0
    assert rate.without_outcome == 1


def test_open_deals_stay_in_the_denominator():
    deals = [deal(1, "campaign", "won", 40), deal(2, "campaign", "open"), deal(3, "campaign", "lost", 60), deal(4, "campaign", "open")]
    rate = close_rate_at_maturity(deals, AS_OF)["campaign"]
    assert rate.close_rate_floor == 0.25
    assert rate.share_without_outcome == 0.5
    assert naive_close_rate(deals) == 0.5  # won / (won + lost) ignores the two open deals


def test_mixing_cohorts_moves_the_headline():
    campaign = [deal(i, "campaign", "won" if i < 2 else "lost", 50) for i in range(20)]
    imported = [deal(100 + i, "imported", "won" if i < 6 else "lost", 10) for i in range(10)]
    per_cohort = close_rate_at_maturity(campaign + imported, AS_OF)
    pooled = close_rate_at_maturity(campaign + imported, AS_OF, pooled=True)["all"]
    assert per_cohort["campaign"].close_rate_floor == 0.10
    assert per_cohort["imported"].close_rate_floor == 0.60
    assert round(pooled.close_rate_floor, 3) == round(8 / 30, 3)  # the blended number describes neither cohort
