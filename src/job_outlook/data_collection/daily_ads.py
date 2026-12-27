"""Get Swedish job ads for any day, from the Public Employment Service (JobTech).

Ads that are still open are in the live service, closed ads are in the archive, and an
ad is never in both. So all ads of a day = open ads of that day + closed ads of that day.

Fetching a whole year day by day is slow. For past quarters the publisher offers one
large file, which is used when many days are missing.
"""
import json
import re
import zipfile
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import requests

from job_outlook.data_collection.http import fetch, new_session
from job_outlook.data_collection.jobtech import TAXONOMY
from job_outlook.paths import RAW

SERVICES = {
    "closed": "https://historical.api.jobtechdev.se/search",
    "open": "https://jobsearch.api.jobtechdev.se/search",
}
QUARTER_FILES = "https://data.jobtechdev.se/annonser/historiska/berikade/kompletta/"
FIELDS_QUERY = '{concepts(type:"occupation-field"){id}}'
# Ask only for what we use. Employers and contact persons are never requested.
WANTED = ("total,hits{id,original_id,headline,publication_date,"
          "occupation_group{legacy_ams_taxonomy_id},description{text}}")
PAGE_SIZE = 100      # the most ads the services give per request
MAX_REACHABLE = 2100  # they refuse to go further than this into one list
COMPLETE = 0.97       # below this share of the expected ads, a day counts as incomplete
TEXT_LENGTH = 500    # the start of an ad says what the job is

EMAIL_OR_PHONE = re.compile(r"\S+@\S+|\+?\d[\d\s()-]{6,}\d")
# Words that show an ad talks about AI. "AI" must be in capitals and stand alone.
AI_WORDS = re.compile(
    r"\bAI\b|\bLLMs?\b|\b(?i:artificiell intelligens|artificial intelligence|"
    r"maskininlärning\w*|machine learning|chatgpt|copilot|generativ ai|generative ai)\b")

# Many ads only mention AI as a tip for writing the application, or say how the employer
# recruits. That says nothing about the job, so such sentences are skipped.
ABOUT_APPLYING = re.compile(r"ansök|ansok|personligt brev|\bcv\b|rekryter|\bapplication|\bapplying|"
                            r"cover letter|recruit|AI kan vara ett (?:bra )?stöd|kandidat|bemanning", re.IGNORECASE)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")


def mentions_ai(text: str) -> bool:
    """Does the ad connect AI with the job itself?"""
    if not AI_WORDS.search(text):  # true for most ads, and quick to check
        return False
    return any(AI_WORDS.search(sentence) and not ABOUT_APPLYING.search(sentence)
               for sentence in SENTENCE_END.split(text))


def parse_ad(ad: dict) -> tuple[str, str, str | None, bool, str]:
    """Return (id, day, occupation code, mentions AI, short text)."""
    group = ad.get("occupation_group") or {}
    if isinstance(group, list):  # the quarterly files wrap the occupation in a list
        group = group[0] or {}
    headline = ad.get("headline") or ""
    body = (ad.get("description") or {}).get("text") or ""
    short_text = " ".join(f"{headline}. {body[:TEXT_LENGTH]}".split())
    return (
        str(ad.get("original_id") or ad["id"]),
        ad["publication_date"][:10],
        group.get("legacy_ams_taxonomy_id"),
        mentions_ai(f"{headline}\n{body}"),
        EMAIL_OR_PHONE.sub("", short_text),
    )


# ---------- One day, from the search services ----------

def _occupation_fields() -> list[str]:
    """Ids of the 21 broad occupation fields, such as health care or IT."""
    path = fetch(TAXONOMY, RAW / "jobtech" / "occupation_fields.json",
                 params={"query": FIELDS_QUERY})
    return [field["id"] for field in json.loads(path.read_text())["data"]["concepts"]]


def _search(session: requests.Session, url: str, params: dict) -> tuple[int, list[dict]]:
    """Return the number of matching ads and, page by page, as many as can be reached."""
    ads, total = [], 1
    while len(ads) < min(total, MAX_REACHABLE):
        response = session.get(url, params={**params, "limit": PAGE_SIZE, "offset": len(ads)},
                               headers={"X-Fields": WANTED}, timeout=120)
        response.raise_for_status()
        answer = response.json()
        total = answer["total"]["value"]
        if total > MAX_REACHABLE or not answer["hits"]:
            break
        ads += answer["hits"]
    return total, ads


def fetch_day(day: date) -> list[tuple]:
    """All ads published on one day. Raises an error if some cannot be reached."""
    session = new_session()
    period = {"published-after": f"{day}T00:00:00", "published-before": f"{day}T23:59:59",
              "sort": "pubdate-asc"}
    found: dict[str, tuple] = {}
    for url in SERVICES.values():
        total, ads = _search(session, url, period)
        if total > MAX_REACHABLE:  # a busy day: ask per occupation field instead
            for field in _occupation_fields():
                field_total, field_ads = _search(session, url, {**period, "occupation-field": field})
                if field_total > MAX_REACHABLE:
                    raise RuntimeError(f"{day}: too many ads in occupation field {field}")
                ads += field_ads
        if len(ads) < COMPLETE * total:
            raise RuntimeError(f"{day}: received {len(ads)} of {total} ads")
        found.update((row[0], row) for row in map(parse_ad, ads))
    return list(found.values())


def count_day(day: date) -> int:
    """How many ads were published on one day. Only the number is requested."""
    session = new_session()
    total = 0
    for url in SERVICES.values():
        response = session.get(url, timeout=120, params={
            "published-after": f"{day}T00:00:00", "published-before": f"{day}T23:59:59", "limit": 0})
        response.raise_for_status()
        total += response.json()["total"]["value"]
    return total


# ---------- One quarter, from the published file ----------

def download_quarter(quarter: str) -> Path | None:
    """Download for example "2026-Q1" (about 220 MB). None if it is not published yet."""
    try:
        return fetch(f"{QUARTER_FILES}{quarter}_beta1_jsonl.zip",
                     RAW / "jobtech" / "quarters" / f"{quarter}.zip", timeout=600)
    except requests.HTTPError as error:
        if error.response.status_code in (403, 404):
            return None
        raise


def read_quarter(path: Path) -> Iterator[tuple]:
    """Read the file inside the zip line by line, so it never fills the memory."""
    with zipfile.ZipFile(path) as archive:
        members = [name for name in archive.namelist() if name.endswith(".jsonl")]
        if len(members) != 1:
            raise ValueError(f"expected one .jsonl in {path.name}, found {members}")
        with archive.open(members[0]) as lines:
            for line in lines:
                yield parse_ad(json.loads(line))
