"""Statistics Sweden (SCB): employees by 4-digit occupation (SSYK 2012), annual."""
import json
from pathlib import Path

import pandas as pd

from job_outlook.data_collection.http import fetch
from job_outlook.paths import RAW

API = "https://api.scb.se/OV0104/v1/doris/en/ssd/START/AM/AM0208/AM0208E/"

# Three tables, three methods. They must NOT be glued together blindly.
TABLES = {
    "register_2014_2018": "YREG51",
    "register_2019_2021": "YREG51N",
    "bas_2020_2024": "YREG51BAS",
}


def raw_path(regime: str) -> Path:
    return RAW / "scb" / f"{regime}.json"


def download(regime: str, refresh: bool = False) -> Path:
    # Variables left out of the query (sex, age, education) are summed by SCB.
    body = {
        "query": [{"code": "Yrke2012", "selection": {"filter": "all", "values": ["*"]}}],
        "response": {"format": "json"},
    }
    return fetch(API + TABLES[regime], raw_path(regime), json_body=body, refresh=refresh)


def parse(payload: dict, regime: str) -> pd.DataFrame:
    """One row per occupation and year. SCB writes ".." for a missing number."""
    rows = [(*item["key"], item["values"][0]) for item in payload["data"]]
    frame = pd.DataFrame(rows, columns=["ssyk4", "year", "employees"])
    frame["year"] = frame["year"].astype(int)
    frame["employees"] = pd.to_numeric(frame["employees"], errors="coerce")
    frame["regime"] = regime
    return frame


def load() -> pd.DataFrame:
    """All three regimes in one long table, with the regime kept as a column."""
    frames = []
    for regime in TABLES:
        # "utf-8-sig" removes an invisible marker that SCB puts at the start of its files.
        payload = json.loads(raw_path(regime).read_text(encoding="utf-8-sig"))
        frames.append(parse(payload, regime))
    return pd.concat(frames, ignore_index=True)
