"""Phase 0 checks on the Swedish data: official employment and job-ad samples.

Statistics Sweden (SCB) changed its method several times. Each method is called a
"regime" here. Numbers from two regimes must not be compared as if nothing changed.
"""
import pandas as pd

from job_outlook.preprocessing.occupations import harmonise_ssyk

UNKNOWN_OCCUPATION = "0002"  # SCB's code for employees whose occupation is not known
SAMPLE_FACTOR = 100          # the ad samples hold 1 % of all ads
MIN_MONTH_SHARE = 0.02       # a month with less than 2 % of the year's ads is "not covered"

# The regime to use for each year-to-year change: (first year, regime, second year, regime).
YEAR_PAIRS = [
    *[(y, "register_2014_2018", y + 1, "register_2014_2018") for y in range(2014, 2018)],
    (2018, "register_2014_2018", 2019, "register_2019_2021"),  # crosses a method change
    *[(y, "register_2019_2021", y + 1, "register_2019_2021") for y in (2019, 2020)],
    *[(y, "bas_2020_2024", y + 1, "bas_2020_2024") for y in range(2020, 2024)],
]


def unknown_occupation(employees: pd.DataFrame) -> pd.DataFrame:
    """Employees with unknown occupation. A sudden drop reveals a change of method."""
    keys = ["regime", "year"]
    unknown = employees[employees["ssyk4"] == UNKNOWN_OCCUPATION].set_index(keys)["employees"]
    table = employees.groupby(keys)["employees"].sum().to_frame("all_employees")
    table["unknown"] = unknown
    table["unknown_share"] = (table["unknown"] / table["all_employees"]).round(4)
    return table.reset_index()


def regime_overlap(employees: pd.DataFrame) -> pd.DataFrame:
    """New method divided by old method in the two years that have both (1.0 = equal)."""
    known = employees[employees["ssyk4"] != UNKNOWN_OCCUPATION]
    both = known[known["year"].isin([2020, 2021])].pivot(
        index=["ssyk4", "year"], columns="regime", values="employees").reset_index()
    both = both[both["register_2019_2021"] > 0]
    return both.assign(ratio=both["bas_2020_2024"] / both["register_2019_2021"])


def yearly_change(employees: pd.DataFrame, min_employees: int = 1000) -> pd.DataFrame:
    """Typical size of the yearly change per occupation, without regard to direction.

    Small occupations are left out because a few people already change them by a lot.
    """
    # One column per (regime, year), one row per known occupation.
    table = employees[employees["ssyk4"] != UNKNOWN_OCCUPATION].pivot(
        index="ssyk4", columns=["regime", "year"], values="employees")
    rows = []
    for first_year, first_regime, second_year, second_regime in YEAR_PAIRS:
        start, end = table[(first_regime, first_year)], table[(second_regime, second_year)]
        change = (end / start - 1).abs()[start >= min_employees]
        rows.append({
            "from": first_year,
            "to": second_year,
            "crosses_method_change": first_regime != second_regime,
            "occupations": int(change.notna().sum()),
            "median_abs_change": change.median(),
            "p90_abs_change": change.quantile(0.9),
        })
    return pd.DataFrame(rows).round(4)


def _months_covered(ads: pd.DataFrame) -> pd.Series:
    """Number of months with a real amount of ads, for each yearly file."""
    month = ads["published"].str[:7]  # "2025-12-01T..." -> "2025-12"
    in_file_year = month.str[:4] == ads["file_year"].astype(str)
    per_month = ads[in_file_year].groupby(["file_year", month[in_file_year]]).size()
    share = per_month / per_month.groupby("file_year").transform("sum")
    return (share >= MIN_MONTH_SHARE).groupby("file_year").sum()


def sample_quality(ads: pd.DataFrame, employees: pd.DataFrame,
                   taxonomy_codes: set[str]) -> pd.DataFrame:
    """For each yearly sample: size, duplicates, usable occupation codes and skills."""
    official_codes = set(harmonise_ssyk(employees["ssyk4"], taxonomy_codes))
    ads = ads.assign(
        has_official_code=ads["ssyk4"].isin(official_codes),
        n_skills=ads["skills"].str.len(),
        is_duplicate=ads.duplicated(["file_year", "ad_id"]),
    )
    ads["has_skills"] = ads["n_skills"] > 0
    quality = ads.groupby("file_year").agg(
        sample_ads=("ad_id", "size"),
        duplicate_ids=("is_duplicate", "sum"),
        ssyk_match=("has_official_code", "mean"),
        with_skills=("has_skills", "mean"),
        mean_skills=("n_skills", "mean"),
    ).round(3)
    quality["months_covered"] = _months_covered(ads)
    return quality


def estimated_ads_per_occupation(ads: pd.DataFrame, employees: pd.DataFrame,
                                 taxonomy_codes: set[str]) -> pd.Series:
    """Average ads a year for each occupation in the full archive, estimated from samples.

    We average over years because one occupation in one year of a 1 % sample is only
    a handful of ads. Occupations without any sampled ad are kept, with 0.
    """
    occupations = sorted(
        set(harmonise_ssyk(employees["ssyk4"], taxonomy_codes)) - {UNKNOWN_OCCUPATION})
    sampled = ads["ssyk4"].value_counts().reindex(occupations, fill_value=0)
    return sampled * SAMPLE_FACTOR / ads["file_year"].nunique()


def ad_density(ads_per_year: pd.Series) -> dict[str, int]:
    """How many occupations have enough ads to describe their skills reliably?"""
    enough = {f"at_least_{n}_ads_a_year": int((ads_per_year >= n).sum())
              for n in (100, 300, 1000)}
    return {"occupations": len(ads_per_year), **enough}


def crosswalk_quality(crosswalk: pd.DataFrame) -> dict[str, int]:
    """How cleanly do Swedish occupation codes (SSYK) translate to ISCO-08 and ESCO?"""
    def groups_with_one_code(digits: int) -> int:
        """SSYK groups whose ISCO codes agree on the first `digits` digits."""
        distinct = crosswalk["isco4"].map(lambda codes: len({c[:digits] for c in codes}))
        return int((distinct == 1).sum())

    n_codes = crosswalk["isco4"].str.len()
    return {
        "ssyk4_groups": len(crosswalk),
        "one_isco4": int((n_codes == 1).sum()),
        "several_isco4": int((n_codes > 1).sum()),
        "no_isco4": int((n_codes == 0).sum()),
        **{f"unique_at_isco{digits}": groups_with_one_code(digits) for digits in (1, 2, 3)},
        "with_esco_link": int((crosswalk["n_esco"] > 0).sum()),
    }
