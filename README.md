# Employee Performance Intelligence System

A Flask web app where HR can manage employees and KPIs, record monthly results,
see automatic performance scores, trends, department comparisons and KPI gaps,
and get a machine-learning prediction of each employee's next-month score.

**Features:** dashboard with a department filter and at-risk count · employee list with search,
sort and category filter · employee page with trend, department rank, best/worst month and
manager notes/goals · compare 2–4 employees on one chart · monthly results entry ·
CSV import (with a per-row error report) and CSV export · reports by month · ML predictions
with a comparison of two models and an at-risk list.

**Tech:** Python, Flask, SQLite, pandas, scikit-learn, Bootstrap, Chart.js

## How to run

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python seed.py        # loads sample data (WARNING: clears the database first)
python app.py         # open http://127.0.0.1:5050
python -m pytest      # run the tests
```

## How the score works

1. **KPI achievement** = actual ÷ target × 100, capped at 100%.
   For example, a target of 20 tasks with 15 done gives 75%.
   For "lower is better" KPIs (complaints, late arrivals) it is target ÷ actual × 100:
   at or under target is 100%; 4 complaints against a target of 2 gives 50%.
2. **Overall score** = the weighted average of all KPI achievements.
   A KPI with weight 30 counts three times as much as one with weight 10.
3. **Category:** 90 or more is Excellent, 75 or more is Good, 60 or more is Average,
   and anything below 60 is Needs Improvement.

## How the ML prediction works

- **Inputs:** the employee's score from two months ago and their score from last month.
- **Output:** their predicted score for next month.
- **Models:** Linear Regression and Random Forest from scikit-learn are both trained on the same
  75/25 train/test split. The one with the lower MAE (average error in points) makes the predictions.
  The page shows both models' MAE and R² side by side.
- **At risk:** an employee is flagged if their predicted score drops 5+ points, or lands in Needs Improvement.
- **Data needed:** the model trains only when there are 10 or more training rows.

## Outside data (API and web scraping)

The **External Data** page pulls in two outside sources. It needs an internet connection; the rest of the app does not.

- **Public holidays (API):** downloaded as JSON from the free date.nager.at REST API (no key). They are used to count
  the working days in each month, which also appears on the Reports page. Pakistan is not covered by this free API,
  so the default country is GB.
- **Working hours per country (scraping):** the first table on Wikipedia's
  "List of countries by average annual labor hours" page, read with BeautifulSoup. Shown as a world benchmark,
  with Pakistan highlighted.

Both follow Extract → Transform → Load: `fetch_*` downloads, `parse_*` cleans, and `database.save_*` stores the data
in one transaction. Network problems show a clear message instead of crashing.

## Files and where each course topic appears

| File | What it does | Course lab |
|---|---|---|
| `app.py` | Flask routes for every page | 14: application |
| `models.py` | `Person` (abstract), `Employee`, `Note`, `PerformanceCalculator` | 3: OOP |
| `utils.py` | logging, `InvalidDataError`, `@log_action` decorator, CSV generator | 2, 5 |
| `database.py` | SQLite tables (employees, KPIs, results, notes, holidays, working hours) and CRUD; transactions, upsert, cascade delete | 9: database |
| `seed.py` | ETL: reads CSV files, cleans them, skips bad rows, loads them into the DB | 10: ETL |
| `app.py` `/import` | CSV upload: checks columns and each row, saves good rows, reports bad ones | 10: ETL |
| `external_data.py` | holiday REST API (requests, JSON, timeout, error handling) and Wikipedia scraper (BeautifulSoup) | 8: API, 10: ETL, 11: scraping |
| `analytics.py` | pandas: scores, trends, department averages, KPI gaps, employee insights, comparisons | 12: analytics |
| `ml_model.py` | Linear Regression vs Random Forest, train/test split, evaluation, at-risk list | 13: ML |
| `tests/` | pytest unit tests | 6: testing |
| `data/` | sample CSV data: 30 employees, 6 departments, 8 KPIs, 24 months | |
| `data/make_sample_data.py` | regenerates the sample CSVs (fixed random seed) | |
| `app.log` | log file, created when the app runs | 5: logging |

`data/results.csv` ends with two bad rows on purpose (a bad month and a negative value).
They show the ETL step catching and skipping invalid data.
