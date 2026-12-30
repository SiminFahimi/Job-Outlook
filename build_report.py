"""Build the technical report: draw the figures, then print the HTML page to PDF.

    python build_report.py     # needs the database, the results of study_forecast.py, and Chrome

The text is in reports/job_outlook_report/report.html. Its numbers describe the state of
24 December 2026; the figures are drawn from the current results.
"""
import json
import subprocess
import sys
from pathlib import Path

# Let Python find our own package in the "src" folder.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt
import pandas as pd

from job_outlook import store
from job_outlook.ai import outlook
from job_outlook.paths import ROOT

FOLDER = ROOT / "reports" / "job_outlook_report"
PDF = FOLDER / "Simin_Fahimi_Job_Outlook_Technical_Report.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

INK, TEAL, BRASS, GREY, GRID = "#0e3541", "#2f7a8c", "#b8862b", "#8b979b", "#e3e8ea"
METHODS = {"no_change": ("No change", GREY, "s"), "half_of_recent_growth": ("Half-growth rule", BRASS, "^"),
           "model": ("Model", TEAL, "o")}
EXAMPLES = {"8332": "Truck drivers", "9111": "Cleaners", "2432": "Public relations professionals",
            "2221": "Professional nurses", "2341": "Primary school teachers", "4222": "Customer service clerks",
            "7411": "Electricians", "2643": "Translators and interpreters",
            "2512": "Software developers", "2411": "Accountants"}


def new_figure(columns: int, height: float):
    figure, axes = plt.subplots(1, columns, figsize=(6.7, height), layout="constrained", squeeze=False)
    for axis in axes[0]:
        axis.spines[["top", "right"]].set_visible(False)
        axis.grid(axis="y", color=GRID, linewidth=0.7)
        axis.set_axisbelow(True)
    return figure, axes[0]


def save(figure, name: str) -> None:
    figure.savefig(FOLDER / f"{name}.svg")
    plt.close(figure)


def draw_monthly_ads(counts: pd.DataFrame) -> None:
    figure, (axis,) = new_figure(1, 2.0)
    total = counts.sum(axis=1) / 1000
    axis.plot(total.index.to_timestamp(), total, color=TEAL, linewidth=1.6)
    axis.set(ylim=(0, None), ylabel="New ads (thousands)")
    save(figure, "monthly_ads")


def draw_errors(study: dict) -> None:
    figure, axes = new_figure(2, 2.4)
    for axis, months in zip(axes, (3, 6), strict=True):
        years = study[f"{months}_months"]["error_by_year"]
        for key, (label, color, marker) in METHODS.items():
            axis.plot(list(years), [row[key] for row in years.values()], color=color, marker=marker,
                      markersize=4.5, linewidth=1.6, label=label)
        axis.set(title=f"{months} months ahead", ylim=(0, 0.6), xlabel="Year of the forecast")
    axes[0].set_ylabel("Mean absolute error (log)")
    axes[1].legend(frameon=False)
    save(figure, "errors")


def draw_calibration(study: dict) -> None:
    figure, axes = new_figure(2, 2.5)
    for axis, months in zip(axes, (3, 6), strict=True):
        rows = study[f"{months}_months"]["chance_up_check"]
        axis.plot([0, 1], [0, 1], color=GREY, linestyle="--", linewidth=1, label="Perfect calibration")
        axis.plot([row["said"] for row in rows], [row["happened"] for row in rows], color=TEAL, marker="o",
                  markersize=5, linewidth=1.6, label="Model")
        axis.set(title=f"{months} months ahead", xlim=(0, 1), ylim=(0, 1), xlabel="Forecast chance of growth")
    axes[0].set_ylabel("Share that really grew")
    axes[0].legend(frameon=False)
    save(figure, "calibration")


def draw_examples(table: pd.DataFrame) -> None:
    figure, (axis,) = new_figure(1, 2.7)
    rows = (table.loc[list(EXAMPLES)] * 100).sort_values("change")
    axis.hlines(range(len(rows)), rows["low"], rows["high"], color=TEAL, linewidth=2, alpha=0.45)
    axis.plot(rows["change"], range(len(rows)), "o", color=TEAL, markersize=6)
    axis.axvline(0, color=INK, linewidth=0.9)
    axis.set_yticks(range(len(rows)), [EXAMPLES[code] for code in rows.index])
    axis.grid(axis="y", visible=False)
    axis.grid(axis="x", color=GRID, linewidth=0.7)
    axis.set_xlabel("Forecast change in ads against the same three months a year earlier (%)")
    save(figure, "examples")


def print_pdf() -> None:
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={PDF}",
                    (FOLDER / "report.html").as_uri()], check=True, stderr=subprocess.DEVNULL, timeout=60)


def main() -> None:
    plt.rcParams.update({"font.family": "Avenir Next", "font.size": 8.5, "axes.titlesize": 9,
                         "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": GREY,
                         "xtick.color": INK, "ytick.color": INK})
    study = json.loads(outlook.STUDY.read_text())
    connection = store.connect()
    draw_monthly_ads(store.monthly_table(connection))
    draw_errors(study)
    draw_calibration(study)
    draw_examples(outlook.forecasts(connection)[0][3])
    print_pdf()
    print(f"Wrote {PDF}")


if __name__ == "__main__":
    main()
