"""Generate the interactive, hypothetical monthly marketplace operating model."""

import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name

from .scenarios import run_scenarios
from .sensitivity import COSTS, RATES, sensitivity
from .unit_economics import ROOT

SHEETS = ("Dashboard", "Inputs", "P&L", "Scenarios", "Sensitivity", "Benchmarks")
DRIVERS = (
    (
        "average_order_value_aed",
        "Average food basket",
        "AED/order",
        "Food only, excluding delivery fee and tax.",
    ),
    (
        "restaurant_commission_rate",
        "Restaurant commission",
        "%",
        "Share of the food basket retained by the platform.",
    ),
    (
        "customer_delivery_fee_aed",
        "Customer delivery fee",
        "AED/order",
        "Delivery fee retained per completed order.",
    ),
    (
        "delivery_cost_per_order_aed",
        "Delivery fulfillment",
        "AED/order",
        "Rider and fulfillment expense per completed order.",
    ),
    (
        "platform_promotion_per_order_aed",
        "Platform-funded promotion",
        "AED/order",
        "Subsidy funded by the marketplace.",
    ),
    (
        "payment_processing_rate",
        "Payment processing rate",
        "%",
        "Simplified charge applied to food basket value.",
    ),
    (
        "other_variable_cost_per_order_aed",
        "Other variable costs",
        "AED/order",
        "Other expenses incurred per completed order.",
    ),
    (
        "monthly_orders",
        "Completed orders",
        "orders/month",
        "Completed deliveries during one illustrative month.",
    ),
    (
        "monthly_fixed_costs_aed",
        "Fixed operating costs",
        "AED/month",
        "Operating expenses independent of order volume.",
    ),
)
# Formatting units also select the display precision in the operating schedules.
FORMATS = {
    "AED/order": "#,##0.000;[Red](#,##0.000);0.000",
    "AED/month": "#,##0;[Red](#,##0);0",
    "%": "0.00%;[Red](0.00%);0.00%",
    "orders/month": "#,##0",
}
METRICS = (
    ("monthly_gmv", "Monthly GMV", "AED/month", "{c}5*{c}12"),
    (
        "commission_revenue_per_order",
        "Commission revenue per order",
        "AED/order",
        "{c}5*{c}6",
    ),
    ("revenue_per_order", "Platform revenue per order", "AED/order", "{c}17+{c}7"),
    (
        "payment_cost_per_order",
        "Payment processing per order",
        "AED/order",
        "{c}5*{c}10",
    ),
    (
        "variable_cost_per_order",
        "Variable costs per order",
        "AED/order",
        "{c}8+{c}9+{c}19+{c}11",
    ),
    ("contribution_per_order", "Contribution per order", "AED/order", "{c}18-{c}20"),
    (
        "contribution_margin_pct",
        "Contribution margin",
        "%",
        'IFERROR({c}21/{c}18,"n.a.")',
    ),
    ("monthly_revenue", "Monthly platform revenue", "AED/month", "{c}18*{c}12"),
    ("monthly_variable_costs", "Monthly variable costs", "AED/month", "{c}20*{c}12"),
    ("monthly_contribution", "Monthly contribution", "AED/month", "{c}21*{c}12"),
    ("monthly_fixed_costs", "Monthly fixed costs", "AED/month", "{c}13"),
    (
        "monthly_operating_profit",
        "Monthly operating profit",
        "AED/month",
        "{c}25-{c}26",
    ),
    ("operating_margin_pct", "Operating margin", "%", 'IFERROR({c}27/{c}23,"n.a.")'),
    (
        "break_even_orders",
        "Break-even orders",
        "orders/month",
        'IF({c}13=0,0,IF({c}21<=0,"Not achievable",ROUNDUP({c}13/{c}21,0)))',
    ),
    (
        "maximum_break_even_promotion",
        "Maximum break-even promotion",
        "AED/order",
        'IFERROR({c}18-({c}20-{c}9)-{c}13/{c}12,"n.a.")',
    ),
    (
        "required_commission_rate",
        "Required break-even commission",
        "%",
        'IFERROR(({c}20+{c}13/{c}12-{c}7)/{c}5,"n.a.")',
    ),
    ("revenue_to_gmv_ratio", "Revenue / GMV", "%", 'IFERROR({c}23/{c}16,"n.a.")'),
)


def formula(sheet, address, expression, fmt, cached):
    value = (
        "n.a."
        if cached is None
        else float(cached)
        if isinstance(cached, Decimal)
        else cached
    )
    sheet.write_formula(address, "=" + expression, fmt, value)


