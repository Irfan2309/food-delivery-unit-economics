"""Hypothetical monthly marketplace economics. Monetary amounts are in AED."""

import json
from dataclasses import asdict, dataclass, fields
from decimal import Decimal
from fractions import Fraction
from math import ceil
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Assumptions:
    """One month's drivers. Basket value excludes the customer delivery fee."""

    average_order_value_aed: Decimal
    restaurant_commission_rate: Decimal
    customer_delivery_fee_aed: Decimal
    delivery_cost_per_order_aed: Decimal
    platform_promotion_per_order_aed: Decimal
    payment_processing_rate: Decimal
    other_variable_cost_per_order_aed: Decimal
    monthly_orders: int
    monthly_fixed_costs_aed: Decimal

    def __post_init__(self) -> None:
        for field in fields(self):
            name = field.name
            value = getattr(self, name)
            if name == "monthly_orders":
                if type(value) is not int or value < 0:
                    raise ValueError("monthly_orders must be a nonnegative integer")
                continue
            if type(value) not in (int, float, Decimal):
                raise ValueError(f"{name} must be numeric")
            amount = Decimal(str(value))
            if not amount.is_finite() or amount < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
            if name.endswith("_rate") and amount > 1:
                raise ValueError(f"{name} must be between 0 and 1")
            object.__setattr__(self, name, amount)


def load_base(path: Path = ROOT / "config" / "assumptions.json") -> Assumptions:
    """Load and validate base assumptions without learning from public benchmarks."""
    config = json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)
    return Assumptions(**config["base"])


@dataclass(frozen=True)
class Results:
    """Undefined ratios and per-order thresholds are None. Rates are fractions."""

    monthly_gmv: Decimal
    commission_revenue_per_order: Decimal
    revenue_per_order: Decimal
    payment_cost_per_order: Decimal
    variable_cost_per_order: Decimal
    contribution_per_order: Decimal
    contribution_margin_pct: Decimal | None
    monthly_revenue: Decimal
    monthly_variable_costs: Decimal
    monthly_contribution: Decimal
    monthly_fixed_costs: Decimal
    monthly_operating_profit: Decimal
    operating_margin_pct: Decimal | None
    revenue_to_gmv_ratio: Decimal | None
    break_even_orders: int | Literal["Not achievable"]
    maximum_break_even_promotion: Decimal | None
    required_commission_rate: Decimal | None
    threshold_notes: tuple[str, ...]


def calculate(a: Assumptions) -> Results:
    """Evaluate one operating month at constant per-order economics."""
    basket = a.average_order_value_aed
    orders = a.monthly_orders
    fixed = a.monthly_fixed_costs_aed
    commission = basket * a.restaurant_commission_rate
    revenue = commission + a.customer_delivery_fee_aed
    payment = basket * a.payment_processing_rate
    before_promo = (
        a.delivery_cost_per_order_aed + payment + a.other_variable_cost_per_order_aed
    )
    variable = before_promo + a.platform_promotion_per_order_aed
    contribution = revenue - variable
    gmv = basket * orders
    monthly_revenue = revenue * orders
    monthly_contribution = contribution * orders
    profit = monthly_contribution - fixed

    if fixed == 0:
        break_even = 0
    elif contribution > 0:
        # Exact ceiling avoids rounding a fractional order down at an integer boundary.
        break_even = ceil(Fraction(fixed) / Fraction(contribution))
    else:
        break_even = "Not achievable"

    notes = []
    promo = required_rate = None
    if orders:
        fixed_per_order = fixed / orders
        promo = revenue - before_promo - fixed_per_order
        if promo < 0:
            notes.append("Eliminating promotions alone is insufficient to break even.")
        if basket:
            required_rate = (
                variable + fixed_per_order - a.customer_delivery_fee_aed
            ) / basket
            if required_rate > 1:
                notes.append("Required commission exceeds 100%.")
            elif required_rate < 0:
                notes.append("Delivery fees cover all costs at 0% commission.")
        else:
            notes.append("Commission has no effect at zero basket value.")
    else:
        notes.append(
            "Per-order promotion and commission thresholds are undefined at zero orders."
        )

    return Results(
        monthly_gmv=gmv,
        commission_revenue_per_order=commission,
        revenue_per_order=revenue,
        payment_cost_per_order=payment,
        variable_cost_per_order=variable,
        contribution_per_order=contribution,
        contribution_margin_pct=contribution / revenue if revenue else None,
        monthly_revenue=monthly_revenue,
        monthly_variable_costs=variable * orders,
        monthly_contribution=monthly_contribution,
        monthly_fixed_costs=fixed,
        monthly_operating_profit=profit,
        operating_margin_pct=profit / monthly_revenue if monthly_revenue else None,
        revenue_to_gmv_ratio=monthly_revenue / gmv if gmv else None,
        break_even_orders=break_even,
        maximum_break_even_promotion=promo,
        required_commission_rate=required_rate,
        threshold_notes=tuple(notes),
    )


def write_base_metrics(result: Results, output: Path) -> None:
    metrics = json.dumps(asdict(result), default=str, indent=2)
    output.parent.mkdir(exist_ok=True)
    output.write_text(metrics + "\n", encoding="utf-8")


if __name__ == "__main__":
    output = ROOT / "outputs" / "base_metrics.json"
    write_base_metrics(calculate(load_base()), output)
    print(output.read_text(encoding="utf-8"))
