"""Write a one-page commercial review from an executed scenario analysis."""

import csv
from pathlib import Path
from decimal import Decimal

from matplotlib.figure import Figure

from .scenarios import Scenario, run_scenarios
from .sensitivity import Cell, sensitivity
from .unit_economics import ROOT


def display(value: Decimal | int | str | None, fmt: str) -> str:
    if value is None:
        return "undefined"
    if isinstance(value, str):
        return value
    return format(value, fmt).replace("-", "−")


def write_report(
    cases: dict[str, Scenario], matrix: list[list[Cell]], directory: Path
) -> None:
    """Generate the executive brief and its scenario comparison figure."""
    figures = directory / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    base = cases["base"]
    a, r = base.assumptions, base.results
    scenario_rows = []
    for name, case in cases.items():
        s = case.results
        scenario_rows.append(
            f"| {name.title()} | {case.assumptions.monthly_orders:,} | {s.contribution_per_order:,.3f} | "
            f"{display(s.contribution_margin_pct, '.2%')} | {display(s.monthly_operating_profit, ',.0f')} | "
            f"{display(s.break_even_orders, ',d')} |"
        )

    # Compare two adjacent fulfillment costs at the same sensitivity commission rate.
    lower, higher = matrix[1][2], matrix[2][2]
    promo = r.maximum_break_even_promotion
    if promo is None:
        promotion_action = (
            "Set a completed-order volume before budgeting a per-order promotion."
        )
    elif promo < 0:
        promotion_action = "Review fulfillment and fixed costs before funding promotions. Eliminating the subsidy alone would still leave a loss."
    else:
        promotion_action = (
            f"Test a promotion budget against the AED {promo:,.3f} break-even ceiling per order "
            f"(current spend AED {a.platform_promotion_per_order_aed:,.3f}). Track repeat orders before rolling out a change."
        )
    commission = r.required_commission_rate
    if commission is None or not 0 <= commission <= 1:
        commission_action = "Review the delivery fee and cost structure before changing merchant terms. The calculated commission threshold is undefined or outside the feasible range."
    else:
        commission_action = (
            f"Evaluate merchant terms around the modeled break-even rate of {commission:.4%} "
            f"(current rate {a.restaurant_commission_rate:.2%}). Pilot any change with a merchant cohort and measure retention and assortment."
        )

    with (ROOT / "benchmarks" / "public_financials.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        sources = dict.fromkeys(
            (row["company"], row["reporting_period"], row["source_url"])
            for row in csv.DictReader(stream)
        )
    links = " · ".join(
        f"[{company}, {period}]({url})" for company, period, url in sources
    )
    outcome = (
        "loss"
        if r.monthly_operating_profit < 0
        else "profit"
        if r.monthly_operating_profit > 0
        else "break-even result"
    )
    lines = [
        "# Food delivery marketplace | Monthly business review",
        "",
        f"**Executive takeaway.** Under the hypothetical base assumptions, {a.monthly_orders:,} completed orders produce AED {r.monthly_contribution:,.0f} of contribution against AED {a.monthly_fixed_costs_aed:,.0f} of fixed costs, leaving a monthly {outcome} of AED {abs(r.monthly_operating_profit):,.0f}.",
        "",
        f"On AED {r.monthly_gmv:,.0f} of food GMV, platform revenue is AED {r.monthly_revenue:,.0f}. Revenue of AED {r.revenue_per_order:,.3f} per order covers AED {r.variable_cost_per_order:,.3f} of variable costs. The operating margin is {display(r.operating_margin_pct, '.2%')}.",
        "",
        "## Scenarios",
        "",
        "| One month | Orders | Contribution/order (AED) | Contribution margin | Operating profit (AED) | Break-even orders |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        *scenario_rows,
        "",
        "Basket value and commission determine commission income. Fulfillment and promotions reduce contribution on every order. Volume spreads fixed costs over more deliveries when unit contribution is positive.",
        "",
        "## Commercial decisions",
        "",
        f"1. **Promotion budget.** {promotion_action}",
        f"2. **Delivery economics.** At {lower.commission_rate:.0%} commission, the sensitivity model gives AED {display(higher.monthly_operating_profit, ',.0f')} monthly operating profit at AED {higher.delivery_cost} fulfillment and AED {display(lower.monthly_operating_profit, ',.0f')} at AED {lower.delivery_cost}. Test routing or batching in a limited zone and monitor delivery times alongside cost.",
        f"3. **Restaurant commission.** {commission_action}",
        "",
        "**Scope.** All operating inputs are illustrative. Each threshold changes one driver at the stated volume or unit economics. Basket value excludes delivery fees and taxes. Demand, merchant churn and service quality responses are unmodeled.",
        "",
        f"**Public context.** The issuers report different group-level metrics in USD and EUR. Their disclosures provide context only. {links}",
        "",
    ]
    (directory / "executive_summary.md").write_text("\n".join(lines), encoding="utf-8")
    fig = Figure(figsize=(8, 3.2), layout="constrained")
    ax = fig.subplots()
    values = [float(case.results.monthly_operating_profit) for case in cases.values()]
    bars = ax.barh(
        [name.title() for name in cases],
        values,
        color=["#AF5846" if v < 0 else "#197968" for v in values],
    )
    ax.bar_label(bars, labels=[f"{v:,.0f}" for v in values], padding=5)
    ax.axvline(0, color="#344953", lw=0.9)
    ax.margins(x=0.25)
    ax.invert_yaxis()
    ax.set_title("Monthly operating profit under illustrative assumptions", loc="left")
    ax.set_xlabel("AED per month")
    ax.spines[["top", "right", "left"]].set_visible(False)
    fig.savefig(figures / "scenario_profit.png", dpi=150)


if __name__ == "__main__":
    cases = run_scenarios()
    write_report(cases, sensitivity(cases["base"].assumptions), ROOT / "reports")