def build_workbook(
    path: Path = ROOT / "outputs" / "unit_economics.xlsx",
    config: Path = ROOT / "config" / "assumptions.json",
) -> Path:
    cases = run_scenarios(config)
    base = cases["base"].assumptions
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as tmp:
        pending = Path(tmp.name)
    try:
        with xlsxwriter.Workbook(pending) as book:
            # Preserve the original demo's document timestamp for reproducible exports.
            book.set_properties({"created": datetime(2026, 12, 18, 21, 2, 8)})
            book.set_calc_mode("auto")
            sheets = {name: book.add_worksheet(name) for name in SHEETS}
            dash, inputs, pnl, sc, sens, bench = sheets.values()
            header = book.add_format(
                {
                    "bold": True,
                    "font_color": "white",
                    "bg_color": "#20485A",
                    "valign": "vcenter",
                }
            )
            title = book.add_format(
                {"font_size": 19, "bold": True, "font_color": "#174357"}
            )
            note = book.add_format({"font_color": "#426172", "font_size": 10})
            wrapped = book.add_format({"text_wrap": True, "valign": "top"})
            numeric = {
                u: book.add_format({"num_format": f}) for u, f in FORMATS.items()
            }
            editable = {
                u: book.add_format(
                    {"num_format": f, "font_color": "#1555A2", "bg_color": "#EDF5FD"}
                )
                for u, f in FORMATS.items()
            }
            warning = book.add_format({"bg_color": "#FBE1DC", "font_color": "#982D21"})
            for sh, heading, sub in zip(
                sheets.values(),
                (
                    "Marketplace economics",
                    "Operating assumptions",
                    "Operating P&L",
                    "Commercial scenarios",
                    "Commission and fulfillment",
                    "Public financial benchmarks",
                ),
                (
                    "Illustrative monthly performance  |  AED",
                    "Blue cells are editable  |  All drivers are hypothetical",
                    "Simplified illustrative operating model  |  One month, excluding VAT and other taxes",
                    "Additive changes to the base drivers  |  Blue cells are editable",
                    "Fixed commission and delivery cost axes  |  Other drivers follow Inputs",
                    "Issuer disclosures in original currencies and units  |  Source links open the original documents",
                ),
                strict=True,
            ):
                sh.hide_gridlines(2)
                sh.write("A1", heading, title)
                sh.set_row(0, 31)
                sh.write("A2", sub, note)
                sh.set_tab_color("#16786B" if sh is dash else "#45657A")
                sh.set_zoom(85)
                if sh is not dash:
                    sh.freeze_panes(4, 1)
            inputs.set_column("A:A", 31)
            inputs.set_column("B:C", 16)
            inputs.set_column("D:D", 56)
            inputs.set_column("E:F", 22)
            inputs.write_row(
                "A4",
                ["Driver", "Value", "Unit", "Definition", "Allowed range", "Status"],
                header,
            )
            sc.set_column("A:A", 34)
            sc.set_column("B:G", 20)
            sc.write_row(
                "A4",
                [
                    "Driver",
                    "Base",
                    "Upside",
                    "Downside",
                    "Upside change",
                    "Downside change",
                    "Unit",
                ],
                header,
            )
            for row, (key, label, unit, description) in enumerate(DRIVERS, 5):
                value = getattr(base, key)
                inputs.write_row(
                    f"A{row}",
                    [
                        label,
                        float(value),
                        unit,
                        description,
                        "0% to 100%"
                        if unit == "%"
                        else "Whole number ≥ 0"
                        if unit == "orders/month"
                        else "Amount ≥ 0",
                        "Hypothetical",
                    ],
                )
                inputs.write_number(f"B{row}", float(value), editable[unit])
                rule = {
                    "validate": "integer" if unit == "orders/month" else "decimal",
                    "criteria": ">=",
                    "value": 0,
                    "ignore_blank": False,
                    "error_message": "Enter a value within the displayed range.",
                }
                if unit == "%":
                    rule.update(criteria="between", minimum=0, maximum=1)
                inputs.data_validation(f"B{row}", rule)
                sc.write(f"A{row}", label)
                sc.write(f"G{row}", unit)
                formula(sc, f"B{row}", f"Inputs!B{row}", numeric[unit], value)
                for col, adjust, name in [("C", "E", "upside"), ("D", "F", "downside")]:
                    other = getattr(cases[name].assumptions, key)
                    exp = f"$B{row}"
                    if row in (5, 8, 9, 12):
                        sc.write_number(
                            f"{adjust}{row}", float(other - value), editable[unit]
                        )
                        sc.data_validation(
                            f"{adjust}{row}",
                            {
                                "validate": "integer" if row == 12 else "decimal",
                                "criteria": ">=",
                                "value": f"=-$B{row}",
                                "ignore_blank": False,
                            },
                        )
                        exp += f"+{adjust}{row}"
                    formula(sc, f"{col}{row}", exp, numeric[unit], other)
            sc.write("A14", "Driver check")
            for col in "BCD":
                formula(
                    sc,
                    f"{col}14",
                    f'IF(AND(COUNT({col}5:{col}13)=9,MIN({col}5:{col}13)>=0,{col}6<=1,{col}10<=1,INT({col}12)={col}12),"Valid","Check inputs")',
                    None,
                    "Valid",
                )
            sc.write_row(
                "A15",
                ["Operating metrics", "Base", "Upside", "Downside", "Unit"],
                header,
            )
            for row, (key, label, unit, expr) in enumerate(METRICS, 16):
                sc.write(f"A{row}", label)
                sc.write(f"E{row}", unit)
                for col, (name, case) in zip("BCD", cases.items(), strict=True):
                    expression = expr.format(c=col)
                    formula(
                        sc,
                        f"{col}{row}",
                        f'IF({col}$14="Valid",{expression},"Check inputs")',
                        numeric[unit],
                        getattr(case.results, key),
                    )
            sc.write(
                "A34",
                "A negative promotion ceiling means zero promotions still leave a loss. A commission above 100% is infeasible.",
                note,
            )
            sc.write(
                "A35",
                "A negative required commission means delivery fees already cover costs at zero commission.",
                note,
            )
            for col in "BCD":
                for row in (30, 31):
                    sc.conditional_format(
                        f"{col}{row}",
                        {
                            "type": "formula",
                            "criteria": f"=AND(ISNUMBER({col}{row}),OR({col}{row}<0,AND(ROW()=31,{col}{row}>1)))",
                            "format": warning,
                        },
                    )
            _profit_chart(book, sc, "A36")
            _pnl(pnl, base, cases["base"].results, numeric, header)
            _sensitivity(sens, base, numeric, header, book)
            _dashboard(dash, cases["base"].results, book, numeric, header, note)
            _benchmarks(bench, header, wrapped)
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
    return path


