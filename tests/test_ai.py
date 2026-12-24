"""Tests for the skill matcher. They use the baseline only, so no model is downloaded."""
import numpy as np
import pandas as pd

from job_outlook.ai import evaluation
from job_outlook.ai.skill_matcher import TfidfMatcher, top_matches
from job_outlook.data_collection import skills


def test_rank_uses_best_correct_label():
    scores = np.array([[0.9, 0.5, 0.7], [0.1, 0.8, 0.2]])
    ranks = evaluation.rank_of_first_correct(scores, ["a", "b", "c"], [{"b", "c"}, {"b"}])
    assert ranks.tolist() == [2, 1]


def test_ties_never_help_the_matcher():
    undecided = np.zeros((1, 4))  # gives every label the same score
    assert evaluation.rank_of_first_correct(undecided, list("abcd"), [{"a"}]).tolist() == [4]
    assert evaluation.rank_of_first_correct(undecided, list("abcd"), [{"a", "b"}]).tolist() == [3]


def test_summary_measures():
    assert evaluation.summarise(np.array([1, 2, 10])) == {
        "top_1": 0.333333, "top_5": 0.666667, "mrr": 0.533333}


def test_gain_interval_is_zero_for_identical_matchers():
    ranks = np.array([1, 3, 1, 8])
    assert evaluation.gain_interval(ranks, ranks) == (0.0, 0.0)


def test_baseline_finds_similar_spelling():
    matcher = TfidfMatcher().fit(["redovisning", "akvaponik", "svetsning"])
    assert top_matches(matcher.scores(["Akvaponi"]), k=1).tolist() == [[1]]


def test_answer_key_skips_skills_without_a_link_and_finds_easy_cases():
    answers = skills.parse_answer_key([
        {"preferred_label": "Redovisning", "exact_match": [{"id": "x"}]},
        {"preferred_label": "Akvaponi", "exact_match": [{"id": "y"}]},
        {"preferred_label": "Okänd", "exact_match": []}])
    assert answers["label"].tolist() == ["Redovisning", "Akvaponi"]
    easy = evaluation.same_text_as_answer(
        answers["label"], pd.Series(["redovisning", "akvaponik"]), pd.Series(["x", "y"]),
        answers["correct_ids"])
    assert easy.tolist() == [True, False]
