"""Swedish Public Employment Service: historical job ads and occupation taxonomy.

Phase 0 uses only the official 1 % samples (about 8 MB a year). Contact details and
employer names in the ads are never copied out of the raw files.
"""
import json
import zipfile
from pathlib import Path

import pandas as pd

from job_outlook.data_collection.http import fetch
from job_outlook.paths import RAW

SAMPLES = "https://data.jobtechdev.se/annonser/historiska/berikade/exempel/"
TAXONOMY = "https://taxonomy.api.jobtechdev.se/v1/taxonomy/graphql"
YEARS = tuple(range(2016, 2026))
# The plain 2018 and 2019 samples have no occupation group and no enriched skills.
# The "municipality_patched" files for those years do, so they are used instead.
PATCHED = {2018, 2019}
SEARCH = "https://historical.api.jobtechdev.se/search"
QUARTERS = {  # quarter -> (first day, last day)
    1: ("01-01", "03-31"),
    2: ("04-01", "06-30"),
    3: ("07-01", "09-30"),
    4: ("10-01", "12-31"),
}
# GraphQL query: every Swedish occupation group with its linked ISCO and ESCO codes.
CROSSWALK_QUERY = (
    '{concepts(type:"ssyk-level-4"){preferred_label ssyk_code_2012 '
    'related(type:"isco-level-4"){isco_code_08} '
    'narrower(type:"occupation-name"){exact_match(type:"esco-occupation"){esco_uri}}}}'
)


def sample_path(year: int) -> Path:
    return RAW / "jobtech" / f"{year}_sample_1pct.zip"


def crosswalk_path() -> Path:
    return RAW / "jobtech" / "ssyk_isco_esco.json"


def download_sample(year: int, refresh: bool = False) -> Path:
    variant = "_municipality_patched" if year in PATCHED else ""
    url = f"{SAMPLES}{year}{variant}_beta1_1_percent_jsonl.zip"
    return fetch(url, sample_path(year), refresh=refresh)


def download_crosswalk(refresh: bool = False) -> Path:
    return fetch(TAXONOMY, crosswalk_path(), params={"query": CROSSWALK_QUERY}, refresh=refresh)


def download_archive_count(year: int, quarter: int, refresh: bool = False) -> Path:
    """Ask the search API how many ads the full archive has in one quarter (no ads returned)."""
    start, end = QUARTERS[quarter]
    params = {"published-after": f"{year}-{start}T00:00:00",
              "published-before": f"{year}-{end}T23:59:59", "limit": 0}
    return fetch(SEARCH, RAW / "jobtech" / "archive_counts" / f"{year}Q{quarter}.json",
                 params=params, refresh=refresh)


def load_archive_counts() -> pd.DataFrame:
    """Ads in the full archive: one row per year, one column per quarter."""
    rows = [{"year": y, "quarter": q,
             "ads": json.loads(download_archive_count(y, q).read_text())["total"]["value"]}
            for y in YEARS for q in QUARTERS]
    return pd.DataFrame(rows).pivot(index="year", columns="quarter", values="ads").add_prefix("Q")


def parse_ad(ad: dict) -> dict:
    """Keep only the non-personal fields needed for research."""
    group = (ad.get("occupation_group") or [{}])[0] or {}
    enriched = ((ad.get("keywords") or {}).get("enriched") or {})
    return {
        "ad_id": ad["id"],
        "published": ad.get("publication_date"),
        "ssyk4": group.get("legacy_ams_taxonomy_id"),
        "vacancies": ad.get("number_of_vacancies"),
        "skills": sorted(set(enriched.get("skill") or [])),
        "traits": sorted(set(enriched.get("trait") or [])),
    }


def load_sample(year: int) -> pd.DataFrame:
    """Read one yearly sample directly from its zip file: one row per ad."""
    with zipfile.ZipFile(sample_path(year)) as archive:
        members = [n for n in archive.namelist() if n.endswith(".jsonl")]
        if len(members) != 1:
            raise ValueError(f"expected one .jsonl in the {year} sample, found {members}")
        with archive.open(members[0]) as lines:
            frame = pd.DataFrame(parse_ad(json.loads(line)) for line in lines)
    frame["file_year"] = year
    return frame


def parse_crosswalk(payload: dict) -> pd.DataFrame:
    """One row per SSYK 2012 group, with its ISCO-08 codes and linked ESCO occupations."""
    rows = []
    for group in payload["data"]["concepts"]:
        isco_codes = {related["isco_code_08"] for related in group["related"]}
        # ESCO links hang on the job titles inside each occupation group.
        esco_uris = {match["esco_uri"]
                     for job_title in group["narrower"]
                     for match in job_title["exact_match"]}
        rows.append({
            "ssyk4": group["ssyk_code_2012"],
            "label_sv": group["preferred_label"],
            "isco4": sorted(isco_codes - {None}),
            "n_esco": len(esco_uris - {None}),
        })
    return pd.DataFrame(rows).sort_values("ssyk4", ignore_index=True)


def load_crosswalk() -> pd.DataFrame:
    return parse_crosswalk(json.loads(crosswalk_path().read_text()))