def _pnl(sheet, a, r, numeric, header):
    sheet.set_column("A:A", 33)
    sheet.set_column("B:D", 21)
    sheet.write_row("A4", ["Line item", "Per order (AED)", "Monthly (AED)"], header)
    lines = [
        ("Food basket / GMV", "Inputs!B5", a.average_order_value_aed),
        ("Commission revenue", "Scenarios!B17", r.commission_revenue_per_order),
        ("Customer delivery fees", "Inputs!B7", a.customer_delivery_fee_aed),
        ("Platform revenue", "B6+B7", r.revenue_per_order),
        ("Delivery fulfillment", "Inputs!B8", a.delivery_cost_per_order_aed),
        ("Platform-funded promotions", "Inputs!B9", a.platform_promotion_per_order_aed),
        ("Payment processing", "Scenarios!B19", r.payment_cost_per_order),
        ("Other variable costs", "Inputs!B11", a.other_variable_cost_per_order_aed),
        ("Total variable costs", "SUM(B9:B12)", r.variable_cost_per_order),
        ("Contribution", "B8-B13", r.contribution_per_order),
        ("Contribution margin", 'IFERROR(B14/B8,"n.a.")', r.contribution_margin_pct),
        (
            "Fixed operating costs",
            'IFERROR(C16/Inputs!B12,"n.a.")',
            a.monthly_fixed_costs_aed / a.monthly_orders if a.monthly_orders else None,
        ),
        (
            "Operating profit",
            'IFERROR(C17/Inputs!B12,"n.a.")',
            r.monthly_operating_profit / a.monthly_orders if a.monthly_orders else None,
        ),
        ("Operating margin", 'IFERROR(B17/B8,"n.a.")', r.operating_margin_pct),
    ]
    for row, (label, expr, value) in enumerate(lines, 5):
        rate = row in (15, 18)
        sheet.write(f"A{row}", label)
        formula(sheet, f"B{row}", expr, numeric["%" if rate else "AED/order"], value)
        if row == 15:
            monthly = (
                'IFERROR(C14/C8,"n.a.")',
                r.contribution_margin_pct if a.monthly_orders else None,
            )
        elif row == 16:
            monthly = ("Inputs!B13", a.monthly_fixed_costs_aed)
        elif row == 17:
            monthly = ("C14-C16", r.monthly_operating_profit)
        elif row == 18:
            monthly = ('IFERROR(C17/C8,"n.a.")', r.operating_margin_pct)
        else:
            monthly = (f"B{row}*Inputs!$B$12", value * a.monthly_orders)
        formula(
            sheet,
            f"C{row}",
            monthly[0],
            numeric["%" if rate else "AED/month"],
            monthly[1],
        )
    sheet.write_row("A20", ["Break-even analysis", "Threshold", "Unit"], header)
    for row, (key, label, unit, _) in enumerate(METRICS[13:], 21):
        sheet.write(f"A{row}", label)
        formula(
            sheet, f"B{row}", f"Scenarios!B{row + 8}", numeric[unit], getattr(r, key)
        )
        sheet.write(f"C{row}", unit)
    sheet.write(
        "A26",
        "Costs are shown as positive expenses. A negative promotion ceiling means removing promotions cannot cover fixed costs.",
    )


