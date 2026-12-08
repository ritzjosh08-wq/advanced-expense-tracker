"""Spending personas: KMeans clusters learned from a synthetic population.

Each person (synthetic or real) is described by a few numbers that do not depend on their
currency or income level:
* the share of spending in each category,
* how much they spend a month (log of the GBP-equivalent amount),
* the share of discretionary purchases made at the weekend,
* how many purchases they make a month (log),
* the share of spending in a currency other than their own.

KMeans (k = 6) groups 300 synthetic people. Each cluster is named after the archetype most
of its members came from, so names are stable for a given seed. A real user is described
the same way, scaled with the same StandardScaler and assigned to the nearest centre.
"""

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import joblib
import sklearn
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from app.analytics import synthetic

CATEGORIES = ["Rent", "Utilities", "Food", "Transport", "Travel", "Entertainment", "Shopping", "Other"]
FIXED = {"Rent", "Utilities"}
CLUSTERS = 6
POPULATION = 300
SEED = 42
MIN_EXPENSES = 20
MIN_MONTHS = 2

FEATURES = [*(f"share_{c}" for c in CATEGORIES), "log_monthly_spend", "weekend_share",
            "log_purchases_per_month", "foreign_share"]


@dataclass
class Spend:
    """One expense, in what the persona features need."""

    expense_date: object  # date
    category: str
    amount_gbp: float
    foreign: bool = False


def _category(name: str) -> str:
    return name if name in CATEGORIES else "Other"


def describe(spends: list[Spend]) -> dict[str, float] | None:
    """The persona features for one person, or None with too little data."""
    months = {(s.expense_date.year, s.expense_date.month) for s in spends}
    if len(spends) < MIN_EXPENSES or len(months) < MIN_MONTHS:
        return None
    total = sum(s.amount_gbp for s in spends) or 1.0
    by_category = defaultdict(float)
    for s in spends:
        by_category[_category(s.category)] += s.amount_gbp
    flexible = [s for s in spends if s.category not in FIXED] or spends
    features = {f"share_{c}": by_category[c] / total for c in CATEGORIES}
    features["log_monthly_spend"] = math.log1p(total / len(months))
    features["weekend_share"] = sum(s.expense_date.weekday() >= 5 for s in flexible) / len(flexible)
    features["log_purchases_per_month"] = math.log1p(len(spends) / len(months))
    features["foreign_share"] = sum(s.amount_gbp for s in spends if s.foreign) / total
    return features


def _population_features(users: int, seed: int) -> tuple[np.ndarray, list[str]]:
    """One feature row per synthetic person, generated one person at a time to save memory."""
    rows, labels = [], []
    for user_id in range(users):
        archetype = synthetic.ARCHETYPES[user_id % len(synthetic.ARCHETYPES)]
        spends = [
            Spend(r["expense_date"], r["category"],
                  float(r["base_amount"]) / reference_rate(r["base_currency"]),
                  r["currency"] != r["base_currency"])
            for r in synthetic.generate_user(user_id, archetype, seed=seed)
        ]
        features = describe(spends)
        if features:
            rows.append([features[f] for f in FEATURES])
            labels.append(archetype.name)
    return np.array(rows), labels


@dataclass
class PersonaModel:
    scaler: StandardScaler
    kmeans: KMeans
    names: list[str]  # cluster index -> archetype name
    purity: list[float]  # share of each cluster's members from that archetype
    centres: list[dict[str, float]]  # each cluster's average features, unscaled
    silhouette: float

    def assign(self, features: dict[str, float]) -> int:
        vector = self.scaler.transform(np.array([[features[f] for f in FEATURES]]))
        return int(self.kmeans.predict(vector)[0])


def fit(users: int = POPULATION, seed: int = SEED, k: int = CLUSTERS) -> PersonaModel:
    matrix, labels = _population_features(users, seed)
    scaler = StandardScaler().fit(matrix)
    scaled = scaler.transform(matrix)
    kmeans = KMeans(n_clusters=k, n_init=10, random_state=0).fit(scaled)
    names, purity, centres = [], [], []
    for cluster in range(k):
        members = [labels[i] for i in np.flatnonzero(kmeans.labels_ == cluster)]
        name, count = Counter(members).most_common(1)[0]
        names.append(name)
        purity.append(round(count / len(members), 3))
        centre = matrix[kmeans.labels_ == cluster].mean(axis=0)
        centres.append(dict(zip(FEATURES, centre.tolist())))
    return PersonaModel(scaler, kmeans, names, purity, centres,
                        round(float(silhouette_score(scaled, kmeans.labels_)), 3))


# The Docker image fits the model once at build time (python -m app.analytics.personas)
# so a small server never has to; the file is ignored if it came from another version.
SAVED_MODEL = Path(__file__).with_name("personas.joblib")


def _version() -> str:
    return f"{POPULATION}|{SEED}|{CLUSTERS}|{FEATURES}|{sklearn.__version__}"


def save_default(path: Path = SAVED_MODEL) -> None:
    joblib.dump((_version(), fit()), path)


@lru_cache(maxsize=1)
def default_model() -> PersonaModel:
    """The saved model if it matches this code, otherwise fitted once per process."""
    try:
        version, model = joblib.load(SAVED_MODEL)
        if version == _version():
            return model
    except Exception:  # noqa: BLE001 - missing or unreadable: fit instead
        pass
    return fit()


def reference_rate(currency: str) -> float:
    """Units of `currency` per GBP from the generator's fixed rates (1 when unknown)."""
    return synthetic.REFERENCE_RATES.get(currency, 1.0)


def _percent(value: float) -> str:
    return f"{value * 100:.0f}%"


def persona(spends: list[Spend]) -> dict:
    """The user's persona, with the traits that set it apart, compared with typical members."""
    features = describe(spends)
    if features is None:
        return {
            "status": "not_enough_data",
            "message": f"Add at least {MIN_EXPENSES} expenses over {MIN_MONTHS} months to see "
                       "your spending persona.",
        }
    model = default_model()
    cluster = model.assign(features)
    name = model.names[cluster]
    centre = model.centres[cluster]
    traits = [
        {"label": f"{c} share of spending", "you": _percent(features[f"share_{c}"]),
         "typical": _percent(centre[f"share_{c}"])}
        for c in CATEGORIES
        if max(features[f"share_{c}"], centre[f"share_{c}"]) >= 0.05
    ]
    traits.sort(key=lambda t: -float(t["typical"].rstrip("%")))
    traits = traits[:4] + [
        {"label": "Weekend share of everyday purchases", "you": _percent(features["weekend_share"]),
         "typical": _percent(centre["weekend_share"])},
        {"label": "Purchases a month", "you": f"{math.expm1(features['log_purchases_per_month']):.0f}",
         "typical": f"{math.expm1(centre['log_purchases_per_month']):.0f}"},
        {"label": "Spent in other currencies", "you": _percent(features["foreign_share"]),
         "typical": _percent(centre["foreign_share"])},
    ]
    return {
        "status": "ok",
        "persona": name,
        "description": synthetic.ARCHETYPE_BY_NAME[name].description,
        "traits": traits,
        "model": {"clusters": CLUSTERS, "population": POPULATION,
                  "silhouette": model.silhouette, "purity": model.purity[cluster]},
    }


if __name__ == "__main__":
    # Import the module by name so the saved classes point at app.analytics.personas,
    # not at __main__, or the server could not load the file.
    from app.analytics import personas as module

    module.save_default()
    print(f"Saved the persona model to {module.SAVED_MODEL}")
