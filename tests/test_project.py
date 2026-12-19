"""
Unit tests (Lab 6: pytest).  Run with:  python -m pytest
"""
import io

import pandas as pd
import pytest

from performance import analytics
from performance import database as db
from performance import external_data
from performance import ml_model
from app import app
from performance.models import Employee, Note, PerformanceCalculator as Calc, Person
from performance.utils import InvalidDataError, clean_result_row, to_number


# ---------- Scoring ----------
def test_achievement_is_percent_of_target():
    assert Calc.kpi_achievement(15, 20) == 75


def test_achievement_is_capped_at_100():
    assert Calc.kpi_achievement(30, 20) == 100


def test_zero_target_raises_error():
    with pytest.raises(InvalidDataError):
        Calc.kpi_achievement(10, 0)


def test_negative_result_raises_error():
    with pytest.raises(InvalidDataError):
        Calc.kpi_achievement(-1, 10)


def test_weighted_score():
    # 100% with weight 3 and 50% with weight 1 -> (300 + 50) / 4 = 87.5
    assert Calc.weighted_score([(100, 3), (50, 1)]) == 87.5


def test_weighted_score_with_no_weight_raises_error():
    with pytest.raises(InvalidDataError):
        Calc.weighted_score([])


@pytest.mark.parametrize("score, expected", [
    (95, "Excellent"), (90, "Excellent"), (80, "Good"),
    (60, "Average"), (59.9, "Needs Improvement"), (0, "Needs Improvement"),
])
def test_categories(score, expected):
    assert Calc.category(score) == expected


# ---------- Classes ----------
def test_person_is_abstract():
    with pytest.raises(TypeError):
        Person("Ali", "ali@x.com")


def test_employee_needs_name_and_department():
    with pytest.raises(InvalidDataError):
        Employee("", "IT")
    with pytest.raises(InvalidDataError):
        Employee("Ali", "")


def test_employee_summary():
    assert Employee("Ali", "IT", "Engineer").summary() == "Ali - Engineer, IT"


def test_to_number_rejects_text():
    with pytest.raises(InvalidDataError):
        to_number("abc", "Target")


# ---------- Database (uses a temporary database file) ----------
@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.create_tables()


def test_employee_crud(temp_db):
    emp_id = db.add_employee(Employee("Sara", "HR", "Officer", "sara@x.com"))
    assert db.get_employee(emp_id)["name"] == "Sara"

    db.update_employee(emp_id, Employee("Sara Malik", "HR", "Manager", "sara@x.com"))
    assert db.get_employee(emp_id)["position"] == "Manager"

    db.delete_employee(emp_id)
    assert db.get_employee(emp_id) is None


def test_saving_results_twice_replaces_them(temp_db):
    emp_id = db.add_employee(Employee("Sara", "HR"))
    kpi_id = db.add_kpi("Tasks", 20, 1)
    db.save_monthly_results(emp_id, "2026-01", {kpi_id: 10})
    db.save_monthly_results(emp_id, "2026-01", {kpi_id: 18})
    results = db.get_all_results()
    assert len(results) == 1 and results[0]["actual"] == 18


# ---------- Machine learning ----------
def make_scores(months):
    rows = []
    for emp in range(1, 6):
        for m in range(months):
            rows.append({"employee_id": emp, "name": f"E{emp}", "department": "IT",
                         "month": f"2026-{m + 1:02d}", "score": 50 + emp * 5 + m})
    return pd.DataFrame(rows)


def test_ml_needs_enough_data():
    assert ml_model.train_and_predict(make_scores(2)) is None


def test_ml_predicts_every_employee_within_0_to_100():
    result = ml_model.train_and_predict(make_scores(8))
    assert len(result["predictions"]) == 5
    assert all(0 <= p["predicted"] <= 100 for p in result["predictions"])


# ---------- Lower-is-better KPIs ----------
def test_lower_is_better_met_when_at_or_under_target():
    assert Calc.kpi_achievement(1, 2, lower_is_better=True) == 100
    assert Calc.kpi_achievement(0, 2, lower_is_better=True) == 100


def test_lower_is_better_drops_when_over_target():
    assert Calc.kpi_achievement(4, 2, lower_is_better=True) == 50


