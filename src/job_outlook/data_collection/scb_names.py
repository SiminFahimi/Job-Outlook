"""Official English names of the Swedish occupations, from Statistics Sweden (SCB)."""
import json

from job_outlook.data_collection.http import fetch
from job_outlook.data_collection.scb import API, TABLES
from job_outlook.paths import RAW


def load_occupation_names() -> dict[str, str]:
    """SSYK code -> English name."""
    path = fetch(API + TABLES["bas_2020_2024"], RAW / "scb" / "occupation_names.json")
    variables = json.loads(path.read_text(encoding="utf-8-sig"))["variables"]
    occupation = next(v for v in variables if v["code"] == "Yrke2012")
    names = {code: name[:1].upper() + name[1:]
             for code, name in zip(occupation["values"], occupation["valueTexts"], strict=True)}
    # SCB splits managers into two levels (1211, 1212); job ads use one code (1210).
    for code, name in list(names.items()):
        if name.endswith(", level 1"):
            names[code[:3] + "0"] = name.removesuffix(", level 1")
    return names
