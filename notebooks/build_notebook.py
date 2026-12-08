"""Build and run analysis.ipynb (python notebooks/build_notebook.py, with backend's venv).

The notebook is generated from this script so its code stays reviewable in a diff;
the executed .ipynb, with outputs, is committed next to it.
"""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
cells: list = []


def md(text: str) -> None:
    cells.append(nbformat.v4.new_markdown_cell(text.strip()))


def code(text: str) -> None:
    cells.append(nbformat.v4.new_code_cell(text.strip()))


md("""
# Expense tracker: data-science analysis

This notebook measures the four models behind the app's insights, on a **synthetic,
multi-currency dataset** (real users' data never leaves the app). Every number is
reproducible: the generator and all models are seeded.

1. The dataset
2. Category prediction: TF-IDF + logistic regression vs Naive Bayes vs a baseline
3. Forecasting: rolling-origin backtest against a naive forecast
4. Anomaly detection: IsolationForest vs the robust z-score rule
5. Spending personas: choosing *k* for KMeans

Rebuild with `backend/venv/bin/python notebooks/build_notebook.py`.
""")

code("""
import sys
from collections import Counter
from datetime import date

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, "../backend")
from app import ml
from app.analytics import anomalies, categoriser, forecasting, personas, synthetic

# Categorical palette (fixed order) and text inks.
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
plt.rcParams.update({
    "figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#999999", "axes.labelcolor": "#191919", "text.color": "#191919",
    "xtick.color": "#666666", "ytick.color": "#666666", "axes.grid": True,
    "grid.color": "#e6e6e6", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.prop_cycle": plt.cycler(color=PALETTE), "font.size": 10,
})
pd.set_option("display.precision", 3)
""")

md("""
## 1. The dataset

`app/analytics/synthetic.py` simulates people from six spending archetypes. Each person
has a home currency (GBP, EUR, USD or INR), trips abroad paid in the local currency, and a
few one-off large purchases flagged `is_anomaly` so anomaly detection can be scored.
""")

code("""
df = pd.DataFrame(synthetic.generate_population(users=300, months=12, seed=42))
df["base_amount"] = df["base_amount"].astype(float)
df["gbp"] = df["base_amount"] / df["base_currency"].map(synthetic.REFERENCE_RATES)
df["month"] = pd.to_datetime(df["expense_date"]).dt.to_period("M")
print(f"{len(df):,} expenses, {df.user_id.nunique()} people, {df.month.nunique()} months")
print(f"{(df.currency != df.base_currency).mean():.1%} paid in a foreign currency; "
      f"{df.is_anomaly.mean():.2%} planted anomalies")
df.head()
""")

code("""
monthly = df.groupby(["archetype", "user_id", "month"]).gbp.sum().groupby("archetype").median()
shares = (df.pivot_table(index="archetype", columns="category", values="gbp", aggfunc="sum")
            .fillna(0))
shares = shares.div(shares.sum(axis=1), axis=0)

fig, (left, right) = plt.subplots(1, 2, figsize=(11, 3.6), gridspec_kw={"width_ratios": [1, 1.6]})
monthly.sort_values().plot.barh(ax=left, color=PALETTE[0], width=0.6)
left.set(title="Median monthly spending (GBP)", xlabel="", ylabel="")
order = ["Rent", "Utilities", "Food", "Transport", "Travel", "Entertainment", "Shopping"]
shares.loc[monthly.sort_values().index, order].plot.barh(stacked=True, ax=right, width=0.6, edgecolor="white", linewidth=1)
right.set(title="Share of spending by category", xlabel="", ylabel="")
right.legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.08), frameon=False)
right.set_yticklabels([])
plt.tight_layout()
""")

code("""
pd.crosstab(df.base_currency, df.currency, normalize="index").round(3)
""")

md("""
## 2. Category prediction

Bank statements rarely say "Sainsbury's": they say `SAINSBURYS S/MKT 2041 LEEDS` or
`CARD PAYMENT TO AMAZON`. `synthetic.bank_style` rewrites notes that way. We sample 600
labelled expenses and run the same stratified 5-fold cross-validation the app's
`/ml/model-report` endpoint runs on a user's own labels. Each fold trains on the built-in
merchant list plus the other folds.
""")

code("""
rng = np.random.default_rng(0)
sample = df.sample(600, random_state=0)
examples = [(synthetic.bank_style(n, rng), c) for n, c in zip(sample.note, sample.category)]
print(*[n for n, _ in examples[:6]], sep="\\n")
report = categoriser.evaluate(examples)
pd.DataFrame(report["models"]).drop(columns="key").set_index("name")
""")

