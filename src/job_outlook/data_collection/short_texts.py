"""Short texts with a known occupation: job titles and skills, in English and Swedish.

Ads are long, but people describe themselves in a few words. These short examples teach
the model to understand both. They come from the Swedish occupation list (JobTech) and
its links to ESCO, the European list of skills and occupations.

Three in ten skills are never used for training. They are the exam: "given a skill the
model has not seen, does it find an occupation that needs it?"
"""
import hashlib
import json

import pandas as pd

from job_outlook.data_collection import esco
from job_outlook.data_collection.http import fetch
from job_outlook.data_collection.jobtech import TAXONOMY
from job_outlook.paths import RAW

LINKS_QUERY = (
    '{concepts(type:"ssyk-level-4"){ssyk_code_2012 '
    'related(type:"skill"){exact_match(type:"esco-skill"){preferred_label esco_uri}} '
    'narrower(type:"occupation-name"){preferred_label exact_match(type:"esco-occupation"){esco_uri}}}}'
)
EXAM_SHARE = 0.3


def is_exam_skill(uri: str) -> bool:
    """Decide by a fixed code made from the address, so a skill never changes sides."""
    return int(hashlib.sha256(uri.encode()).hexdigest(), 16) % 100 < EXAM_SHARE * 100


def build(occupations: list[dict], skill_names: dict[str, str],
          occupation_names: dict[str, list[str]]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return training examples (text, ssyk4, kind) and exam questions (text, set of ssyk4)."""
    train, exam = [], {}
    for occupation in occupations:
        code = occupation["ssyk_code_2012"]
        for title in occupation["narrower"]:
            train.append((title["preferred_label"], code, "title"))
            for match in title["exact_match"]:
                train += [(name, code, "title") for name in occupation_names.get(match["esco_uri"], [])]
        for skill in occupation["related"]:
            for match in skill["exact_match"]:
                english = skill_names.get(match["esco_uri"])
                if english is None:
                    continue
                if is_exam_skill(match["esco_uri"]):
                    exam.setdefault(english, set()).add(code)
                else:
                    train += [(english, code, "skill"), (match["preferred_label"], code, "skill")]
    # The same words may also be a job title; an exam question must be new to the model.
    seen = {text.casefold() for text, *_ in train}
    questions = [(text, codes) for text, codes in exam.items() if text.casefold() not in seen]
    return (pd.DataFrame(train, columns=["text", "ssyk4", "kind"]).drop_duplicates(ignore_index=True),
            pd.DataFrame(questions, columns=["text", "codes"]))


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    path = fetch(TAXONOMY, RAW / "jobtech" / "occupation_links.json", params={"query": LINKS_QUERY})
    occupations = json.loads(path.read_text(encoding="utf-8"))["data"]["concepts"]
    skills = esco.load_english_skills()
    return build(occupations, dict(zip(skills["esco_uri"], skills["label"], strict=True)),
                 esco.load_english_occupations())
