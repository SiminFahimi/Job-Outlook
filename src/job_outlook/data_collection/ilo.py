"""ILO index of occupational exposure to generative AI (Working Paper 140, 2025, CC BY 4.0).

Exposure is technical potential, not a prediction of job loss.
"""
import json
import re
from pathlib import Path

import pandas as pd

from job_outlook.data_collection.http import fetch
from job_outlook.paths import RAW

URL = "https://raw.githubusercontent.com/pgmyrek/2025_GenAI_scores_ISCO08/main/output_data.json"
TASK_SCORE = re.compile(r"\(\s*([\d.]+)\s*\)")


def raw_path() -> Path:
    return RAW / "ilo" / "genai_exposure.json"


def download(refresh: bool = False) -> Path:
    return fetch(URL, raw_path(), refresh=refresh)


def parse(tree: dict) -> pd.DataFrame:
    """One row per ISCO-08 4-digit occupation: title, mean task score, ILO category."""
    rows = []

    def visit(node: dict) -> None:
        """Walk down the tree until a 4-digit occupation is reached."""
        code, _, title = node["name"].partition(" - ")
        if re.fullmatch(r"\d{4}", code):
            scores = [float(TASK_SCORE.match(t["name"])[1]) for t in node["children"]]
            rows.append((code, title, sum(scores) / len(scores), node["risk"]))
            return
        for child in node.get("children", []):
            visit(child)

    visit(tree)
    return pd.DataFrame(rows, columns=["isco4", "title", "ai_exposure", "ai_category"])


def load() -> pd.DataFrame:
    return parse(json.loads(raw_path().read_text()))


def to_ssyk(exposure: pd.DataFrame, crosswalk: pd.DataFrame) -> pd.DataFrame:
    """Simple average over the ISCO codes linked to each Swedish occupation."""
    links = crosswalk[["ssyk4", "isco4"]].explode("isco4")
    return (links.merge(exposure[["isco4", "ai_exposure"]], on="isco4", how="left")
            .groupby("ssyk4")["ai_exposure"].mean().round(4).reset_index())