def _sensitivity(sheet, base, numeric, header, book):
    sheet.set_column("A:A", 19)
    sheet.set_column("B:F", 17)
    grid = sensitivity(base)
    outline = book.add_format({"border": 2, "border_color": "#154B6D"})
    for top, metric, unit, title in [
        (5, "contribution_per_order", "AED/order", "Contribution per order (AED)"),
        (15, "monthly_operating_profit", "AED/month", "Monthly operating profit (AED)"),
    ]:
        sheet.write(f"A{top - 1}", title)
        sheet.write(f"A{top}", "Delivery AED/order", header)
        for j, rate in enumerate(RATES, 1):
            sheet.write_number(top - 1, j, float(rate), numeric["%"])
        for i, cost in enumerate(COSTS, 1):
            row = top + i
            sheet.write_number(f"A{row}", cost)
            for j, cell in enumerate(grid[i - 1], 1):
                c = xl_col_to_name(j)
                exp = (
                    f"Inputs!$B$5*{c}${top}+Inputs!$B$7-$A{row}-Inputs!$B$9-Inputs!$B$5*Inputs!$B$10-Inputs!$B$11"
                    if top == 5
                    else f"{c}{row - 10}*Inputs!$B$12-Inputs!$B$13"
                )
                formula(sheet, f"{c}{row}", exp, numeric[unit], getattr(cell, metric))
        region = f"B{top + 1}:F{top + 5}"
        sheet.conditional_format(
            region,
            {
                "type": "formula",
                "criteria": f"=AND(B${top}=$B$23,$A{top + 1}=$B$24)",
                "format": outline,
            },
        )
        sheet.conditional_format(
            region,
            {
                "type": "3_color_scale",
                "min_color": "#E89F90",
                "mid_type": "num",
                "mid_value": 0,
                "mid_color": "#FFFFFF",
                "max_color": "#73B8A9",
            },
        )
    for row, label, expr, value, unit in [
        (23, "Base commission", "Inputs!B6", base.restaurant_commission_rate, "%"),
        (
            24,
            "Base delivery cost",
            "Inputs!B8",
            base.delivery_cost_per_order_aed,
            "AED/order",
        ),
    ]:
        sheet.write(f"A{row}", label)
        formula(sheet, f"B{row}", expr, numeric[unit], value)
    sheet.write(
        "A26",
        "The outline follows the selected inputs. Red indicates a loss; monthly break-even is zero operating profit.",
    )


def _profit_chart(book, sheet, anchor):
    chart = book.add_chart({"type": "column"})
    chart.add_series(
        {
            "name": "Operating profit",
            "categories": "=Scenarios!$B$15:$D$15",
            "values": "=Scenarios!$B$27:$D$27",
            "fill": {"color": "#16796E"},
            "invert_if_negative": True,
            "invert_if_negative_color": "#BD6957",
            "border": {"none": True},
        }
    )
    chart.set_title({"name": "Scenario operating profit"})
    chart.set_y_axis({"name": "AED / month", "num_format": "#,##0"})
    chart.set_x_axis({"label_position": "low"})
    chart.set_legend({"none": True})
    chart.set_size({"width": 460, "height": 285})
    sheet.insert_chart(anchor, chart)


