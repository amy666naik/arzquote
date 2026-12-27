"""The business case. Simple on purpose: a customer should be able to redo it on paper."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Inputs:
    """Assumptions about a fictional trader. In a real project every one of them comes from the customer."""

    inquiries_per_day: float = 40
    days_per_month: float = 26
    minutes_now: float = 12
    minutes_with: float = 4
    hourly_cost: float = 36          # AED 7,500 a month for a sales coordinator with visa and insurance, over 208 hours
    setup_cost: float = 20_000
    monthly_cost: float = 1_200
    order_profit: float = 450        # an average order of AED 3,000 at 15% margin


@dataclass(frozen=True)
class Result:
    hours_saved: float               # a month
    saving: float                    # AED a month, before running costs
    net_monthly: float
    first_year: float
    payback_months: float | None     # None if it never pays back on time saved alone
    orders_to_cover: float           # extra orders a week that would cover the whole first-year cost


def case(i: Inputs) -> Result:
    hours = i.inquiries_per_day * i.days_per_month * max(i.minutes_now - i.minutes_with, 0) / 60
    saving = hours * i.hourly_cost
    net = saving - i.monthly_cost
    cost = i.setup_cost + 12 * i.monthly_cost
    return Result(hours, saving, net, 12 * net - i.setup_cost, i.setup_cost / net if net > 0 else None,
                  cost / i.order_profit / 52)
