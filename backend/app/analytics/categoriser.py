"""Predict an expense's category from its note with TF-IDF features and logistic regression.

Features, from two TF-IDF vectorisers side by side:
* words and adjacent-word pairs ("uber", "uber_eats"); a multi-word merchant from the
  built-in list is learned only as a whole, so "national express" (Travel) does not teach
  that "express", as in "Tesco Express", means Travel;
* character 3-5-grams within words, which catch spellings a bank shortens or joins up
  ("SAINSBURYS S/MKT", "AMZNMKTPLACE").

Training data is the built-in merchant list (app.ml.SEED_EXAMPLES) plus the user's own
labelled expenses, which weigh six times as much. Each user's fitted model is saved with
joblib and reused until their labelled expenses change.
"""

import hashlib
import os
import tempfile
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline

from app import ml

MODEL_VERSION = 1  # bump to invalidate saved models after changing the features
SEED_WEIGHT = 1.0
USER_WEIGHT = 6.0  # the user's corrections should win after two or three examples
# Weak regularisation: notes are short and merchant names are distinctive. C=30 with user
# weight 6 lets three labelled examples of a new merchant pass the 0.5 confidence the app
# needs, while seed merchants stay above 0.9 (see notebooks/analysis.ipynb).
REGULARISATION_C = 30.0
# With no known word, only character n-grams speak: "AMZNMKTPLACE" scores 0.52 for Shopping,
# gibberish stays below 0.47.
CHAR_ONLY_MIN_CONFIDENCE = 0.5


def _tokens(item: list[str]) -> list[str]:
    """The word column is already tokenised (see _frame); module-level so joblib can save it."""
    return item


def _frame(texts: list[str | None], phrases: list[bool]) -> pd.DataFrame:
    """Two input columns: word tokens, and the text for character n-grams.

    Multi-word seed phrases give no character n-grams, for the same reason they give no
    single words: "national express" must not make "express" look like Travel.
    """
    words = [ml.phrase_tokens(t or "") if p else ml.tokenize(t) for t, p in zip(texts, phrases)]
    chars = [
        "" if p and len(ml.tokenize(t)) > 1 else (t or "").lower()
        for t, p in zip(texts, phrases)
    ]
    return pd.DataFrame({"words": words, "chars": chars})


def build_pipeline() -> Pipeline:
    features = ColumnTransformer(
        [
            ("words", TfidfVectorizer(analyzer=_tokens, sublinear_tf=True), "words"),
            (
                "chars",
                TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True),
                "chars",
            ),
        ]
    )
    model = LogisticRegression(C=REGULARISATION_C, max_iter=2000, random_state=0)
    return Pipeline([("features", features), ("model", model)])


def _seed_examples() -> list[tuple[str, str]]:
    return [(phrase, category) for category, phrases in ml.SEED_EXAMPLES.items() for phrase in phrases]


class TfidfCategoriser:
    """Same interface as ml.CategoryClassifier: predict_proba(text) and predict(text)."""

    def __init__(self, pipeline: Pipeline):
        self.pipeline = pipeline
        self.word_vocabulary = set(
            pipeline.named_steps["features"].named_transformers_["words"].vocabulary_
        )

    @classmethod
    def train(cls, user_examples: list[tuple[str | None, str]]) -> "TfidfCategoriser":
        seeds = _seed_examples()
        texts = [t for t, _ in seeds] + [t for t, _ in user_examples]
        labels = [c for _, c in seeds] + [c for _, c in user_examples]
        phrases = [True] * len(seeds) + [False] * len(user_examples)
        weights = [SEED_WEIGHT] * len(seeds) + [USER_WEIGHT] * len(user_examples)
        pipeline = build_pipeline()
        pipeline.fit(_frame(texts, phrases), labels, model__sample_weight=np.array(weights))
        return cls(pipeline)

    def predict_proba(self, text: str | None) -> list[tuple[str, float]]:
        """Categories with their probability, most likely first; [] when the note is unknown."""
        if not ml.tokenize(text):
            return []
        probabilities = self.pipeline.predict_proba(_frame([text], [False]))[0]
        ranked = sorted(
            zip(self.pipeline.classes_, probabilities.tolist()), key=lambda pair: -pair[1]
        )
        knows_a_word = any(token in self.word_vocabulary for token in ml.tokenize(text))
        if not knows_a_word and ranked[0][1] < CHAR_ONLY_MIN_CONFIDENCE:
            return []
        return [(str(category), probability) for category, probability in ranked]

    def predict(self, text: str | None) -> tuple[str | None, float]:
        ranked = self.predict_proba(text)
        return ranked[0] if ranked else (None, 0.0)

    def top_terms(self, per_category: int = 5) -> dict[str, list[str]]:
        """The word features that most raise each category's score (for the model report)."""
        words = self.pipeline.named_steps["features"].named_transformers_["words"]
        names = np.array(sorted(words.vocabulary_, key=words.vocabulary_.get))
        coefficients = self.pipeline.named_steps["model"].coef_[:, : len(names)]
        return {
            str(category): [
                names[i].replace("_", " ") for i in np.argsort(row)[::-1][:per_category]
            ]
            for category, row in zip(self.pipeline.classes_, coefficients)
        }


# ---------- Saving and reusing fitted models (joblib) ----------


def model_dir() -> Path:
    path = Path(os.getenv("MODEL_DIR") or Path(tempfile.gettempdir()) / "expense-tracker-models")
    path.mkdir(parents=True, exist_ok=True)
    return path


def fingerprint(user_examples: list[tuple[str | None, str]]) -> str:
    """Changes whenever the training data, the features or scikit-learn change."""
    digest = hashlib.sha256(f"{MODEL_VERSION}|{sklearn.__version__}".encode())
    for note, category in user_examples:
        digest.update(f"{note}\x1f{category}\x1e".encode())
    return digest.hexdigest()


