"""Find the ESCO skills that are closest in meaning to a piece of text.

Two matchers with the same interface, so they can be compared fairly:

* TfidfMatcher      - compares spelling. Simple and fast; this is the baseline.
* EmbeddingMatcher  - compares meaning, using a multilingual language model.

Both turn every text into a vector (a list of numbers). Similar texts get vectors that
point in a similar direction, which we measure with cosine similarity.
"""
from typing import Protocol

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from job_outlook.ai.encoder import Encoder


class Matcher(Protocol):
    """Anything that can score every query against every candidate label."""

    def fit(self, labels: list[str]) -> "Matcher": ...

    def scores(self, queries: list[str]) -> np.ndarray:
        """Return an array of shape (number of queries, number of labels)."""
        ...


class TfidfMatcher:
    """Baseline: texts are similar when they share the same groups of letters."""

    def __init__(self) -> None:
        # Pieces of 2-4 letters cope with word endings and compound words,
        # which are very common in Swedish.
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))

    def fit(self, labels: list[str]) -> "TfidfMatcher":
        self.label_vectors = self.vectorizer.fit_transform(labels)
        return self

    def scores(self, queries: list[str]) -> np.ndarray:
        # TF-IDF vectors have length 1, so the dot product is the cosine similarity.
        return (self.vectorizer.transform(queries) @ self.label_vectors.T).toarray()


class EmbeddingMatcher:
    """Language model: texts are similar when they mean the same, in any language."""

    def __init__(self) -> None:
        self.encoder = Encoder()

    def fit(self, labels: list[str]) -> "EmbeddingMatcher":
        self.label_vectors = self.encoder.encode(labels)
        return self

    def scores(self, queries: list[str]) -> np.ndarray:
        return self.encoder.encode(queries) @ self.label_vectors.T


def top_matches(scores: np.ndarray, k: int) -> np.ndarray:
    """Positions of the k best labels for every query, best first."""
    # A stable sort keeps the original order for ties, so results are repeatable.
    return np.argsort(-scores, axis=1, kind="stable")[:, :k]
