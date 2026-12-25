"""ESCO web service: one example occupation, and the English names of skills and occupations.

The bulk download asks for an e-mail address, the web service does not.
"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

from job_outlook.data_collection.http import fetch
from job_outlook.paths import RAW

API = "https://ec.europa.eu/esco/api/"
DATA_SCIENTIST = "http://data.europa.eu/esco/occupation/258e46f9-0075-4a2e-adae-1ff0477e0f30"


PAGE_SIZE = 1000  # skills per request


def raw_path() -> Path:
    return RAW / "esco" / "data_scientist.json"


def download_example(refresh: bool = False) -> Path:
    return fetch(API + "resource/occupation", raw_path(),
                 params={"uri": DATA_SCIENTIST, "language": "en"}, refresh=refresh)


def summarise_example() -> dict:
    record = json.loads(raw_path().read_text())
    links = record["_links"]
    return {
        "title": record["title"],
        "code": record["code"],
        "essential_skills": len(links.get("hasEssentialSkill", [])),
        "optional_skills": len(links.get("hasOptionalSkill", [])),
    }


def _skill_page(page: int, refresh: bool) -> dict:
    # ESCO calls this parameter "offset", but it counts pages, not skills.
    params = {"type": "skill", "language": "en", "full": "false",
              "limit": PAGE_SIZE, "offset": page}
    path = fetch(API + "search", RAW / "esco" / "skills_en" / f"page_{page:02}.json",
                 params=params, refresh=refresh)
    return json.loads(path.read_text(encoding="utf-8"))


def load_english_skills(refresh: bool = False) -> pd.DataFrame:
    """All ESCO skills with their English name. Downloads them the first time."""
    first = _skill_page(0, refresh)
    n_pages = -(-first["total"] // PAGE_SIZE)  # division, rounded up
    pages = [first, *(_skill_page(page, refresh) for page in range(1, n_pages))]
    rows = [(skill["title"], skill["uri"]) for page in pages for skill in page["_embedded"]["results"]]
    skills = pd.DataFrame(rows, columns=["label", "esco_uri"]).drop_duplicates("esco_uri")
    if len(skills) != first["total"]:
        raise ValueError(f"ESCO announced {first['total']} skills but sent {len(skills)}")
    return skills.reset_index(drop=True)


def _occupation_page(page: int, refresh: bool = False) -> dict:
    params = {"type": "occupation", "language": "en", "full": "true", "limit": 50, "offset": page}
    path = RAW / "esco" / "occupations_en" / f"page_{page:02}.json"
    try:
        fetch(API + "search", path, params=params, refresh=refresh)
    except requests.RequestException:
        # "full" adds the alternative names, but the service fails on a few pages with it.
        fetch(API + "search", path, params={**params, "full": "false"}, refresh=refresh)
    return json.loads(path.read_text(encoding="utf-8"))


def load_english_occupations(refresh: bool = False) -> dict[str, list[str]]:
    """ESCO address of each occupation -> its English names, the preferred one first."""
    total = _occupation_page(0, refresh)["total"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        pages = list(pool.map(lambda page: _occupation_page(page, refresh), range(-(-total // 50))))
    names = {item["uri"]: [item["title"], *(item.get("alternativeLabel") or {}).get("en", [])]
             for page in pages for item in page["_embedded"]["results"]}
    if len(names) != total:
        raise ValueError(f"ESCO announced {total} occupations but sent {len(names)}")
    return names
