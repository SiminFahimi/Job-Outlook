"""Number of job ads per occupation and month since 2016, used to learn from the past.

Only numbers are requested here, never the ads themselves. This is for months that have
left our own 12-month database; ads that old are closed, so the archive has them all.
"""
import calendar
import json
from concurrent.futures import ThreadPoolExecutor

import requests

from job_outlook.data_collection.daily_ads import SERVICES
from job_outlook.data_collection.http import fetch, new_session
from job_outlook.data_collection.jobtech import TAXONOMY
from job_outlook.paths import RAW

FIRST_MONTH = "2016-01"
OCCUPATIONS_QUERY = '{concepts(type:"ssyk-level-4"){id ssyk_code_2012}}'
BATCH = 30  # the archive lists at most 30 occupations in one answer
# From April 2025 on, the lists in the archive count most ads twice; "total" is still right.
FIRST_MONTH_WITH_WRONG_LISTS = "2025-04"


def occupation_ids() -> dict[str, str]:
    """SSYK code -> the id that the search services use."""
    path = fetch(TAXONOMY, RAW / "jobtech" / "occupation_ids.json", params={"query": OCCUPATIONS_QUERY})
    concepts = json.loads(path.read_text(encoding="utf-8"))["data"]["concepts"]
    return {concept["ssyk_code_2012"]: concept["id"] for concept in concepts}


def _ask(session: requests.Session, month: str, ids: list[str], **extra) -> dict:
    year, number = map(int, month.split("-"))
    response = session.get(SERVICES["closed"], timeout=120, params={
        "published-after": f"{month}-01T00:00:00",
        "published-before": f"{month}-{calendar.monthrange(year, number)[1]}T23:59:59",
        "occupation-group": ids, "limit": 0, **extra})
    response.raise_for_status()
    return response.json()


def fetch_month(month: str) -> dict[str, int]:
    """Ads per occupation in one month. Occupations without ads get 0."""
    session, ids = new_session(), occupation_ids()
    if month >= FIRST_MONTH_WITH_WRONG_LISTS:  # slower: one question per occupation
        return {code: _ask(session, month, [i])["total"]["value"] for code, i in ids.items()}
    counts, codes = dict.fromkeys(ids, 0), list(ids)
    for start in range(0, len(codes), BATCH):
        batch = codes[start:start + BATCH]
        answer = _ask(session, month, [ids[code] for code in batch],
                      **{"stats": "occupation-group", "stats.limit": BATCH})
        listed = {group["code"]: group["count"] for stat in answer["stats"] for group in stat["values"]}
        counts.update({code: listed.get(code, 0) for code in batch})
    return counts


def fetch_months(months: list[str]):
    """Yield (month, counts) as they arrive, a few months at a time."""
    with ThreadPoolExecutor(max_workers=6) as pool:
        yield from zip(months, pool.map(fetch_month, months))
