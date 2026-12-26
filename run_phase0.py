"""Phase 0 in one command: download the test data, check it, write tables and figures.

    python run_phase0.py            # uses files that are already in data/raw
    python run_phase0.py --refresh  # downloads everything again
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Let Python find our own package in the "src" folder.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import pandas as pd

from job_outlook.analysis import europe, figures, sweden
from job_outlook.data_collection import esco, eurostat, ilo, jobtech, scb
from job_outlook.paths import AUDIT, PROCESSED
from job_outlook.preprocessing.occupations import harmonise_ssyk


def download_all(refresh: bool) -> None:
    """Download every source, a few files at the same time."""
    def download_scb() -> None:
        # SCB limits how fast it may be called, so its tables go one after another.
        for regime in scb.TABLES:
            scb.download(regime, refresh)

    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = [pool.submit(download_scb),
                 pool.submit(ilo.download, refresh),
                 pool.submit(esco.download_example, refresh),
                 pool.submit(jobtech.download_crosswalk, refresh)]
        for name in eurostat.QUERIES:
            tasks.append(pool.submit(eurostat.download, name, refresh))
        for year in jobtech.YEARS:
            tasks.append(pool.submit(jobtech.download_sample, year, refresh))
            for quarter in jobtech.QUARTERS:
                tasks.append(pool.submit(jobtech.download_archive_count, year, quarter, refresh))
        for task in tasks:
            task.result()  # shows the error if a download failed


def check_europe() -> tuple[dict[str, pd.DataFrame], dict]:
    """Eurostat checks. Returns tables to save and numbers for the summary."""
    employment = eurostat.load("employment_isco2")
    vacancies = eurostat.load("vacancies_isco3")
    quarters = eurostat.load("employment_isco1_q")["time"]
    tables = {
        "eurostat_lfs_quality": europe.employment_quality(employment),
        "eurostat_oja_coverage": europe.job_ad_coverage(vacancies),
    }
    summary = {
        "eu_panel_isco2": europe.combined_panel_size(employment, vacancies),
        "eurostat_quarterly_isco1_periods": [quarters.min(), quarters.max()],
    }
    return tables, summary


def check_sweden(employees: pd.DataFrame,
                 crosswalk: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], dict]:
    """Swedish checks. Returns tables to save and numbers for the summary."""
    codes = set(crosswalk["ssyk4"])
    ads = pd.concat([jobtech.load_sample(year) for year in jobtech.YEARS], ignore_index=True)

    # Some yearly samples only cover part of the year; do not use them for averages.
    quality = sweden.sample_quality(ads, employees, codes)
    partial_years = [int(year) for year in quality.index[quality["months_covered"] < 12]]
    full_year_ads = ads[~ads["file_year"].isin(partial_years)]
    ads_per_year = sweden.estimated_ads_per_occupation(full_year_ads, employees, codes)

    exposure = ilo.load()
    exposure_ssyk = ilo.to_ssyk(exposure, crosswalk)
    ratio = sweden.regime_overlap(employees).groupby("year")["ratio"]

    tables = {
        "scb_unknown_occupation": sweden.unknown_occupation(employees).set_index("regime"),
        "scb_yearly_change": sweden.yearly_change(employees).set_index("from"),
        "jobtech_sample_quality": quality,
        "jobtech_archive_counts": jobtech.load_archive_counts(),
        "ai_exposure_ssyk": exposure_ssyk.set_index("ssyk4"),
        "ssyk_isco_crosswalk": crosswalk.assign(
            isco4=crosswalk["isco4"].str.join(";")).set_index("ssyk4"),
    }
    summary = {
        "scb_bas_over_register_ratio":
            ratio.describe(percentiles=[0.05, 0.5, 0.95]).round(4).to_dict("index"),
        "crosswalk": sweden.crosswalk_quality(crosswalk),
        "partial_sample_years": partial_years,
        "ad_density_estimate": sweden.ad_density(ads_per_year),
        "ai_exposure": {
            "isco4_occupations": len(exposure),
            "ssyk4_with_score": int(exposure_ssyk["ai_exposure"].notna().sum()),
            "ssyk4_groups": len(exposure_ssyk),
        },
    }
    return tables, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--refresh", action="store_true", help="download everything again")
    args = parser.parse_args()

    print("1/3 Downloading (about 100 MB the first time) ...")
    download_all(args.refresh)

    print("2/3 Checking ...")
    employees, crosswalk = scb.load(), jobtech.load_crosswalk()
    eu_tables, eu_summary = check_europe()
    se_tables, se_summary = check_sweden(employees, crosswalk)
    tables = {**eu_tables, **se_tables}
    summary = {**eu_summary, **se_summary, "esco_example": esco.summarise_example()}

    print("3/3 Writing results ...")
    AUDIT.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(AUDIT / f"{name}.csv")
    (AUDIT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    employees["ssyk4_harmonised"] = harmonise_ssyk(employees["ssyk4"], set(crosswalk["ssyk4"]))
    employees.to_csv(PROCESSED / "sweden_employees_ssyk4.csv", index=False)
    figures.unknown_occupation(tables["scb_unknown_occupation"].reset_index())
    figures.oja_coverage(tables["eurostat_oja_coverage"])

    print(json.dumps(summary, indent=2))
    print(f"\nTables:  {AUDIT}\nFigures: {figures.FIGURES}")


if __name__ == "__main__":
    main()
