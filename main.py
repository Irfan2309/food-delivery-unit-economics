"""Rebuild all analytical deliverables offline from the committed inputs."""

from src.report import write_report
from src.scenarios import run_scenarios, write_scenarios
from src.sensitivity import save_figures, sensitivity, write_matrix
from src.unit_economics import ROOT, write_base_metrics
from src.workbook import build_workbook


def main() -> None:
    output = ROOT / "outputs"
    reports = ROOT / "reports"
    cases = run_scenarios()
    base = cases["base"]
    matrix = sensitivity(base.assumptions)
    write_base_metrics(base.results, output / "base_metrics.json")
    write_scenarios(cases, output / "scenarios.json")
    write_matrix(matrix, output / "sensitivity.csv")
    save_figures(matrix, base.assumptions, reports / "figures")
    write_report(cases, matrix, reports)
    print(build_workbook())
    print(reports / "executive_summary.md")


if __name__ == "__main__":
    main()
