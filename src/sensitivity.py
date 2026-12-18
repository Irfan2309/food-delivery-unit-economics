"""Commission and delivery cost sensitivity at constant completed-order volume."""

import csv
from dataclasses import dataclass, fields, replace, astuple
from decimal import Decimal
from pathlib import Path

from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from .unit_economics import ROOT, Assumptions, calculate, load_base

RATES = tuple(Decimal(i) / 100 for i in (15, 20, 25, 30, 35))
COSTS = (8, 10, 12, 14, 16)


@dataclass(frozen=True)
class Cell:
    """One axis intersection with the two modeled outcomes in AED."""

    delivery_cost: int
    commission_rate: Decimal
    contribution_per_order: Decimal
    monthly_operating_profit: Decimal


def sensitivity(base: Assumptions) -> list[list[Cell]]:
    matrix = []
    for cost in COSTS:
        row = []
        for rate in RATES:
            result = calculate(
                replace(
                    base,
                    delivery_cost_per_order_aed=cost,
                    restaurant_commission_rate=rate,
                )
            )
            row.append(
                Cell(
                    cost,
                    rate,
                    result.contribution_per_order,
                    result.monthly_operating_profit,
                )
            )
        matrix.append(row)
    return matrix


def save_figures(matrix: list[list[Cell]], base: Assumptions, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    colors = LinearSegmentedColormap.from_list(
        "profit", ["#b94935", "#faf7ef", "#278474"]
    )
    for metric, title, unit, fmt in (
        (
            "contribution_per_order",
            "Contribution per completed order",
            "AED / order",
            ",.3f",
        ),
        ("monthly_operating_profit", "Monthly operating profit", "AED / month", ",.0f"),
    ):
        values = [[float(getattr(cell, metric)) for cell in row] for row in matrix]
        limit = max(abs(x) for row in values for x in row) or 1
        fig = Figure(figsize=(8.8, 5.7), layout="constrained")
        ax = fig.subplots()
        image = ax.imshow(
            values, cmap=colors, norm=Normalize(-limit, limit), aspect="auto"
        )
        ax.set_xticks(range(len(RATES)), [f"{r:.0%}" for r in RATES])
        ax.set_yticks(range(len(COSTS)), [str(c) for c in COSTS])
        ax.set(xlabel="Restaurant commission", ylabel="Delivery cost (AED / order)")
        ax.set_title(title, loc="left", fontsize=18, weight="bold", pad=14)
        fig.suptitle(
            f"Hypothetical month  |  {base.monthly_orders:,} completed orders  |  AED {base.monthly_fixed_costs_aed:,} fixed costs",
            fontsize=10,
        )
        for i, row in enumerate(matrix):
            for j, cell in enumerate(row):
                value = getattr(cell, metric)
                ax.text(
                    j,
                    i,
                    format(value, fmt),
                    ha="center",
                    va="center",
                    color="white" if abs(float(value)) > limit * 0.78 else "#172b35",
                )
                if (
                    cell.delivery_cost == base.delivery_cost_per_order_aed
                    and cell.commission_rate == base.restaurant_commission_rate
                ):
                    ax.add_patch(
                        Rectangle(
                            (j - 0.49, i - 0.49),
                            0.98,
                            0.98,
                            fill=False,
                            lw=2,
                            color="#172b35",
                        )
                    )
        legend = fig.colorbar(image, ax=ax, shrink=0.82)
        legend.set_label(
            f"{unit}  |  zero = break-even"
            if metric == "monthly_operating_profit"
            else f"{unit}  |  zero = variable costs covered"
        )
        fig.savefig(directory / f"{metric}.png", dpi=150)


def write_matrix(matrix: list[list[Cell]], output: Path) -> None:
    output.parent.mkdir(exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow([field.name for field in fields(Cell)])
        writer.writerows(astuple(cell) for row in matrix for cell in row)


if __name__ == "__main__":
    base = load_base()
    matrix = sensitivity(base)
    write_matrix(matrix, ROOT / "outputs" / "sensitivity.csv")
    save_figures(matrix, base, ROOT / "reports" / "figures")
