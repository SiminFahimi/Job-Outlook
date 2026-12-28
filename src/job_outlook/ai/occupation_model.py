"""The model that learns from new ads: from a text to the occupation it belongs to.

It has two parts:

* The encoder (see encoder.py) turns a text into a vector. It never changes.
* A classifier on top learns which vectors belong to which occupation. This small part
  is trained again with every update, which takes seconds instead of days.

The ads themselves are the teacher: employers choose an occupation for every ad, so
each new ad is a new labelled example.
"""
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression


@dataclass
class OccupationModel:
    codes: np.ndarray    # the occupation codes the model knows
    weights: np.ndarray  # one row per occupation
    offsets: np.ndarray  # one number per occupation
    info: dict           # when and on what it was trained

    @classmethod
    def train(cls, vectors: np.ndarray, codes: np.ndarray, info: dict) -> "OccupationModel":
        # "balanced" gives rare occupations the same voice as common ones.
        classifier = LogisticRegression(alpha=1 / 30, max_iter=300, class_weight="balanced")
        classifier.fit(vectors, codes)
        return cls(classifier.classes_.astype(str), classifier.coef_.astype(np.float32),
                   classifier.intercept_.astype(np.float32), info)

    def scores(self, vectors: np.ndarray) -> np.ndarray:
        """A score for every text (row) and occupation (column). Higher is better."""
        return vectors @ self.weights.T + self.offsets

    def top_codes(self, vectors: np.ndarray, k: int) -> np.ndarray:
        """The k most likely occupation codes for every text, best first."""
        return self.codes[np.argsort(-self.scores(vectors), axis=1, kind="stable")[:, :k]]

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temporary name first, so nobody ever reads a half-written model.
        temporary = path.with_name(path.stem + ".part.npz")
        np.savez(temporary, codes=self.codes, weights=self.weights, offsets=self.offsets,
                 info=json.dumps(self.info))
        temporary.replace(path)

    @classmethod
    def load(cls, path: Path) -> "OccupationModel":
        with np.load(path) as file:
            return cls(file["codes"], file["weights"], file["offsets"],
                       json.loads(str(file["info"])))


def top_k_hits(model: OccupationModel, vectors: np.ndarray, codes: np.ndarray, k: int) -> np.ndarray:
    """For each text: is the right occupation among the k best answers?"""
    return (model.top_codes(vectors, k) == codes[:, None]).any(axis=1)
