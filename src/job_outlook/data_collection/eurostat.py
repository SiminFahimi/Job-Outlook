"""Eurostat dissemination API (JSON-stat 2.0), no key needed."""
import json
from pathlib import Path

import pandas as pd

from job_outlook.data_collection.http import fetch
from job_outlook.paths import RAW

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"

# name -> (dataset code, filters)
QUERIES = {
    # Employed persons by ISCO-08 2-digit occupation, annual, from 2011
    "employment_isco2": ("lfsa_egai2d", {"sex": "T", "age": "Y15-64"}),
    # Employed persons by ISCO-08 1-digit occupation, quarterly, from 1998
    "employment_isco1_q": ("lfsq_egais", {"sex": "T", "age": "Y15-64", "wstatus": "EMP"}),
    # Online job ads / vacancies by ISCO-08 3-digit occupation, annual, from 2019
    "vacancies_isco3": ("jvs_a_isco3_r1", {}),
}


def jsonstat_to_frame(payload: dict) -> pd.DataFrame:
    """Turn a JSON-stat payload into a long table: one row per published cell.

    JSON-stat numbers the cells of an N-dimensional array from 0 and only lists
    the filled ones. `divmod` peels the dimensions off from last to first.
    Cells with a flag but no value (for example confidential) are kept, value NaN.
    """
    ids, sizes = payload["id"], payload["size"]
    # For each dimension, its codes in the order used by the cell numbers.
    codes = []
    for dimension in ids:
        index = payload["dimension"][dimension]["category"]["index"]
        codes.append(sorted(index, key=index.get))

    values, flags = payload["value"], payload.get("status", {})
    rows = []
    for key in sorted(set(values) | set(flags), key=int):
        rest, position = int(key), []
        for size in reversed(sizes):
            rest, index = divmod(rest, size)
            position.append(index)
        labels = [codes[i][p] for i, p in enumerate(reversed(position))]
        rows.append([*labels, values.get(key), flags.get(key, "")])
    frame = pd.DataFrame(rows, columns=[*ids, "value", "flag"])
    frame["value"] = pd.to_numeric(frame["value"])
    return frame


def raw_path(name: str) -> Path:
    return RAW / "eurostat" / f"{name}.json"


def download(name: str, refresh: bool = False) -> Path:
    code, filters = QUERIES[name]
    return fetch(API + code, raw_path(name), params={**filters, "lang": "en"}, refresh=refresh)


def load(name: str) -> pd.DataFrame:
    return jsonstat_to_frame(json.loads(raw_path(name).read_text()))
