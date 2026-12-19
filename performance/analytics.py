"""
Analytics with pandas (Lab 12: cleaning, statistics, visualization data).

Turns raw monthly KPI results into:
- a score per employee per month
- monthly trend (company average)
- department averages
- KPI gaps (where an employee is below target)
"""
import pandas as pd

from . import database as db
from .models import PerformanceCalculator as Calc

RESULT_COLUMNS = ["employee_id", "name", "department", "month",
                  "kpi_id", "kpi_name", "target", "weight", "lower_is_better", "actual"]
SCORE_COLUMNS = ["employee_id", "name", "department", "month", "score", "category"]


def load_results():
    """All results as a table, with an 'achievement' % column added."""
    df = pd.DataFrame(db.get_all_results(), columns=RESULT_COLUMNS)
    df[["target", "weight", "actual"]] = df[["target", "weight", "actual"]].astype(float)
    df["lower_is_better"] = df["lower_is_better"].fillna(0).astype(bool)
    df["achievement"] = achievement_column(df)
    return df


def achievement_column(df):
    """KPI achievement % for every row at once (VECTORIZED, Lab 7).
    Same rule as PerformanceCalculator.kpi_achievement, but pandas works on the
    whole column in one go instead of a Python loop over each row.
    (Bad values like negative results are already refused when data is entered.)"""
    normal = (df["actual"] / df["target"] * 100).clip(upper=100)
    # lower is better: 100% when at or under target, otherwise target / actual
    lower = (df["target"] / df["actual"] * 100).where(df["actual"] > df["target"], 100.0)
    return normal.where(~df["lower_is_better"], lower).astype(float)


def employee_scores(results):
    """One row per employee per month with their weighted score and category.
    VECTORIZED (Lab 7): weighted score = sum(achievement x weight) / sum(weight),
    worked out for every employee and month together with one groupby."""
    keys = ["employee_id", "name", "department", "month"]
    if results.empty:
        return pd.DataFrame(columns=SCORE_COLUMNS).astype({"score": float})
    table = results.assign(points=results["achievement"] * results["weight"])
    scores = table.groupby(keys, as_index=False)[["points", "weight"]].sum()
    scores["score"] = (scores["points"] / scores["weight"]).round(1)
    scores["category"] = scores["score"].map(Calc.category)
    return scores[SCORE_COLUMNS]


def monthly_trend(scores):
    """Average score of the whole company for each month."""
    trend = scores.groupby("month")["score"].mean().round(1)
    return {"labels": list(trend.index), "values": list(trend.values)}


def department_average(scores, month):
    """Average score of each department for one month."""
    data = scores[scores["month"] == month].groupby("department")["score"].mean().round(1)
    return {"labels": list(data.index), "values": list(data.values)}


def category_counts(scores, month):
    """How many employees are in each category for one month."""
    counts = scores[scores["month"] == month]["category"].value_counts()
    names = [name for _, name in Calc.CATEGORIES]
    return {"labels": names, "values": [int(counts.get(name, 0)) for name in names]}


def kpi_gaps(results, month, employee_id=None):
    """Rows where the employee missed the target in that month
    (achievement under 100%, works for both higher- and lower-is-better KPIs)."""
    data = results[(results["month"] == month) & (results["achievement"] < 100)]
    if employee_id is not None:
        data = data[data["employee_id"] == employee_id]
    data = data.assign(gap=(data["actual"] - data["target"]).abs().round(1),
                       achievement=data["achievement"].round(1))
    return data.sort_values("achievement").to_dict("records")


def weakest_kpis(results, month):
    """Average achievement for each KPI in a month, weakest first."""
    data = results[results["month"] == month].groupby("kpi_name")["achievement"].mean().round(1)
    return data.sort_values().to_dict()


def latest_scores(scores):
    """Each employee's most recent score (one row per employee)."""
    if scores.empty:
        return scores
    return scores.sort_values("month").groupby("employee_id").tail(1)


def employee_insights(scores, employee_id):
    """Extra facts for one employee: best/worst month, trend direction, department rank."""
    history = scores[scores["employee_id"] == employee_id].sort_values("month")
    if history.empty:
        return None
    best = history.loc[history["score"].idxmax()]
    worst = history.loc[history["score"].idxmin()]

    # Trend: compare the latest score with the score 3 months earlier
    values = list(history["score"])
    change = round(values[-1] - values[max(0, len(values) - 4)], 1)
    if change >= 2:
        trend = "up"
    elif change <= -2:
        trend = "down"
    else:
        trend = "flat"

    # Rank inside their department in the latest month
    latest = history.iloc[-1]
    same_month = scores[(scores["month"] == latest["month"]) & (scores["department"] == latest["department"])]
    ranked = list(same_month.sort_values("score", ascending=False)["employee_id"])
    return {
        "best_month": best["month"], "best_score": best["score"],
        "worst_month": worst["month"], "worst_score": worst["score"],
        "trend": trend, "trend_change": change,
        "average": round(history["score"].mean(), 1),
        "rank": ranked.index(employee_id) + 1, "rank_of": len(ranked),
        "department": latest["department"],
    }


def compare_chart(scores, employee_ids):
    """Score lines for a few employees, lined up on the same months (for the compare page)."""
    data = scores[scores["employee_id"].isin(employee_ids)]
    months = sorted(data["month"].unique())
    lines = []
    for emp_id in employee_ids:
        person = data[data["employee_id"] == emp_id].set_index("month")["score"]
        if person.empty:
            continue
        name = data[data["employee_id"] == emp_id]["name"].iloc[0]
        # None = no result that month (the chart leaves a gap)
        lines.append({"name": name, "values": [person.get(m) for m in months],
                      "average": round(person.mean(), 1), "latest": person.iloc[-1]})
    return {"labels": months, "lines": lines}


def weakest_kpi(results, employee_id):
    """The KPI this employee did worst on in their latest month (name, achievement %)."""
    data = results[results["employee_id"] == employee_id]
    if data.empty:
        return None
    data = data[data["month"] == data["month"].max()]
    row = data.loc[data["achievement"].idxmin()]
    return {"kpi": row["kpi_name"], "achievement": round(row["achievement"], 1)}
