"""Answer the main question of the app: what is the outlook of the job I typed?"""
import json
import math
import re
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Callable

import numpy as np
import pandas as pd

from job_outlook.ai import outlook
from job_outlook.ai.occupation_model import OccupationModel
from job_outlook.data_collection import short_texts

NEAR, FAR = 3, 6     # months: the near forecast is shown, the far one ranks related jobs
CLEAR_CHANCE = 0.65  # from this chance on we say "up" (or, mirrored, "down")
N_SUGGESTIONS = 7
N_GUESSES = 5
MIN_HEADLINES = 10   # a word in fewer headlines says too little
CLEAR_SHARE = 0.25   # some word must point to one job this often, or headlines do not help


def number(value: float, digits: int = 3) -> float | None:
    """JSON has no "missing number", so missing becomes None."""
    return None if value is None or math.isnan(value) else round(float(value), digits)


def direction(chance_up: float) -> str:
    if math.isnan(chance_up):
        return "unknown"
    if chance_up >= CLEAR_CHANCE:
        return "up"
    return "down" if chance_up <= 1 - CLEAR_CHANCE else "unclear"


def words(text: str) -> set[str]:
    """The words of a title, without plural "s": "Truck drivers" -> {truck, driver}."""
    return {word.removesuffix("s") for word in re.findall(r"\w+", text.casefold())}