def _dashboard(sheet, r, book, numeric, header, note):
    sheet.set_column("A:D", 23)
    sheet.set_column("E:H", 14)
    sheet.write_row(
        "A4",
        ["Monthly scale", "AED / month", "Order economics", "AED / order or %"],
        header,
    )
    sheet.write_row(
        "A9",
        ["Operating outcome", "AED / month or %", "Break-even", "Orders or AED/order"],
        header,
    )
    for row, col, label, ref, key, unit in [
        (5, "A", "GMV", "C5", "monthly_gmv", "AED/month"),
        (6, "A", "Platform revenue", "C8", "monthly_revenue", "AED/month"),
        (
            5,
            "C",
            "Contribution per order",
            "B14",
            "contribution_per_order",
            "AED/order",
        ),
        (6, "C", "Contribution margin", "B15", "contribution_margin_pct", "%"),
        (10, "A", "Operating profit", "C17", "monthly_operating_profit", "AED/month"),
        (11, "A", "Operating margin", "C18", "operating_margin_pct", "%"),
        (10, "C", "Break-even orders", "B21", "break_even_orders", "orders/month"),
        (
            11,
            "C",
            "Promotion ceiling",
            "B22",
            "maximum_break_even_promotion",
            "AED/order",
        ),
    ]:
        sheet.write(f"{col}{row}", label)
        formula(
            sheet,
            ("B" if col == "A" else "D") + str(row),
            f"'P&L'!{ref}",
            numeric[unit],
            getattr(r, key),
        )
    sheet.write(
        "A13",
        "Edit blue cells on Inputs or Scenarios. Benchmarks preserve reported currencies and do not set the model drivers.",
        note,
    )
    sheet.write(
        "A14",
        "Monthly costs are shown as positive expenses. Break-even assumes constant revenue and variable cost per order.",
        note,
    )
    sheet.write_row("A33", ["Monthly breakdown", "AED / month"], header)
    for row, (label, ref, key) in enumerate(
        [
            ("Revenue", "C8", "monthly_revenue"),
            ("Variable costs", "C13", "monthly_variable_costs"),
            ("Contribution", "C14", "monthly_contribution"),
            ("Fixed costs", "C16", "monthly_fixed_costs"),
            ("Operating profit", "C17", "monthly_operating_profit"),
        ],
        34,
    ):
        sheet.write(f"A{row}", label)
        formula(sheet, f"B{row}", f"'P&L'!{ref}", numeric["AED/month"], getattr(r, key))
    chart = book.add_chart({"type": "bar"})
    chart.add_series(
        {
            "categories": "=Dashboard!$A$34:$A$38",
            "values": "=Dashboard!$B$34:$B$38",
            "fill": {"color": "#416779"},
            "border": {"none": True},
        }
    )
    chart.set_title({"name": "Monthly P&L breakdown"})
    chart.set_legend({"none": True})
    chart.set_y_axis({"label_position": "low", "reverse": True})
    chart.set_x_axis({"name": "AED / month", "num_format": "#,##0"})
    chart.set_size({"width": 460, "height": 285})
    sheet.insert_chart("A16", chart)
    _profit_chart(book, sheet, "D16")


def _benchmarks(sheet, header, wrapped):
    columns = [
        "company",
        "reporting_period",
        "metric",
        "value",
        "currency",
        "unit",
        "metric_definition",
        "source_url",
        "notes",
        "source_location",
        "retrieved_date",
    ]
    widths = [22, 16, 32, 16, 12, 12, 64, 30, 53, 40, 18]
    for col, width in enumerate(widths):
        sheet.set_column(col, col, width)
    sheet.write_row(
        "A4",
        [
            "Company",
            "Period",
            "Metric",
            "Reported value",
            "Currency",
            "Unit",
            "Definition",
            "Source document",
            "Notes",
            "Location",
            "Retrieved",
        ],
        header,
    )
    with (ROOT / "benchmarks" / "public_financials.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        for row, entry in enumerate(csv.DictReader(stream), 4):
            sheet.set_row(row, 56)
            for col, key in enumerate(columns):
                if key == "value":
                    sheet.write_number(row, col, float(entry[key]))
                elif key == "source_url":
                    sheet.write_url(
                        row, col, entry[key], string=entry["source_document"]
                    )
                else:
                    sheet.write_string(row, col, entry[key], wrapped)
    sheet.autofilter(3, 0, row, len(columns) - 1)


if __name__ == "__main__":
    print(build_workbook())
