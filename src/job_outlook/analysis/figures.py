"""Static figures for the Phase 0 report."""
import matplotlib

matplotlib.use("Agg")  # draw to files, no window needed
import matplotlib.pyplot as plt
import pandas as pd

from job_outlook.paths import FIGURES

BLUE, ORANGE, AQUA, INK, MUTED = "#257de0", "#f47230", "#00b894", "#191919", "#666666"
REGIMES = {
    "register_2014_2018": ("Register, 2014-2018", BLUE),
    "register_2019_2021": ("Register, new source, 2019-2021", ORANGE),
    "bas_2020_2024": ("BAS, 2020-2024", AQUA),
}


def _finish(fig, ax, title: str, name: str, source: str) -> None:
    """Shared look for all figures, then save as PNG."""
    ax.set_title(title, loc="left", color=INK, fontsize=12)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=MUTED)
    fig.text(0.01, 0.01, source, color=MUTED, fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / name, dpi=150)
    plt.close(fig)


def unknown_occupation(table: pd.DataFrame) -> None:
    """Line chart: employees with unknown occupation, one line per SCB method."""
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for regime, (label, colour) in REGIMES.items():
        d = table[table["regime"] == regime]
        ax.plot(d["year"], d["unknown"] / 1000, color=colour, lw=2, marker="o", ms=7, label=label)
    ax.set_ylim(bottom=0)
    ax.set_xticks(sorted(table["year"].unique()))
    ax.set_ylabel("Thousand employees", color=MUTED)
    ax.grid(axis="y", color="#e5e5e5", lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower left")
    _finish(fig, ax, "Sweden: employees with unknown occupation drop in 2023, when imputation starts",
            "scb_unknown_occupation.png", "Source: Statistics Sweden, tables YREG51, YREG51N, YREG51BAS")


def oja_coverage(table: pd.DataFrame) -> None:
    """Bar chart: number of occupations with public job-ad counts, per country."""
    d = table["occupations_published"].sort_values()
    fig, ax = plt.subplots(figsize=(8, 7))
    ax.barh(d.index, d.to_numpy(), color=BLUE, height=0.7)
    for y, value in enumerate(d):
        ax.text(value + 1, y, str(value) if value else "0 (all confidential)",
                va="center", color=INK, fontsize=9)
    ax.set_xlim(0, d.max() * 1.12)
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    _finish(fig, ax, "ISCO 3-digit occupations with published online job-ad counts, 2019-2025",
            "eurostat_oja_coverage.png", "Source: Eurostat, jvs_a_isco3_r1 (statistics under development)")
