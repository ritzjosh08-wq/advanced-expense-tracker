"""Data-science models built on scikit-learn and statsmodels.

* synthetic   - a seeded generator of realistic, multi-currency spending data
* categoriser - TF-IDF + logistic regression category prediction, cached with joblib,
                and a cross-validated model report against simpler baselines
* forecasting - next month's spending with 80% / 95% prediction intervals, chosen by a
                rolling backtest against a naive forecast
* anomalies   - IsolationForest over amount, merchant and timing features, with reasons
* personas    - KMeans spending personas learned from a synthetic population

The dependency-free models in app/ml.py remain as baselines and fallbacks for small data.
"""
