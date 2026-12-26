"""Phase 0 checks on the Eurostat data: how complete and reliable is it per country?

These checks describe data quality only. They never compare job ads with later
employment, because seeing that now could influence the choices made in Phase 4.
"""
import pandas as pd

from job_outlook.preprocessing.occupations import is_country, with_isco_level


def _published_ad_counts(vacancies: pd.DataFrame) -> pd.DataFrame:
    """Online job ads (in thousands) by country and ISCO 3-digit occupation."""
    is_ad_count = (vacancies["indic_em"] == "OJA") & (vacancies["unit"] == "THS")
    return with_isco_level(vacancies[is_ad_count & is_country(vacancies["geo"])], level=3)


def employment_quality(employment: pd.DataFrame) -> pd.DataFrame:
    """For each country: years covered, unreliable numbers and breaks in the series."""
    cells = with_isco_level(employment[is_country(employment["geo"])], level=2)
    cells = cells.dropna(subset=["value"])
    # Eurostat flags: "u" = unreliable, "b" = break (not comparable with the year before).
    cells = cells.assign(
        year=cells["time"].astype(int),
        unreliable=cells["flag"].str.contains("u"),
        is_break=cells["flag"].str.contains("b"),
    )
    quality = cells.groupby("geo").agg(
        first_year=("year", "min"),
        last_year=("year", "max"),
        years=("year", "nunique"),
        occupations=("isco", "nunique"),
        cells=("value", "size"),
        low_reliability_share=("unreliable", "mean"),
    )
    break_years = cells[cells["is_break"]].groupby("geo")["year"].agg(
        lambda years: ",".join(str(year) for year in sorted(set(years))))
    quality["break_years"] = break_years.reindex(quality.index).fillna("")
    return quality.round(3)


def job_ad_coverage(vacancies: pd.DataFrame) -> pd.DataFrame:
    """For each country: how many job-ad counts are public rather than confidential."""
    ads = _published_ad_counts(vacancies)
    coverage = ads.groupby("geo").agg(
        listed_cells=("value", "size"),      # all cells, including confidential ones
        published_cells=("value", "count"),  # only cells with a number
        break_share=("flag", lambda flags: flags.str.contains("b").mean()),
    )
    public = ads.dropna(subset=["value"]).groupby("geo")
    coverage["years_published"] = public["time"].nunique()
    coverage["occupations_published"] = public["isco"].nunique()
    # Countries without any public number are missing above; for them the answer is 0.
    counts = ["years_published", "occupations_published"]
    coverage[counts] = coverage[counts].fillna(0).astype(int)
    return coverage.round(3)


def combined_panel_size(employment: pd.DataFrame, vacancies: pd.DataFrame) -> dict[str, int]:
    """How much data is left when employment and job ads are joined?

    Ads are published for 3-digit occupations and employment for 2-digit ones,
    so the ads are first moved up to their 2-digit group (251 -> 25).
    """
    keys = ["geo", "isco", "time"]
    jobs = with_isco_level(employment[is_country(employment["geo"])], level=2)
    jobs = jobs.dropna(subset=["value"])
    ads = _published_ad_counts(vacancies).dropna(subset=["value"])
    ads = ads.assign(isco=ads["isco"].str[:2])

    joined = jobs[keys].merge(ads[keys].drop_duplicates(), on=keys)
    return {
        "countries": joined["geo"].nunique(),
        "isco2_groups": joined["isco"].nunique(),
        "years": joined["time"].nunique(),
        "cells": len(joined),
    }
