from dataclasses import replace

import pytest

from src.report import write_report
from src.scenarios import Scenario, run_scenarios
from src.sensitivity import sensitivity
from src.unit_economics import calculate


@pytest.mark.parametrize(
    "volume,delivery,expected",
    [
        (100000, 12, "AED 3.625 break-even ceiling"),
        (0, 12, "Set a completed-order volume"),
        (100000, 100, "Eliminating the subsidy alone"),
    ],
)
def test_report_threshold_language(tmp_path, volume, delivery, expected):
    cases = run_scenarios()
    a = replace(
        cases["base"].assumptions,
        monthly_orders=volume,
        delivery_cost_per_order_aed=delivery,
    )
    cases["base"] = Scenario(a, calculate(a), {})
    write_report(cases, sensitivity(a), tmp_path)
    report = (tmp_path / "executive_summary.md").read_text(encoding="utf-8")
    assert expected in report
    assert (
        (tmp_path / "figures" / "scenario_profit.png")
        .read_bytes()
        .startswith(b"\x89PNG")
    )
    if volume == 0 or delivery == 100:
        assert "outside the feasible range" in report