code("""
labels = report["confusion"]["labels"]
matrix = np.array(report["confusion"]["matrix"])
normalised = matrix / matrix.sum(axis=1, keepdims=True)
fig, ax = plt.subplots(figsize=(5.6, 4.6))
ax.imshow(normalised, cmap="Blues", vmin=0, vmax=1)
ax.grid(False)
ax.set_xticks(range(len(labels)), labels, rotation=40, ha="right")
ax.set_yticks(range(len(labels)), labels)
for i in range(len(labels)):
    for j in range(len(labels)):
        if matrix[i, j]:
            ax.text(j, i, matrix[i, j], ha="center", va="center", fontsize=8,
                    color="white" if normalised[i, j] > 0.6 else "#191919")
ax.set(xlabel="Predicted", ylabel="Actual", title="TF-IDF + logistic regression, 5-fold CV")
plt.tight_layout()
""")

code("""
pd.DataFrame(report["per_category"]).set_index("category")
""")

code("""
model = categoriser.TfidfCategoriser.train([])
pd.Series({c: ", ".join(t) for c, t in model.top_terms(6).items()}, name="strongest words")
""")

md("""
**How sure must the app be?** The expense form fills the category in only above 50%
confidence. Below, the share of held-out notes the model is confident about, and how
often it is right when it is.
""")

code("""
train, test = examples[:400], examples[400:]
fitted = categoriser.TfidfCategoriser.train(train)
predictions = [fitted.predict(n) for n, _ in test]
rows = []
for threshold in (0.3, 0.5, 0.7, 0.9):
    chosen = [(p, c) for (p, conf), (_, c) in zip(predictions, test) if p and conf >= threshold]
    rows.append({"threshold": threshold, "coverage": len(chosen) / len(test),
                 "accuracy": np.mean([p == c for p, c in chosen])})
pd.DataFrame(rows).set_index("threshold")
""")

md("""
## 3. Forecasting next month's spending

For every synthetic person with 24 months of history we run the app's rolling-origin
backtest: fit on the months before each origin and forecast **two months ahead** (the
app forecasts next month while the current month is still running). Models: a 6-month
OLS trend, a 6-month average, and damped Holt exponential smoothing (statsmodels ETS),
compared with a naive forecast that repeats the last full month.
""")

code("""
TODAY = date(2026, 12, 8)
results = []
histories = {}
for user_id in range(0, 300, 5):
    rows = synthetic.generate_user(user_id, synthetic.ARCHETYPES[user_id % 6], months=24, seed=42)
    by_month = Counter()
    for r in rows:
        by_month[r["expense_date"].strftime("%Y-%m")] += float(r["base_amount"])
    monthly_rows = [{"month": m, "total": t, "count": 1} for m, t in sorted(by_month.items())]
    histories[user_id] = monthly_rows
    test = forecasting.backtest(forecasting.full_months(monthly_rows, TODAY))
    scores = {m["method"]: m for m in test["models"]}
    results.append({"user_id": user_id, "archetype": rows[0]["archetype"], "chosen": test["chosen"],
                    **{f"mape_{k}": v["mape"] for k, v in scores.items()}, "skill": test["skill"]})
bt = pd.DataFrame(results)
summary = bt[[c for c in bt if c.startswith("mape_")]].mean().rename("mean MAPE (%)")
print(summary.round(1).to_string())
print(f"\\nChosen model wins: {bt.chosen.value_counts().to_dict()}")
print(f"Median skill vs naive: {bt.skill.median():.2f} "
      f"(share of the naive forecast's error removed); better than naive for "
      f"{(bt.skill > 0).mean():.0%} of people")
""")

code("""
bt.groupby("archetype")[["mape_trend", "mape_average", "mape_ets", "mape_naive", "skill"]].mean()
""")

code("""
user = 25  # a foodie (25 % 6 == 1)
result = forecasting.forecast(histories[user], TODAY)
values = forecasting.full_months(histories[user], TODAY)
months = pd.period_range(end="2026-11", periods=len(values), freq="M")
fig, ax = plt.subplots(figsize=(9, 3.4))
ax.plot(months.to_timestamp(), values, color=PALETTE[0], linewidth=2, label="Monthly spending")
target = pd.Period(result["month"], "M").to_timestamp()
for key, alpha in (("interval_95", 0.15), ("interval_80", 0.3)):
    lo, hi = float(result[key]["lower"]), float(result[key]["upper"])
    ax.fill_between([target - pd.Timedelta(days=10), target + pd.Timedelta(days=10)], lo, hi,
                    color=PALETTE[1], alpha=alpha, linewidth=0,
                    label=f"{key[-2:]}% interval")
ax.plot(target, float(result["predicted"]), "o", color=PALETTE[1], markersize=8,
        label=f"Forecast ({result['method']})")
ax.set(title=f"Forecast for {result['month']}", ylabel="GBP")
ax.legend(frameon=False, fontsize=8, loc="upper left")
plt.tight_layout()
""")

md("""
## 4. Anomaly detection

The planted anomalies are one-off purchases 6-15x a person's usual amount for the
category. We score the app's IsolationForest (amount, ratio to the category median,
robust z-score, merchant familiarity, foreign currency) against the earlier robust
z-score rule, per person, on 60 people.
""")