# ---------- CSV row cleaning ----------
def test_clean_result_row_accepts_good_row():
    row = {"employee_id": "3", "kpi_id": "2", "month": "2026-05", "actual": "17.5"}
    assert clean_result_row(row) == (3, 2, "2026-05", 17.5)


@pytest.mark.parametrize("field, value", [
    ("employee_id", "abc"), ("month", "2026-13"), ("month", "May"), ("actual", "-4"), ("actual", "lots"),
])
def test_clean_result_row_rejects_bad_values(field, value):
    row = {"employee_id": "3", "kpi_id": "2", "month": "2026-05", "actual": "10"}
    row[field] = value
    with pytest.raises(InvalidDataError):
        clean_result_row(row)


# ---------- Notes ----------
@pytest.mark.parametrize("text, kind, date", [
    ("", "Note", "2026-01-01"), ("x" * 501, "Note", "2026-01-01"),
    ("ok", "Wish", "2026-01-01"), ("ok", "Note", "01/01/2026"),
])
def test_note_validation(text, kind, date):
    with pytest.raises(InvalidDataError):
        Note(text, kind, date)


def test_notes_crud_and_cascade_delete(temp_db):
    emp_id = db.add_employee(Employee("Sara", "HR"))
    note_id = db.add_note(emp_id, Note("Improve quality", "Goal", "2026-01-05"))
    assert db.get_notes(emp_id)[0]["kind"] == "Goal"
    db.update_note(note_id, Note("Improve quality to 90", "Goal", "2026-01-06"))
    assert db.get_note(note_id)["text"] == "Improve quality to 90"
    db.delete_employee(emp_id)  # deleting the employee removes their notes
    assert db.get_note(note_id) is None


# ---------- Analytics ----------
def test_employee_insights():
    info = analytics.employee_insights(make_scores(6), 2)
    assert info["best_month"] == "2026-06" and info["worst_month"] == "2026-01"
    assert info["trend"] == "up"
    assert info["rank"] == 4 and info["rank_of"] == 5  # employee 5 is top, 1 is bottom


def test_compare_chart_has_one_line_per_employee():
    chart = analytics.compare_chart(make_scores(4), [1, 3])
    assert len(chart["labels"]) == 4
    assert [line["name"] for line in chart["lines"]] == ["E1", "E3"]


# ---------- ML model comparison and at-risk ----------
def test_ml_compares_two_models_and_uses_the_best():
    result = ml_model.train_and_predict(make_scores(8))
    names = [m["name"] for m in result["comparison"]]
    assert names == ["Linear Regression", "Random Forest"]
    best = min(result["comparison"], key=lambda m: m["mae"])
    assert result["model"] == best["name"]


def test_at_risk_flags_big_drops_and_low_scores():
    predictions = [
        {"name": "A", "change": -6, "category": "Good"},
        {"name": "B", "change": 2, "category": "Needs Improvement"},
        {"name": "C", "change": -1, "category": "Good"},
    ]
    assert [p["name"] for p in ml_model.at_risk(predictions)] == ["A", "B"]


# ---------- Web pages (Flask test client) ----------
@pytest.fixture
def client(temp_db):
    app.config["TESTING"] = True
    return app.test_client()


def test_csv_import_saves_good_rows_and_skips_bad(client):
    emp_id = db.add_employee(Employee("Sara", "HR"))
    kpi_id = db.add_kpi("Tasks", 20, 1)
    csv_text = (f"employee_id,kpi_id,month,actual\n{emp_id},{kpi_id},2026-01,15\n"
                f"{emp_id},{kpi_id},2026-13,15\n999,{kpi_id},2026-01,5\n")
    response = client.post("/import", data={"file": (io.BytesIO(csv_text.encode()), "r.csv")},
                           content_type="multipart/form-data")
    assert response.status_code == 200
    assert b"skipped 2" in response.data
    assert len(db.get_all_results()) == 1


def test_every_page_loads_on_an_empty_database(client):
    for url in ["/", "/employees", "/kpis", "/results", "/reports", "/predictions", "/external", "/compare", "/import"]:
        assert client.get(url).status_code == 200, url


