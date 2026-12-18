"""Conditional monthly scenarios with additive changes to the hypothetical base."""

import json
from dataclasses import asdict, dataclass, fields, replace
from decimal import Decimal
from pathlib import Path

from .unit_economics import ROOT, Assumptions, Results, calculate


@dataclass(frozen=True)
class Difference:
    """Signed change in original units and as a fraction of the base magnitude."""

    absolute: Decimal | None
    relative: Decimal | None


def differences(base: Results, result: Results) -> dict[str, Difference]:
    changes = {}
    for field in fields(base):
        if field.name == "threshold_notes":
            continue
        before, after = getattr(base, field.name), getattr(result, field.name)
        absolute = relative = None
        if isinstance(before, (int, Decimal)) and isinstance(after, (int, Decimal)):
            absolute = Decimal(after) - before
            if before and before * after >= 0:
                relative = absolute / abs(before)
        changes[field.name] = Difference(absolute, relative)
    return changes


@dataclass(frozen=True)
class Scenario:
    """Evaluated drivers, model results and metric differences from base."""

    assumptions: Assumptions
    results: Results
    differences: dict[str, Difference]


def run_scenarios(
    path: Path = ROOT / "config" / "assumptions.json",
) -> dict[str, Scenario]:
    config = json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)
    base = Assumptions(**config["base"])
    baseline = calculate(base)
    cases = {"base": Scenario(base, baseline, differences(baseline, baseline))}
    drivers = {
        "average_order_value_aed",
        "monthly_orders",
        "delivery_cost_per_order_aed",
        "platform_promotion_per_order_aed",
    }
    for name in ("upside", "downside"):
        adjustments = config["scenario_adjustments"][name]
        if adjustments.keys() != drivers:
            raise ValueError(f"{name} must specify the four scenario adjustments")
        values = {}
        for key, delta in adjustments.items():
            if type(delta) not in (int, Decimal) or not Decimal(delta).is_finite():
                raise ValueError(f"{key} adjustment must be finite and numeric")
            values[key] = getattr(base, key) + delta
        assumptions = replace(base, **values)
        result = calculate(assumptions)
        cases[name] = Scenario(assumptions, result, differences(baseline, result))
    return cases


def write_scenarios(scenarios: dict[str, Scenario], output: Path) -> None:
    output.parent.mkdir(exist_ok=True)
    output.write_text(
        json.dumps({k: asdict(v) for k, v in scenarios.items()}, default=str, indent=2)
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    scenarios = run_scenarios()
    write_scenarios(scenarios, ROOT / "outputs" / "scenarios.json")
    for name, case in scenarios.items():
        print(
            f"{name}: {case.results.monthly_operating_profit:,.2f} AED monthly operating profit"
        )
