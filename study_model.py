"""Three questions about the occupation model, answered with numbers.

1. Is the language model better than simply comparing words?
2. Does it help to keep learning, or is an old model just as good?
3. Does the model understand English, although most ads are Swedish?

    python study_model.py     # needs the database made by update.py; takes some minutes
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

# Let Python find our own package in the "src" folder.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from job_outlook import store
from job_outlook.ai import training
from job_outlook.ai.encoder import Encoder
from job_outlook.ai.occupation_model import OccupationModel, top_k_hits
from job_outlook.data_collection.scb_names import load_occupation_names
from job_outlook.paths import ROOT

RESULTS = ROOT / "reports" / "ai" / "occupation_model_study.json"
OLD_MODEL_AGE = 180  # days


def word_model(texts: list[str], codes: np.ndarray, test_texts: list[str]) -> tuple:
    """Baseline: the average word pattern of each occupation (TF-IDF), no language model."""
    vectorizer = TfidfVectorizer(sublinear_tf=True, min_df=2)
    vectors = vectorizer.fit_transform(texts)
    names, positions = np.unique(codes, return_inverse=True)
    averages = np.stack([np.asarray(vectors[positions == i].mean(axis=0))[0] for i in range(len(names))])
    averages = normalize(averages)
    model = OccupationModel(names, averages, np.zeros(len(names)), {})
    return model, vectorizer.transform(test_texts)


def interval(new: np.ndarray, old: np.ndarray) -> list[float]:
    """95 % bootstrap interval for the difference between two models on the same ads."""
    differences = new.astype(float) - old.astype(float)
    rng = np.random.default_rng(0)
    means = [rng.choice(differences, len(differences)).mean() for _ in range(2000)]
    return [round(float(x), 4) for x in np.percentile(means, [2.5, 97.5])]


def main() -> None:
    connection, encoder = store.connect(), Encoder()
    last_day = date.fromisoformat(list(store.ads_per_day(connection))[-1])
    train, test = training.choose_ads(connection, last_day)
    test_codes = test["ssyk4"].to_numpy()
    test_vectors = training.vectors_for(connection, test, encoder, print)

    def train_on(ads) -> OccupationModel:
        vectors = training.vectors_for(connection, ads, encoder, print)
        return OccupationModel.train(vectors, ads["ssyk4"].to_numpy(), {})

    fresh = train_on(train)
    old_train, _ = training.choose_ads(connection, last_day - timedelta(days=OLD_MODEL_AGE))
    old = train_on(old_train)
    words, word_vectors = word_model(train["text"].tolist(), train["ssyk4"].to_numpy(), test["text"].tolist())

    # The official English names are short texts with a known answer, like a user's question.
    english = {code: name for code, name in load_occupation_names().items() if code in fresh.codes}
    english_vectors = encoder.encode(list(english.values()))

    hits = {name: {k: top_k_hits(model, vectors, test_codes, k) for k in (1, 5)}
            for name, model, vectors in [("fresh", fresh, test_vectors), ("old", old, test_vectors),
                                         ("words", words, word_vectors)]}
    results = {
        "test_ads": len(test),
        "last_day": last_day.isoformat(),
        **{name: {f"top_{k}": round(float(h.mean()), 4) for k, h in by_k.items()} for name, by_k in hits.items()},
        "fresh_minus_words_top_5": interval(hits["fresh"][5], hits["words"][5]),
        "fresh_minus_old_top_5": interval(hits["fresh"][5], hits["old"][5]),
        "fresh_minus_old_top_1": interval(hits["fresh"][1], hits["old"][1]),
        "english_names": {"names": len(english),
                          **training.examine(fresh, english_vectors, np.array(list(english)))},
    }
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