# ---------- Outside data: API + web scraping (no internet needed: we test the parsing) ----------
SAMPLE_HTML = """<html><body><table class="wikitable">
<tr><th>Country</th><th>Working hours</th></tr>
<tr><th>Per worker</th><th>Per person</th></tr>
<tr><td>Pakistan</td><td>2,195</td></tr>
<tr><td>Germany</td><td>1,343</td></tr>
<tr><td>Nowhere</td><td></td></tr>
</table></body></html>"""


def test_parse_working_hours_cleans_numbers_and_skips_bad_rows():
    rows = external_data.parse_working_hours(SAMPLE_HTML)
    assert rows == [{"country": "Pakistan", "hours": 2195}, {"country": "Germany", "hours": 1343}]


def test_parse_working_hours_without_table_raises_error():
    with pytest.raises(external_data.ExternalDataError):
        external_data.parse_working_hours("<html><p>no table</p></html>")


def test_parse_holidays_keeps_good_dates_only():
    items = [{"date": "2026-12-25", "name": "Christmas Day"}, {"date": "not a date", "name": "X"}, {"name": "No date"}]
    assert external_data.parse_holidays(items, "GB") == [{"date": "2026-12-25", "name": "Christmas Day", "country": "GB"}]


def test_working_days_skips_weekends_and_holidays():
    # December 2026 has 23 weekdays; Christmas (Fri 25th) is a holiday -> 22
    assert external_data.working_days("2026-12", set()) == 23
    assert external_data.working_days("2026-12", {"2026-12-25"}) == 22


@pytest.mark.parametrize("year, country", [("2026", "G"), ("2026", "12"), ("abc", "GB"), ("1800", "GB")])
def test_holiday_input_is_checked(year, country):
    with pytest.raises(InvalidDataError):
        external_data.check_holiday_input(year, country)


def test_fetch_holidays_route_saves_to_database(client, monkeypatch):
    # Replace the real internet call with a fake one
    monkeypatch.setattr(external_data, "fetch_holidays",
                        lambda year, country: [{"date": "2026-12-25", "name": "Christmas Day", "country": country}])
    response = client.post("/external/holidays", data={"year": "2026", "country": "gb"}, follow_redirects=True)
    assert b"Downloaded 1 public holidays" in response.data
    assert db.get_holidays("GB")[0]["name"] == "Christmas Day"


def test_scrape_route_shows_error_when_offline(client, monkeypatch):
    def offline():
        raise external_data.ExternalDataError("Could not connect.")
    monkeypatch.setattr(external_data, "scrape_working_hours", offline)
    response = client.post("/external/hours", follow_redirects=True)
    assert b"Could not connect." in response.data
    assert db.get_working_hours() == []


# ---------- Speed-up (Lab 7): the fast version must give the same answers ----------
def test_vectorized_achievement_matches_the_calculator():
    df = pd.DataFrame({"actual": [15, 30, 0, 1, 4, 2], "target": [20, 20, 20, 2, 2, 2],
                       "lower_is_better": [False, False, False, True, True, True]})
    expected = [Calc.kpi_achievement(a, t, low) for a, t, low in zip(df["actual"], df["target"], df["lower_is_better"])]
    assert list(analytics.achievement_column(df)) == pytest.approx(expected)


def test_benchmark_loop_and_vectorized_scores_agree():
    import benchmark
    raw = pd.DataFrame({"employee_id": [1, 1, 2, 2], "name": ["A", "A", "B", "B"], "department": ["IT"] * 4,
                        "month": ["2026-01"] * 4, "kpi_id": [1, 2, 1, 2], "kpi_name": ["T", "C"] * 2,
                        "target": [20.0, 2.0, 20.0, 2.0], "weight": [20.0, 10.0, 20.0, 10.0],
                        "lower_is_better": [False, True, False, True], "actual": [15.0, 4.0, 25.0, 1.0]})
    old = benchmark.scores_with_loops(raw).sort_values("employee_id").reset_index(drop=True)
    new = benchmark.scores_vectorized(raw).sort_values("employee_id").reset_index(drop=True)
    assert list(old["score"]) == list(new["score"]) == [66.7, 100.0]
    assert list(old["category"]) == list(new["category"])
