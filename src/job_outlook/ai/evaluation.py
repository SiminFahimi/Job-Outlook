"""Measure how good a skill matcher is, using the publisher's own links as answers."""
import numpy as np
import pandas as pd


def rank_of_first_correct(scores: np.ndarray, label_ids: list[str],
                          correct_ids: list[set[str]]) -> np.ndarray:
    """For each query, the position (1 = best) of its first correct label."""
    position_of = {label_id: i for i, label_id in enumerate(label_ids)}
    ranks = []
    for row, correct in zip(scores, correct_ids, strict=True):
        best_correct_score = max(row[position_of[c]] for c in correct)
        # Count labels scoring at least as high. In a tie the correct label is
        # placed last, so a matcher never gets credit for being undecided.
        correct_ties = sum(row[position_of[c]] == best_correct_score for c in correct)
        ranks.append(int((row >= best_correct_score).sum()) - correct_ties + 1)
    return np.array(ranks)


def summarise(ranks: np.ndarray) -> dict[str, float]:
    """Turn ranks into three standard search-quality measures (all: higher is better)."""
    return {
        "top_1": round(float((ranks <= 1).mean()), 6),  # correct answer is the first result
        "top_5": round(float((ranks <= 5).mean()), 6),  # correct answer is in the first five
        "mrr": round(float((1 / ranks).mean()), 6),     # mean of 1/rank; rewards being near the top
    }


def gain_interval(ranks_new: np.ndarray, ranks_old: np.ndarray, k: int = 1,
                  repeats: int = 2000, seed: int = 0) -> tuple[float, float]:
    """95 % bootstrap interval for the gain in top-k accuracy (new minus old).

    If the interval contains 0, the difference may just be luck.
    """
    # Both matchers answer the same questions, so we resample the paired differences.
    differences = (ranks_new <= k).astype(float) - (ranks_old <= k).astype(float)
    rng = np.random.default_rng(seed)
    samples = rng.choice(differences, size=(repeats, len(differences)))
    low, high = np.percentile(samples.mean(axis=1), [2.5, 97.5])
    return round(float(low), 6), round(float(high), 6)


def same_text_as_answer(queries: pd.Series, labels: pd.Series, label_ids: pd.Series,
                        correct_ids: pd.Series) -> np.ndarray:
    """True where the query is spelled exactly like a correct label (an easy case)."""
    text_of = dict(zip(label_ids, labels.str.casefold(), strict=True))
    return np.array([
        query.casefold() in {text_of[c] for c in correct}
        for query, correct in zip(queries, correct_ids, strict=True)
    ])
