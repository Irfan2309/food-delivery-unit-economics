"""Check that a fresh offline build reconciles across published artifacts."""

import csv
import json
import shutil
import subprocess
import sys
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from src.unit_economics import ROOT


def test_offline_portfolio_build(tmp_path):
    for name in ("src", "benchmarks", "config"):
        shutil.copytree(
            ROOT / name, tmp_path / name, ignore=shutil.ignore_patterns("__pycache__")
        )
    shutil.copy2(ROOT / "main.py", tmp_path / "main.py")
    subprocess.run([sys.executable, "main.py"], cwd=tmp_path, check=True, timeout=60)
    outputs = tmp_path / "outputs"
    reports = tmp_path / "reports"
    wb = load_workbook(outputs / "unit_economics.xlsx", data_only=True)
    scenarios = json.loads((outputs / "scenarios.json").read_text())
    base = json.loads((outputs / "base_metrics.json").read_text())
    assert base == scenarios["base"]["results"]
    text = (reports / "executive_summary.md").read_text(encoding="utf-8")
    for col, name in zip("BCD", ("base", "upside", "downside"), strict=True):
        result = scenarios[name]["results"]
        profit = Decimal(result["monthly_operating_profit"])
        assert wb["Scenarios"][col + "27"].value == float(profit)
        row = next(
            line for line in text.splitlines() if line.startswith(f"| {name.title()} |")
        )
        values = [
            x.strip().replace(",", "").replace("−", "-")
            for x in row.strip("|").split("|")
        ]
        assert Decimal(values[1]) == scenarios[name]["assumptions"]["monthly_orders"]
        assert Decimal(values[2]) == Decimal(result["contribution_per_order"])
        assert values[3] == format(Decimal(result["contribution_margin_pct"]), ".2%")
        assert Decimal(values[4]) == profit
        assert int(values[5]) == result["break_even_orders"]
    with (outputs / "sensitivity.csv").open() as stream:
        cells = list(csv.DictReader(stream))
    assert len(cells) == 25
    for i, cell in enumerate(cells):
        for offset, metric in [
            (6, "contribution_per_order"),
            (16, "monthly_operating_profit"),
        ]:
            value = wb["Sensitivity"].cell(offset + i // 5, 2 + i % 5).value
            assert value == pytest.approx(float(cell[metric]))
    for filename in (
        "contribution_per_order.png",
        "monthly_operating_profit.png",
        "scenario_profit.png",
    ):
        assert (reports / "figures" / filename).read_bytes().startswith(b"\x89PNG")
