"""
Speed test (Lab 7: profiling and vectorization).

Run:  python benchmark.py      (needs the sample data: python seed.py)

What it does:
1. PROFILE the old, slow way of working out scores, to see where the time goes.
2. Time the OLD way (a Python loop over every row and every group)
   against the NEW way (pandas works on whole columns at once = "vectorized").
3. Check both ways give the SAME scores, so the speed-up did not break anything.
"""
import cProfile
import io
import pstats
import timeit

import pandas as pd

from performance import analytics
from performance import database as db
from performance.models import PerformanceCalculator as Calc

REPEATS = 5


# ---------------- BEFORE: the original loop version ----------------
def scores_with_loops(raw):
    """The way the project first did it: one Python call per row, then one per group."""
    df = raw.copy()
    df["achievement"] = [Calc.kpi_achievement(a, t, low)
                         for a, t, low in zip(df["actual"], df["target"], df["lower_is_better"])]
    rows = []
    for (emp_id, name, dept, month), group in df.groupby(["employee_id", "name", "department", "month"]):
        score = Calc.weighted_score(list(zip(group["achievement"], group["weight"])))
        rows.append({"employee_id": emp_id, "name": name, "department": dept,
                     "month": month, "score": score, "category": Calc.category(score)})
    return pd.DataFrame(rows)


# ---------------- AFTER: the vectorized version used by the app ----------------
def scores_vectorized(raw):
    df = raw.copy()
    df["achievement"] = analytics.achievement_column(df)
    return analytics.employee_scores(df)


def load_raw():
    """The results table without the achievement column (both versions start from here)."""
    df = analytics.load_results()
    return df.drop(columns="achievement")


def best_time(function, raw):
    """Run the function several times and keep the fastest run (less noise)."""
    return min(timeit.repeat(lambda: function(raw), number=1, repeat=REPEATS))


def main():
    raw = load_raw()
    if raw.empty:
        print("No data. Run  python seed.py  first.")
        return
    print(f"Data: {len(raw)} result rows\n")

    # 1. Profile the slow version: which functions take the most time?
    profiler = cProfile.Profile()
    profiler.enable()
    scores_with_loops(raw)
    profiler.disable()
    report = io.StringIO()
    pstats.Stats(profiler, stream=report).strip_dirs().sort_stats("cumulative").print_stats(8)
    print("PROFILE of the loop version (top 8 by total time):")
    print("\n".join(line for line in report.getvalue().splitlines() if line.strip())[:2500])

    # 2. Before / after timing
    before = best_time(scores_with_loops, raw)
    after = best_time(scores_vectorized, raw)
    print("\nBEFORE / AFTER (best of %d runs)" % REPEATS)
    print(f"  Loop version:        {before * 1000:8.1f} ms")
    print(f"  Vectorized version:  {after * 1000:8.1f} ms")
    print(f"  Speed-up:            {before / after:8.1f} x faster")

    # 3. Same answers?
    old = scores_with_loops(raw).sort_values(["employee_id", "month"]).reset_index(drop=True)
    new = scores_vectorized(raw).sort_values(["employee_id", "month"]).reset_index(drop=True)
    biggest_gap = (old["score"] - new["score"]).abs().max()
    same_category = (old["category"] == new["category"]).mean() * 100
    print("\nSAME RESULTS?")
    print(f"  Scores compared:       {len(old)}")
    print(f"  Biggest score gap:     {biggest_gap:.2f} points")
    print(f"  Same category:         {same_category:.1f}% of scores")


if __name__ == "__main__":
    main()
