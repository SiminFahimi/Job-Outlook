"""AI component: match free text to ESCO skills with a multilingual language model.

    python run_skill_matcher.py                          # compare the model with the baseline
    python run_skill_matcher.py "I build websites"       # find skills for your own text

The model runs on this computer. Your text is not sent anywhere.
The first run downloads the model (about 0.5 GB).
"""
import argparse
import json
import sys
from pathlib import Path

# Let Python find our own package in the "src" folder.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import pandas as pd

from job_outlook.ai import evaluation
from job_outlook.ai.encoder import MODEL_NAME
from job_outlook.ai.skill_matcher import EmbeddingMatcher, TfidfMatcher, top_matches
from job_outlook.data_collection import skills
from job_outlook.paths import ROOT

RESULTS = ROOT / "reports" / "ai"


def show_matches(texts: list[str], esco: pd.DataFrame, k: int = 5) -> None:
    """Print the k closest ESCO skills for each text."""
    scores = EmbeddingMatcher().fit(esco["label"].tolist()).scores(texts)
    for text, row, best in zip(texts, scores, top_matches(scores, k), strict=True):
        print(f"\n{text}")
        for i in best:
            print(f"  {row[i]:.3f}  {esco['label'].iloc[i]}  {esco['esco_uri'].iloc[i]}")


def compare_matchers(esco: pd.DataFrame, answers: pd.DataFrame) -> dict:
    """Score both matchers on all questions, and on the hard ones only."""
    queries, labels = answers["label"].tolist(), esco["label"].tolist()
    ranks = {
        name: evaluation.rank_of_first_correct(
            matcher.fit(labels).scores(queries), esco["esco_id"].tolist(),
            answers["correct_ids"].tolist())
        for name, matcher in {"tfidf": TfidfMatcher(), "embedding": EmbeddingMatcher()}.items()
    }
    easy = evaluation.same_text_as_answer(
        answers["label"], esco["label"], esco["esco_id"], answers["correct_ids"])

    results = {"model": MODEL_NAME, "candidate_skills": len(esco)}
    for subset, keep in {"all": easy | ~easy, "different_wording": ~easy}.items():
        new, old = ranks["embedding"][keep], ranks["tfidf"][keep]
        results[subset] = {
            "questions": int(keep.sum()),
            "tfidf": evaluation.summarise(old),
            "embedding": evaluation.summarise(new),
            # Below: how much better the language model is than the baseline.
            "top_1_gain_95_interval": evaluation.gain_interval(new, old, k=1),
            "top_5_gain_95_interval": evaluation.gain_interval(new, old, k=5),
        }
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("text", nargs="*", help="text to match; leave empty to run the evaluation")
    args = parser.parse_args()

    for name in skills.QUERIES:
        skills.download(name)
    esco = skills.load_esco_skills()

    if args.text:
        show_matches(args.text, esco)
        return

    results = compare_matchers(esco, skills.load_answer_key())
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "skill_matcher.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