def load_or_train(user_id: int, user_examples: list[tuple[str | None, str]]) -> TfidfCategoriser:
    """The user's saved model if their labelled data is unchanged; otherwise train and save."""
    path = model_dir() / f"categoriser-user-{user_id}.joblib"
    key = fingerprint(user_examples)
    try:
        saved_key, model = joblib.load(path)
        if saved_key == key:
            return model
    except Exception:  # noqa: BLE001 - missing, corrupt or from an older version: train again
        pass
    model = TfidfCategoriser.train(user_examples)
    temporary = path.with_suffix(f".{os.getpid()}.tmp")
    joblib.dump((key, model), temporary)
    os.replace(temporary, path)  # atomic: a reader never sees half a file
    return model


# ---------- Model report ----------

MIN_EXAMPLES_PER_CATEGORY = 3
MIN_EVALUATION_EXAMPLES = 15
MAX_FOLDS = 5


def _scores(truth: list[str], predicted: list[str]) -> dict:
    return {
        "accuracy": round(float(np.mean(np.array(truth) == np.array(predicted))), 3),
        "macro_f1": round(float(f1_score(truth, predicted, average="macro", zero_division=0)), 3),
        "weighted_f1": round(
            float(f1_score(truth, predicted, average="weighted", zero_division=0)), 3
        ),
    }


_REPORTS: dict[str, dict] = {}  # fingerprint -> report; labels rarely change between visits
_MAX_REPORTS = 64


def evaluate(user_examples: list[tuple[str | None, str]]) -> dict:
    """evaluate_uncached, remembered until the labelled examples change."""
    key = fingerprint(user_examples)
    if key not in _REPORTS:
        if len(_REPORTS) >= _MAX_REPORTS:
            _REPORTS.pop(next(iter(_REPORTS)))  # forget the oldest
        _REPORTS[key] = evaluate_uncached(user_examples)
    return _REPORTS[key]


def evaluate_uncached(user_examples: list[tuple[str | None, str]]) -> dict:
    """Stratified k-fold cross-validation on the user's labelled expenses.

    Each fold trains on the built-in merchant list plus the other folds and predicts the
    held-out fold, for three models: this one, the previous Naive Bayes model, and always
    guessing the most common category. Categories with fewer than 3 examples are left out
    (they cannot be split across folds) and listed.
    """
    examples = [(note, category) for note, category in user_examples if ml.tokenize(note)]
    counts = Counter(category for _, category in examples)
    excluded = sorted(c for c, n in counts.items() if n < MIN_EXAMPLES_PER_CATEGORY)
    examples = [(n, c) for n, c in examples if c not in excluded]
    kept = Counter(c for _, c in examples)
    if len(examples) < MIN_EVALUATION_EXAMPLES or len(kept) < 2:
        return {
            "status": "not_enough_data",
            "message": (
                f"Label at least {MIN_EVALUATION_EXAMPLES} expenses with notes, in two or more "
                f"categories with {MIN_EXAMPLES_PER_CATEGORY}+ each, to measure accuracy."
            ),
            "examples": len(examples),
            "excluded_categories": excluded,
        }

    notes = np.array([n for n, _ in examples], dtype=object)
    truth = np.array([c for _, c in examples], dtype=object)
    folds = StratifiedKFold(n_splits=min(MAX_FOLDS, min(kept.values())), shuffle=True, random_state=0)
    predictions = {"tfidf_logreg": [None] * len(examples), "naive_bayes": [None] * len(examples),
                   "most_common": [None] * len(examples)}
    for train, test in folds.split(notes, truth):
        train_examples = list(zip(notes[train], truth[train]))
        tfidf = TfidfCategoriser.train(train_examples)
        bayes = ml.CategoryClassifier.train(train_examples)
        majority = Counter(truth[train]).most_common(1)[0][0]
        for i in test:
            predictions["tfidf_logreg"][i] = tfidf.predict(notes[i])[0] or "(no guess)"
            predictions["naive_bayes"][i] = bayes.predict(notes[i])[0] or "(no guess)"
            predictions["most_common"][i] = majority

    labels = sorted(kept)
    truth_list = truth.tolist()
    main = predictions["tfidf_logreg"]
    report = classification_report(truth_list, main, labels=labels, output_dict=True, zero_division=0)
    final_model = TfidfCategoriser.train(examples)
    return {
        "status": "ok",
        "examples": len(examples),
        "folds": folds.get_n_splits(),
        "excluded_categories": excluded,
        "models": [
            {"name": "TF-IDF + logistic regression", "key": "tfidf_logreg", **_scores(truth_list, main)},
            {"name": "Naive Bayes (previous model)", "key": "naive_bayes",
             **_scores(truth_list, predictions["naive_bayes"])},
            {"name": "Always the most common category", "key": "most_common",
             **_scores(truth_list, predictions["most_common"])},
        ],
        "per_category": [
            {
                "category": label,
                "precision": round(report[label]["precision"], 3),
                "recall": round(report[label]["recall"], 3),
                "f1": round(report[label]["f1-score"], 3),
                "support": int(report[label]["support"]),
            }
            for label in labels
        ],
        # Predictions the matrix has no column for: no guess, or a category the user
        # has not labelled (from the built-in merchant list).
        "other_predictions": sum(p not in kept for p in main),
        "confusion": {
            "labels": labels,
            "matrix": confusion_matrix(truth_list, main, labels=labels).tolist(),
        },
        "top_terms": {c: t for c, t in final_model.top_terms().items() if c in kept},
    }
