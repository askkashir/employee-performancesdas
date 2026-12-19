"""
Machine learning (Lab 13: preprocessing, train/test split, evaluation).

Goal: predict an employee's score for NEXT month.

Idea: use the score from two months ago and last month as inputs,
and this month's score as the answer. The model learns how scores
usually move from month to month.

Two models are trained on the same data and tested on the same unseen rows:
- Linear Regression: draws the best straight-line rule
- Random Forest: many small decision trees that vote
The one with the smaller average error (MAE) is used for the predictions.
"""
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

from .models import PerformanceCalculator as Calc

FEATURES = ["two_months_ago", "last_month"]
MIN_ROWS = 10  # do not train on too little data
AT_RISK_DROP = 5  # a predicted drop of this many points or more = at risk


def build_dataset(scores):
    """Preprocessing: turn monthly scores into training rows.
    Each row = [score 2 months ago, score last month, score this month]."""
    rows = []
    for _, group in scores.sort_values("month").groupby("employee_id"):
        history = list(group["score"])
        for i in range(2, len(history)):
            rows.append([history[i - 2], history[i - 1], history[i]])
    return pd.DataFrame(rows, columns=FEATURES + ["this_month"])


def train_and_predict(scores):
    """Train the model, test it, and predict next month for every employee.
    Returns None if there is not enough data yet."""
    data = build_dataset(scores)
    if len(data) < MIN_ROWS:
        return None

    X = data[FEATURES]
    y = data["this_month"]

    # 75% of rows to train, 25% kept aside to test the model fairly
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42)

    # Train both models and test each on data they have never seen
    candidates = {
        "Linear Regression": LinearRegression(),
        "Random Forest": RandomForestRegressor(n_estimators=100, max_depth=5, random_state=42),
    }
    comparison = []
    for name, candidate in candidates.items():
        candidate.fit(X_train, y_train)
        test_predictions = candidate.predict(X_test)
        comparison.append({
            "name": name,
            "mae": round(mean_absolute_error(y_test, test_predictions), 2),
            "r2": round(r2_score(y_test, test_predictions), 2),
        })

    # Pick the model with the smallest average error
    best = min(comparison, key=lambda m: m["mae"])
    model = candidates[best["name"]]

    # Predict next month for each employee using their last two scores
    predictions = []
    for emp_id, group in scores.sort_values("month").groupby("employee_id"):
        history = list(group["score"])
        if len(history) < 2:
            continue
        inputs = pd.DataFrame([[history[-2], history[-1]]], columns=FEATURES)
        predicted = float(model.predict(inputs)[0])
        predicted = round(min(max(predicted, 0.0), 100.0), 1)  # keep between 0 and 100
        predictions.append({
            "employee_id": int(emp_id),
            "name": group["name"].iloc[-1],
            "department": group["department"].iloc[-1],
            "last_score": history[-1],
            "predicted": predicted,
            "change": round(predicted - history[-1], 1),
            "category": Calc.category(predicted),
        })

    return {
        "model": best["name"],
        "comparison": comparison,
        "mae": best["mae"],
        "r2": best["r2"],
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "predictions": sorted(predictions, key=lambda p: p["predicted"]),
    }


def at_risk(predictions):
    """Employees whose score is predicted to drop a lot, or to land in the lowest category."""
    lowest = Calc.CATEGORIES[-1][1]
    return [p for p in predictions if p["change"] <= -AT_RISK_DROP or p["category"] == lowest]
