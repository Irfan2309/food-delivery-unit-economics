import json
from dataclasses import replace
from decimal import Decimal as D

import pytest

from src.scenarios import differences, run_scenarios
from src.unit_economics import ROOT, calculate, load_base


@pytest.mark.parametrize(
    "name,basket,orders,cost,promo,profit",
    [
        ("base", 65, 100000, 12, 4, -37500),
        ("upside", 70, 110000, 11, 3, 352500),
        ("downside", 60, 90000, 13, 5, -365000),
    ],
)
def test_scenario_reconciliation(name, basket, orders, cost, promo, profit):
    base = load_base()
    case = run_scenarios()[name]
    a = replace(
        base,
        average_order_value_aed=basket,
        monthly_orders=orders,
        delivery_cost_per_order_aed=cost,
        platform_promotion_per_order_aed=promo,
    )
    assert case.assumptions == a
    assert case.results == calculate(a)
    assert case.results.monthly_operating_profit == profit
    r = case.results
    assert (
        calculate(
            replace(a, monthly_orders=r.break_even_orders)
        ).monthly_operating_profit
        >= 0
    )
    assert (
        calculate(
            replace(a, monthly_orders=r.break_even_orders - 1)
        ).monthly_operating_profit
        < 0
    )
    for field, threshold in [
        ("platform_promotion_per_order_aed", r.maximum_break_even_promotion),
        ("restaurant_commission_rate", r.required_commission_rate),
    ]:
        assert abs(
            calculate(replace(a, **{field: threshold})).monthly_operating_profit
        ) < D("1e-18")


@pytest.mark.parametrize(
    "field,value,metric,expected",
    [
        ("delivery_cost_per_order_aed", 13, "contribution_per_order", D("-1")),
        ("platform_promotion_per_order_aed", 5, "contribution_per_order", D("-1")),
        ("restaurant_commission_rate", D(".30"), "contribution_per_order", D("3.25")),
        ("monthly_orders", 100001, "monthly_contribution", D("4.625")),
    ],
)
def test_isolated_changes(field, value, metric, expected):
    a = load_base()
    assert (
        getattr(calculate(replace(a, **{field: value})), metric)
        - getattr(calculate(a), metric)
        == expected
    )


def test_comparison_conventions():
    cases = run_scenarios()
    assert cases["upside"].differences["monthly_operating_profit"].absolute == 390000
    assert cases["upside"].differences["monthly_operating_profit"].relative is None
    assert (
        cases["downside"].differences["monthly_operating_profit"].relative
        == D(-327500) / 37500
    )
    assert cases["upside"].differences["monthly_gmv"].relative == D(1200000) / 6500000
    r = cases["base"].results
    zero = calculate(replace(load_base(), monthly_orders=0))
    assert differences(zero, r)["monthly_revenue"].relative is None
    assert differences(zero, r)["required_commission_rate"].absolute is None
    impossible = calculate(replace(load_base(), delivery_cost_per_order_aed=100))
    assert differences(r, impossible)["break_even_orders"].absolute is None
    assert (
        impossible.maximum_break_even_promotion < 0
        and impossible.required_commission_rate > 1
    )


@pytest.mark.parametrize(
    "key,value",
    [
        ("monthly_orders", -100001),
        ("monthly_orders", 2.5),
        ("average_order_value_aed", -70),
        ("delivery_cost_per_order_aed", True),
        ("platform_promotion_per_order_aed", "-1"),
        ("typo", 1),
    ],
)
def test_invalid_scenario_adjustments(tmp_path, key, value):
    config = json.loads((ROOT / "config" / "assumptions.json").read_text())
    config["scenario_adjustments"]["upside"][key] = value
    path = tmp_path / "case.json"
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError):
        run_scenarios(path)


def test_adjustments_follow_edited_base(tmp_path):
    config = json.loads((ROOT / "config" / "assumptions.json").read_text())
    config["base"]["average_order_value_aed"] = 80
    path = tmp_path / "edited.json"
    path.write_text(json.dumps(config))
    cases = run_scenarios(path)
    assert [c.assumptions.average_order_value_aed for c in cases.values()] == [
        80,
        85,
        75,
    ]
