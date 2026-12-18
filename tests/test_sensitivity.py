from dataclasses import replace
from decimal import Decimal as D

import pytest

from src.sensitivity import sensitivity
from src.unit_economics import load_base


@pytest.mark.parametrize(
    "orders,basket,fixed", [(100000, 65, 500000), (0, 0, 100), (321, 72, 0)]
)
def test_full_grid_against_independent_formula(orders, basket, fixed):
    a = replace(
        load_base(),
        monthly_orders=orders,
        average_order_value_aed=basket,
        monthly_fixed_costs_aed=fixed,
    )
    matrix = sensitivity(a)
    assert len(matrix) == 5
    for cost, row in zip([8, 10, 12, 14, 16], matrix, strict=True):
        for rate, cell in zip([15, 20, 25, 30, 35], row, strict=True):
            assert (cell.delivery_cost, cell.commission_rate) == (cost, D(rate) / 100)
            unit = D(basket) * (D(rate) / 100 - D(".025")) + 7 - cost - 4 - 1
            assert cell.contribution_per_order == unit
            assert cell.monthly_operating_profit == orders * unit - fixed


def test_base_intersection():
    cell = sensitivity(load_base())[2][2]
    assert cell.contribution_per_order == D("4.625")
    assert cell.monthly_operating_profit == -37500
