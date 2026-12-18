import csv
import json
from zipfile import ZipFile
from xml.etree import ElementTree as ET

import pytest
from openpyxl import load_workbook
from openpyxl.formula import Tokenizer
from openpyxl.utils.cell import range_boundaries

from src.scenarios import run_scenarios
from src.sensitivity import sensitivity
from src.unit_economics import ROOT
from src.workbook import SHEETS, DRIVERS, METRICS, build_workbook


@pytest.fixture(scope="module")
def books(tmp_path_factory):
    path = build_workbook(tmp_path_factory.mktemp("workbook") / "model.xlsx")
    return path, load_workbook(path), load_workbook(path, data_only=True)


def test_structure_and_integrity(books):
    path, wb, _ = books
    assert wb.sheetnames == list(SHEETS)
    assert wb.calculation.calcMode in (None, "auto") and wb.calculation.fullCalcOnLoad
    with ZipFile(path) as package:
        assert package.testzip() is None
        assert not any("externalLinks" in name for name in package.namelist())
        charts = [
            n
            for n in package.namelist()
            if n.startswith("xl/charts/chart") and n.endswith(".xml")
        ]
        assert len(charts) == 3
        ns = {"c": "http://schemas.openxmlformats.org/drawingml/2006/chart"}
        for name in charts:
            xml = ET.fromstring(package.read(name))
            series = xml.findall(".//c:ser", ns)
            assert series
            for s in series:
                for ref in s.findall(".//c:f", ns):
                    sheet, address = ref.text.split("!")
                    for row in wb[sheet.replace("'", "")][address.replace("$", "")]:
                        assert all(cell.value is not None for cell in row)
    assert [len(wb[n]._charts) for n in ["Dashboard", "Scenarios"]] == [2, 1]


def test_formula_references_and_caches(books):
    _, wb, cached = books
    for sh in wb:
        for row in sh:
            for cell in row:
                if cell.data_type != "f":
                    continue
                value = cached[sh.title][cell.coordinate]
                assert value.value is not None and value.data_type != "e"
                for t in Tokenizer(cell.value).items:
                    if t.subtype != "RANGE":
                        continue
                    target, _, address = t.value.rpartition("!")
                    other = wb[target.strip("'")] if target else sh
                    c1, r1, c2, r2 = range_boundaries(address)
                    assert all(
                        other.cell(r, c).value is not None
                        for r in range(r1, r2 + 1)
                        for c in range(c1, c2 + 1)
                    )


def test_input_rules_and_scenarios(books):
    _, wb, cached = books
    cases = run_scenarios()
    inputs = wb["Inputs"]
    for row, (key, label, unit, desc) in enumerate(DRIVERS, 5):
        (rule,) = [v for v in inputs.data_validations.dataValidation if f"B{row}" in v]
        assert rule.type == ("whole" if key == "monthly_orders" else "decimal")
        assert rule.formula1 == "0" and rule.showErrorMessage
        if unit == "%":
            assert rule.operator in (None, "between") and rule.formula2 == "1"
        for col, case in zip("BCD", cases.values(), strict=True):
            assert wb["Scenarios"][f"{col}{row}"].data_type == "f"
            assert cached["Scenarios"][f"{col}{row}"].value == pytest.approx(
                float(getattr(case.assumptions, key))
            )
        assert wb["Scenarios"][f"B{row}"].value == f"=Inputs!B{row}"
    assert len(wb["Scenarios"].data_validations.dataValidation) == 8
    for row, (key, label, unit, expr) in enumerate(METRICS, 16):
        for col, case in zip("BCD", cases.values(), strict=True):
            assert expr.format(c=col) in wb["Scenarios"][f"{col}{row}"].value
            assert cached["Scenarios"][f"{col}{row}"].value == pytest.approx(
                float(getattr(case.results, key))
            )


def test_sensitivity_dashboard_and_pnl(books):
    _, wb, cached = books
    base = run_scenarios()["base"]
    for i, row in enumerate(sensitivity(base.assumptions)):
        for j, cell in enumerate(row, 2):
            for start, value in [
                (6, cell.contribution_per_order),
                (16, cell.monthly_operating_profit),
            ]:
                assert wb["Sensitivity"].cell(start + i, j).data_type == "f"
                assert cached["Sensitivity"].cell(start + i, j).value == pytest.approx(
                    float(value)
                )
    assert len(wb["Sensitivity"].conditional_formatting) >= 2
    for addr, key in [
        ("B5", "monthly_gmv"),
        ("B6", "monthly_revenue"),
        ("D5", "contribution_per_order"),
        ("D6", "contribution_margin_pct"),
        ("B10", "monthly_operating_profit"),
        ("B11", "operating_margin_pct"),
        ("D10", "break_even_orders"),
        ("D11", "maximum_break_even_promotion"),
    ]:
        assert wb["Dashboard"][addr].value.startswith("='P&L'!")
        assert cached["Dashboard"][addr].value == pytest.approx(
            float(getattr(base.results, key))
        )
    for row in range(5, 19):
        assert all(wb["P&L"][f"{col}{row}"].data_type == "f" for col in "BC")


def test_benchmark_rows(books):
    _, wb, _ = books
    with (ROOT / "benchmarks" / "public_financials.csv").open(
        encoding="utf-8"
    ) as stream:
        rows = list(csv.DictReader(stream))
    sh = wb["Benchmarks"]
    assert sh.max_row == 4 + len(rows)
    for i, entry in enumerate(rows, 5):
        assert sh[f"H{i}"].hyperlink.target == entry["source_url"]
        assert sh[f"D{i}"].value == float(entry["value"])


def test_zero_volume_workbook(tmp_path):
    config = json.loads((ROOT / "config" / "assumptions.json").read_text())
    config["base"]["monthly_orders"] = 0
    config["scenario_adjustments"]["downside"]["monthly_orders"] = 0
    path = tmp_path / "inputs.json"
    path.write_text(json.dumps(config))
    wb = load_workbook(build_workbook(tmp_path / "zero.xlsx", path), data_only=True)
    assert wb["Dashboard"]["B10"].value == -500000
    assert wb["Dashboard"]["B11"].value == "n.a."
    assert wb["Dashboard"]["D11"].value == "n.a."
    assert wb["P&L"]["B16"].value == "n.a."
    assert wb["Sensitivity"]["D18"].value == -500000
