from dataclasses import replace
from decimal import Decimal as D

import pytest

from src.unit_economics import calculate, load_base


@pytest.fixture
def base():
    return load_base()


def test_base_case(base):
    r = calculate(base)
    expected = {
        "monthly_gmv": "6500000",
        "commission_revenue_per_order": "16.25",
        "revenue_per_order": "23.25",
        "payment_cost_per_order": "1.625",
        "variable_cost_per_order": "18.625",
        "contribution_per_order": "4.625",
        "monthly_revenue": "2325000",
        "monthly_variable_costs": "1862500",
        "monthly_contribution": "462500",
        "monthly_fixed_costs": "500000",
        "monthly_operating_profit": "-37500",
        "break_even_orders": "108109",
        "maximum_break_even_promotion": "3.625",
    }
    for field, value in expected.items():
        assert getattr(r, field) == D(value)
    assert r.required_commission_rate == D("16.625") / 65
    assert r.revenue_to_gmv_ratio == D("23.25") / 65
    assert r.contribution_margin_pct == D("4.625") / D("23.25")
    assert r.operating_margin_pct == D("-37500") / 2325000
    assert not r.threshold_notes


def test_minimum_whole_orders(base):
    n = calculate(base).break_even_orders
    assert calculate(replace(base, monthly_orders=n - 1)).monthly_operating_profit == D(
        "-0.5"
    )
    assert calculate(replace(base, monthly_orders=n)).monthly_operating_profit == D(
        "4.125"
    )


def test_thresholds_reconcile(base):
    r = calculate(base)
    assert (
        calculate(
            replace(
                base, platform_promotion_per_order_aed=r.maximum_break_even_promotion
            )
        ).monthly_operating_profit
        == 0
    )
    assert abs(
        calculate(
            replace(base, restaurant_commission_rate=r.required_commission_rate)
        ).monthly_operating_profit
    ) < D("1e-18")


def test_zero_orders(base):
    r = calculate(replace(base, monthly_orders=0))
    assert (
        r.monthly_gmv
        == r.monthly_revenue
        == r.monthly_variable_costs
        == r.monthly_contribution
        == 0
    )
    assert r.monthly_operating_profit == -base.monthly_fixed_costs_aed
    assert r.operating_margin_pct is r.revenue_to_gmv_ratio is None
    assert r.required_commission_rate is r.maximum_break_even_promotion is None
    assert r.break_even_orders == 108109


def test_zero_basket(base):
    r = calculate(replace(base, average_order_value_aed=0))
    assert (
        r.monthly_gmv == r.commission_revenue_per_order == r.payment_cost_per_order == 0
    )
    assert r.revenue_per_order == base.customer_delivery_fee_aed
    assert r.required_commission_rate is r.revenue_to_gmv_ratio is None
    assert r.maximum_break_even_promotion == -11


def test_zero_revenue(base):
    r = calculate(
        replace(base, restaurant_commission_rate=0, customer_delivery_fee_aed=0)
    )
    assert r.contribution_margin_pct is r.operating_margin_pct is None
    assert r.revenue_to_gmv_ratio == 0


@pytest.mark.parametrize("promo", [0, D("8.625"), 10])
def test_zero_fixed_costs(base, promo):
    a = replace(base, monthly_fixed_costs_aed=0, platform_promotion_per_order_aed=promo)
    assert calculate(a).break_even_orders == 0
    assert calculate(replace(a, monthly_orders=0)).monthly_operating_profit == 0


@pytest.mark.parametrize("promo,contribution", [(D("8.625"), 0), (10, D("-1.375"))])
def test_nonpositive_contribution(base, promo, contribution):
    r = calculate(replace(base, platform_promotion_per_order_aed=promo))
    assert r.contribution_per_order == contribution
    assert r.break_even_orders == "Not achievable"


def test_infeasible_thresholds(base):
    r = calculate(replace(base, delivery_cost_per_order_aed=100))
    assert r.maximum_break_even_promotion < 0 and r.required_commission_rate > 1
    assert len(r.threshold_notes) == 2
    r = calculate(replace(base, customer_delivery_fee_aed=40))
    assert r.required_commission_rate < 0 and "0% commission" in r.threshold_notes[0]


@pytest.mark.parametrize("name", list(load_base().__dataclass_fields__))
@pytest.mark.parametrize(
    "value", [-1, float("nan"), float("inf"), float("-inf"), True, "3"]
)
def test_invalid_driver(base, name, value):
    with pytest.raises(ValueError, match=name):
        replace(base, **{name: value})


@pytest.mark.parametrize(
    "field", ["restaurant_commission_rate", "payment_processing_rate"]
)
def test_rate_bounds(base, field):
    for value in (0, 1):
        assert getattr(replace(base, **{field: value}), field) == value
    with pytest.raises(ValueError, match=field):
        replace(base, **{field: 1.01})


@pytest.mark.parametrize("value", [0.5, 1.0])
def test_integer_order_count(base, value):
    with pytest.raises(ValueError, match="monthly_orders"):
        replace(base, monthly_orders=value)
