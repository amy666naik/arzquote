"""The business case. Simple on purpose: a customer should be able to redo it on paper."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Inputs:
    """Assumptions about one customer, in their currency. The starting values are in the customer's business.json."""

    inquiries_per_day: float
    days_per_month: float
    minutes_now: float
    minutes_with: float
    hourly_cost: float
    setup_cost: float
    monthly_cost: float
    order_profit: float              # what the business earns on an average order


@dataclass(frozen=True)
class Result:
    hours_saved: float               # a month
    saving: float                    # a month, before running costs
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