class JobFinder:
    """All jobs with their numbers, an index of job titles and one of ad headlines."""

    def __init__(self, connection: sqlite3.Connection, occupations: pd.DataFrame,
                 model: OccupationModel) -> None:
        self.occupations, self.model = occupations, model
        self.forecasts, self.forecast_info = outlook.forecasts(connection)
        self.related = outlook.related_jobs(connection)
        self.titles = self._index_titles()
        self.headlines = self._index_headlines(connection)

    def _index_titles(self) -> dict[str, tuple[str, str]]:
        """Every known title in small letters -> (the title as written, the job's code)."""
        examples, _ = short_texts.load()
        titles = {}
        for example in examples[examples["kind"] == "title"].itertuples():
            if example.ssyk4 not in self.occupations.index:
                continue
            key = example.text.strip().casefold()
            # A title can belong to several jobs; prefer the one with most ads.
            if key not in titles or self._ads(example.ssyk4) > self._ads(titles[key][1]):
                titles[key] = (example.text.strip(), example.ssyk4)
        titles.update({name.casefold(): (name, code) for code, name in self.occupations["name"].items()})
        return titles

    def _index_headlines(self, connection: sqlite3.Connection) -> dict[str, Counter]:
        """Word -> in how many ad headlines of each job it appears."""
        index = defaultdict(Counter)
        rows = connection.execute("SELECT substr(text, 1, 120), ssyk4 FROM ads WHERE ssyk4 IS NOT NULL")
        for start_of_ad, code in rows:
            if code in self.occupations.index:
                for word in words(start_of_ad.split(". ")[0]):
                    index[word][code] += 1
        return dict(index)

    def _ads(self, code: str) -> int:
        return int(self.occupations.at[code, "year"])

    def _known_title(self, text: str) -> str | None:
        """The job of a title in our list; a plural "s" makes no difference."""
        wanted = words(text)
        for code, name in self.occupations["name"].items():
            if wanted and words(name) == wanted:
                return code
        found = self.titles.get(text.strip().casefold())
        return found[1] if found else None

    def _matching_titles(self, text: str, complete: bool = False) -> list[tuple[str, str]]:
        """Titles that have all typed words, the most useful ones first. The last word may
        still be unfinished ("software dev"), unless the text is complete."""
        typed = [word.removesuffix("s") for word in re.findall(r"\w+", text.casefold())]
        if not typed:
            return []
        official, found = set(self.occupations["name"]), {}
        for key, (title, code) in self.titles.items():
            # Compare the quick way first: most titles do not contain the letters at all.
            if not all(word in key for word in typed):
                continue
            parts = words(key)
            whole = typed[-1] in parts
            if not parts.issuperset(typed[:-1]) or not whole and (
                    complete or not any(part.startswith(typed[-1]) for part in parts)):
                continue
            rank = (not whole, title not in official, -self._ads(code), not key.startswith(typed[0]), len(title))
            same = frozenset(parts)  # show "accountant" and "accountants" only once
            found[same] = min(found.get(same, (rank, title, code)), (rank, title, code))
        return [(title, code) for _, title, code in sorted(found.values())]

    def _from_headlines(self, text: str) -> list[str]:
        """For titles we do not know, such as "Android engineer": the jobs whose real ads use
        these words most. Each word votes with the share of its headlines per job."""
        votes, clearest = [], 0.0
        for word in words(text):
            jobs = self.headlines.get(word, Counter())
            if jobs.total() >= MIN_HEADLINES:
                votes.append({code: n / jobs.total() for code, n in jobs.items()})
                clearest = max(clearest, *votes[-1].values())
        if clearest < CLEAR_SHARE:
            return []
        # Multiplying favours a job that fits every word; 0.01 stands for "never seen".
        jobs = {code for vote in votes for code in vote}
        return sorted(jobs, key=lambda code: (-math.prod(vote.get(code, 0.01) for vote in votes), code))[:3]

    def suggest(self, text: str, encode: Callable[[str], np.ndarray]) -> dict:
        """What to show while someone types: matching titles or, if there are none, where a
        closest job comes from ("ads" or "model") and which jobs those are."""
        titles = self._matching_titles(text)[:N_SUGGESTIONS]
        if titles:
            return {"source": "titles", "items": [
                {"title": title, "job": self.occupations.at[code, "name"]} for title, code in titles]}
        headlines = self._from_headlines(text)
        if headlines:
            return {"source": "ads", "items": self._as_items(headlines)}
        return {"source": "model", "items": self._as_items(self._guess(encode(text))[:3])}

    def _as_items(self, codes: list[str]) -> list[dict]:
        names = [self.occupations.at[code, "name"] for code in codes]
        return [{"title": name, "job": name} for name in names]

    def _guess(self, vector: np.ndarray) -> list[str]:
        return [code for code in self.model.top_codes(vector, N_GUESSES)[0]
                if code in self.occupations.index]

    def find(self, text: str, encode: Callable[[str], np.ndarray]) -> dict:
        """The outlook of the job behind a title. We try our titles, then real ads, then the model."""
        code, source = self._known_title(text), "titles"
        if not code and (titles := self._matching_titles(text, complete=True)):
            code = max((code for _, code in titles), key=self._ads)
        elif not code and (titles := self._matching_titles(text)):
            code = titles[0][1]  # an unfinished word: take what the list showed first
        if not code and (headlines := self._from_headlines(text)):
            code, source = headlines[0], "ads"
        if not code:
            code, source = self._guess(encode(text))[0], "model"
        return {"source": source, "job": self.describe(code), "related": self.compare(code)}

    def describe(self, code: str) -> dict:
        job, near = self.occupations.loc[code], self.forecasts[NEAR].loc[code]
        return {"name": job["name"], "category": job["category"],
                "year": int(job["year"]), "recent": int(job["recent"]),
                "exposure": number(job["exposure"], 2), "direction": direction(near["chance_up"]),
                **{key: number(near[key]) for key in ("change", "low", "high", "chance_up")}}

    def compare(self, code: str) -> list[dict]:
        """The job and its related jobs, from the best to the weakest 6-month outlook."""
        far = self.forecasts[FAR]["change"]
        codes = [c for c in [code, *self.related.get(code, [])] if c in self.occupations.index]
        ranked = far.reindex(codes).sort_values(ascending=False, na_position="last")
        return [{**self.describe(c), "far_change": number(change), "chosen": c == code}
                for c, change in ranked.items()]


def to_json(answer: object) -> bytes:
    return json.dumps(answer, ensure_ascii=False, allow_nan=False).encode()