code("""
def score(find, people=range(60)):
    tp = fp = fn = 0
    for user_id in people:
        rows = synthetic.generate_user(user_id, synthetic.ARCHETYPES[user_id % 6], seed=42)
        items = [anomalies.Item(i, r["category"], r["base_amount"], r["note"], r["currency"],
                                r["base_currency"]) for i, r in enumerate(rows)]
        flagged = set(find(items))
        truth = {i for i, r in enumerate(rows) if r["is_anomaly"]}
        tp, fp, fn = tp + len(flagged & truth), fp + len(flagged - truth), fn + len(truth - flagged)
    precision, recall = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
    return {"precision": precision, "recall": recall, "f1": 2 * precision * recall / (precision + recall)}

forest = lambda items: [f.expense_id for f in anomalies.find(items)]
robust = lambda items: [r.expense_id for r in ml.find_anomalies(
    [(i.expense_id, i.category, i.amount) for i in items])]
pd.DataFrame({"IsolationForest": score(forest), "Robust z-score": score(robust)}).T
""")

code("""
rows = []
default = anomalies.CONTAMINATION
for contamination in (0.005, 0.01, 0.02, 0.03, 0.05):
    anomalies.CONTAMINATION = contamination
    rows.append({"contamination": contamination, **score(forest)})
anomalies.CONTAMINATION = default
sweep = pd.DataFrame(rows).set_index("contamination")
ax = sweep[["precision", "recall"]].plot(marker="o", figsize=(6, 3), linewidth=2)
ax.set(title="IsolationForest: share of expenses allowed to be outliers", ylim=(0, 1.05))
ax.legend(frameon=False)
sweep
""")

md("""
## 5. Spending personas

Each person becomes 12 numbers that do not depend on currency: category shares, log
monthly spend, weekend share, purchases a month and foreign-currency share. We
standardise them and look at KMeans inertia (the elbow) and the silhouette score for
k = 2-10.
""")

code("""
matrix, people = personas._population_features(300, 42)
scaled = personas.StandardScaler().fit_transform(matrix)
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
ks = range(2, 11)
fits = [KMeans(n_clusters=k, n_init=10, random_state=0).fit(scaled) for k in ks]
fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3))
a.plot(ks, [f.inertia_ for f in fits], marker="o", color=PALETTE[0], linewidth=2)
a.set(title="Inertia (elbow)", xlabel="k")
b.plot(ks, [silhouette_score(scaled, f.labels_) for f in fits], marker="o", color=PALETTE[2], linewidth=2)
b.set(title="Silhouette", xlabel="k")
plt.tight_layout()
""")

code("""
model = personas.fit()
print(f"k=6 silhouette {model.silhouette}")
pd.DataFrame(model.centres, index=model.names)[[
    "share_Rent", "share_Food", "share_Transport", "share_Travel", "share_Shopping",
    "log_monthly_spend", "weekend_share", "foreign_share"]].assign(purity=model.purity)
""")

md("""
## Conclusions and limits

* **Categories.** On statement-style notes, TF-IDF + logistic regression reaches about
  99% accuracy and 0.83 macro-F1 in 5-fold cross-validation, ahead of the earlier Naive
  Bayes model (0.80 macro-F1) and far ahead of always guessing the most common category
  (0.08). The character n-grams are what make `TFL*560022` or `SAINSBURYS S/MKT` work.
  *Caveat:* the synthetic merchants overlap the built-in merchant list, so these scores are
  optimistic; rare categories (Travel, 6 examples) show the real weakness. The app's
  `/ml/model-report` runs the same evaluation on each user's own labels, which is the
  honest number.
* **Forecasting.** Two months ahead, damped Holt (ETS) and the 6-month average both reach
  about 10% MAPE against 12% for the naive forecast; the plain trend line overreacts
  (14%). Choosing per person by backtest beats naive for 88% of people, with a median
  error reduction of 23%. The app therefore reports the chosen model, its backtest, and
  statsmodels' 80% / 95% prediction intervals instead of a single number.
* **Anomalies.** The IsolationForest more than doubles precision over the robust z-score
  rule (0.45 vs 0.17) while keeping 96% recall. Allowing 0.5% outliers would raise F1
  further, but on a typical 200-expense account it can hide the second of two real
  one-offs, so the app uses 1% and adds a 1.5x-the-usual-amount gate. Every flag carries
  its reasons (ratio, largest in category, first payment to the merchant, foreign currency).
* **Personas.** Silhouette peaks at k = 6 (0.71), matching the six simulated archetypes,
  and every cluster is 100% one archetype. That is expected of simulated people, so
  personas are a friendly summary of spending shape, not a scientific claim about real
  users.
""")

notebook = nbformat.v4.new_notebook(cells=cells)
notebook.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
NotebookClient(notebook, timeout=600, resources={"metadata": {"path": str(HERE)}}).execute()
nbformat.write(notebook, HERE / "analysis.ipynb")
print("Wrote", HERE / "analysis.ipynb")
