"""Download the Swedish skill list and the ESCO skill list from the JobTech taxonomy.

The publisher has already linked part of the Swedish skills to ESCO skills with the
same meaning. Those links are our "answer key": they let us measure how well a model
finds the right ESCO skill, instead of only looking at a few nice examples.
"""
import json
from pathlib import Path

import pandas as pd

from job_outlook.data_collection.http import fetch
from job_outlook.data_collection.jobtech import TAXONOMY
from job_outlook.paths import RAW

QUERIES = {
    "swedish_skills": (
        '{concepts(type:"skill"){id preferred_label '
        'exact_match(type:"esco-skill"){id}}}'
    ),
    "esco_skills": '{concepts(type:"esco-skill"){id preferred_label esco_uri}}',
}


def raw_path(name: str) -> Path:
    return RAW / "jobtech" / f"{name}.json"


def download(name: str, refresh: bool = False) -> Path:
    return fetch(TAXONOMY, raw_path(name), params={"query": QUERIES[name]}, refresh=refresh)


def _load_concepts(name: str) -> list[dict]:
    return json.loads(raw_path(name).read_text(encoding="utf-8"))["data"]["concepts"]


def parse_esco_skills(concepts: list[dict]) -> pd.DataFrame:
    """One row per ESCO skill: id, Swedish label and official ESCO address."""
    rows = [(c["id"], c["preferred_label"], c["esco_uri"]) for c in concepts]
    return pd.DataFrame(rows, columns=["esco_id", "label", "esco_uri"])


def parse_answer_key(concepts: list[dict]) -> pd.DataFrame:
    """Swedish skills that have at least one ESCO skill with the same meaning."""
    rows = [
        (c["preferred_label"], {match["id"] for match in c["exact_match"]})
        for c in concepts
        if c["exact_match"]
    ]
    return pd.DataFrame(rows, columns=["label", "correct_ids"])


def load_esco_skills() -> pd.DataFrame:
    return parse_esco_skills(_load_concepts("esco_skills"))


def load_answer_key() -> pd.DataFrame:
    return parse_answer_key(_load_concepts("swedish_skills"))
