"""Headlines about AI from the last 12 months, in two kinds.

* "jobs":     AI and the loss of jobs, such as layoffs, hiring and replaced workers
* "progress": big steps of AI itself, such as new models

Source: the free search service of Hacker News (hn.algolia.com), where readers share and
vote for articles. Its readers work mostly in technology and many are American, so this
shows what people talk about. It does not prove what happens to jobs in Sweden.
"""
import re
from datetime import UTC, date, datetime, time

import requests

from job_outlook.data_collection.http import new_session

SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
# For each kind: what to search for, and how many votes make a headline worth showing.
SEARCHES = {
    "jobs": (["AI job", "AI jobs", "AI layoffs", "AI replace", "AI workers", "AI hiring",
              "AI unemployment", "AI employment", "AI workforce"], 5),
    "progress": (["AI", "OpenAI", "GPT", "Claude", "Gemini", "LLM", "DeepSeek", "Llama"], 500),
}
AI = re.compile(r"\b(AI|A\.I\.|LLMs?|ChatGPT|GPT|automation)\b|\bAI-", re.IGNORECASE)
JOB_LOSS = re.compile(
    r"\b(layoffs?|laid.off|lay(ing|s)? off|unemploy\w+(?! (web|system))|jobless|job (cuts?|loss\w*|market|destroy\w*)|"
    r"(cut|cuts|cutting|taking|take|takes|replac\w+|kill\w*|eliminat\w+|los\w+|steal\w*|destroy\w*|"
    r"displac\w+)\b.*\b(jobs?|workers?|staff|employees|workforce|roles|humans?)|"
    r"out of a job|hiring freeze|labou?r market)\b", re.IGNORECASE)
PROGRESS = re.compile(
    r"^(introducing |announcing )?(open)?(gpt|claude|gemini|llama|deepseek|qwen|mistral|grok|o\d)\b[\w .:-]*\d|"
    r"\b(new model|state.of.the.art|breakthrough|outperform\w*|frontier model|solv(es|ed)|proves?|proved|"
    r"releases?|released|launch(es|ed)?|introduc(es|ing))\b", re.IGNORECASE)


def kind_matches(kind: str, title: str) -> bool:
    """Search results are broad; keep only headlines that are really about the subject."""
    if kind == "jobs":
        return bool(AI.search(title) and JOB_LOSS.search(title))
    return bool(PROGRESS.search(title)) and not JOB_LOSS.search(title)


def _search(session: requests.Session, words: str, votes: int, first_day: date) -> list[dict]:
    start = int(datetime.combine(first_day, time(), tzinfo=UTC).timestamp())
    response = session.get(SEARCH, timeout=60, params={
        "query": words, "tags": "story", "hitsPerPage": 1000, "typoTolerance": "false",
        "restrictSearchableAttributes": "title",
        "numericFilters": f"created_at_i>={start},points>={votes}"})
    response.raise_for_status()
    return response.json()["hits"]


def fetch_news(first_day: date) -> list[tuple[str, str, str, str, str, int]]:
    """Return (id, kind, day, title, link, votes) for each headline since `first_day`."""
    session = new_session()
    news, seen = {}, set()
    for kind, (searches, votes) in SEARCHES.items():
        hits = [hit for words in searches for hit in _search(session, words, votes, first_day)]
        # The same article is often shared again; keep the copy with the most votes.
        for hit in sorted(hits, key=lambda hit: -hit["points"]):
            title = hit["title"].strip()
            if title.casefold() in seen or not kind_matches(kind, title):
                continue
            seen.add(title.casefold())
            link = hit.get("url") or f"https://news.ycombinator.com/item?id={hit['objectID']}"
            news[hit["objectID"]] = (hit["objectID"], kind, hit["created_at"][:10], title, link, hit["points"])
    return list(news.values())
