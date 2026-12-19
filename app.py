"""
Employee Performance Intelligence System - Flask web app (Lab 14: application delivery).

Run:  python app.py   then open http://127.0.0.1:5050
"""
import csv
import io
import re
from datetime import date

import pandas as pd
from flask import Flask, Response, flash, redirect, render_template, request, url_for

from performance import analytics, config
from performance import database as db
from performance import external_data
from performance import ml_model
from performance.models import Employee, Note
from performance.models import PerformanceCalculator as Calc
from performance.utils import InvalidDataError, clean_result_row, logger, to_number

app = Flask(__name__)
app.secret_key = config.SECRET_KEY  # needed for flash messages
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # uploads bigger than 2 MB are refused

db.create_tables()


def load_scores():
    """Helper: raw results + calculated monthly scores."""
    results = analytics.load_results()
    return results, analytics.employee_scores(results)


# ---------------- Dashboard ----------------
@app.route("/")
def dashboard():
    results, scores = load_scores()
    departments = sorted(scores["department"].unique())
    department = request.args.get("department", "")
    if department:  # filter everything to one department
        results = results[results["department"] == department]
        scores = scores[scores["department"] == department]

    months = sorted(scores["month"].unique())
    latest = months[-1] if months else None
    latest_scores = scores[scores["month"] == latest].sort_values("score", ascending=False)

    if department:
        # Inside one department, the bar chart compares its employees
        bars = {"labels": list(latest_scores["name"]), "values": list(latest_scores["score"])}
    else:
        bars = analytics.department_average(scores, latest)

    stats = {
        "employees": scores["employee_id"].nunique() if department else len(db.get_employees()),
        "kpis": len(db.get_kpis()),
        "average": round(latest_scores["score"].mean(), 1) if not latest_scores.empty else 0,
        "top": latest_scores.iloc[0]["name"] if not latest_scores.empty else "-",
    }
    ml = ml_model.train_and_predict(scores)
    stats["at_risk"] = len(ml_model.at_risk(ml["predictions"])) if ml else 0
    return render_template(
        "dashboard.html",
        stats=stats,
        latest=latest,
        department=department,
        department_list=departments,
        trend=analytics.monthly_trend(scores),
        departments=bars,
        categories=analytics.category_counts(scores, latest),
        weakest=analytics.weakest_kpis(results, latest),
    )


# ---------------- Employees ----------------
SORT_OPTIONS = {"name": "Name", "department": "Department", "score_high": "Score (high to low)",
                "score_low": "Score (low to high)"}


@app.route("/employees")
def employees():
    search = request.args.get("q", "").strip()
    sort = request.args.get("sort", "name")
    category = request.args.get("category", "")

    # Add each employee's latest score and category to their row
    _, scores = load_scores()
    latest = {row["employee_id"]: row for row in analytics.latest_scores(scores).to_dict("records")}
    rows = db.get_employees(search)
    for row in rows:
        info = latest.get(row["id"])
        row["score"] = info["score"] if info else None
        row["category"] = info["category"] if info else None

    if category:
        rows = [r for r in rows if r["category"] == category]
    if sort == "department":
        rows.sort(key=lambda r: (r["department"], r["name"]))
    elif sort == "score_high":
        rows.sort(key=lambda r: -1 if r["score"] is None else r["score"], reverse=True)
    elif sort == "score_low":
        rows.sort(key=lambda r: 999 if r["score"] is None else r["score"])
    # default: already sorted by name by the database

    return render_template("employees.html", employees=rows, search=search, sort=sort,
                           sort_options=SORT_OPTIONS, category=category,
                           categories=[name for _, name in Calc.CATEGORIES])


@app.route("/compare")
def compare():
    all_employees = db.get_employees()
    try:
        chosen = [int(x) for x in request.args.getlist("ids")][:4]  # at most 4
    except ValueError:
        chosen = []
    _, scores = load_scores()
    chart = analytics.compare_chart(scores, chosen) if len(chosen) >= 2 else None
    return render_template("compare.html", employees=all_employees, chosen=chosen, chart=chart,
                           picked=len(request.args.getlist("ids")))


@app.route("/employees/add", methods=["GET", "POST"])
def add_employee():
    if request.method == "POST":
        try:
            employee = Employee(request.form["name"], request.form["department"],
                                request.form["position"], request.form["email"])
            db.add_employee(employee)
            flash(f"Employee {employee.name} added.", "success")
            return redirect(url_for("employees"))
        except InvalidDataError as error:
            flash(str(error), "danger")
    return render_template("employee_form.html", employee=request.form, title="Add Employee")


@app.route("/employees/<int:emp_id>/edit", methods=["GET", "POST"])
def edit_employee(emp_id):
    row = db.get_employee(emp_id)
    if not row:
        flash("Employee not found.", "danger")
        return redirect(url_for("employees"))
    if request.method == "POST":
        try:
            employee = Employee(request.form["name"], request.form["department"],
                                request.form["position"], request.form["email"])
            db.update_employee(emp_id, employee)
            flash("Employee updated.", "success")
            return redirect(url_for("employee_detail", emp_id=emp_id))
        except InvalidDataError as error:
            flash(str(error), "danger")
            row = request.form
    return render_template("employee_form.html", employee=row, title="Edit Employee")


@app.route("/employees/<int:emp_id>/delete", methods=["POST"])
def delete_employee(emp_id):
    db.delete_employee(emp_id)
    flash("Employee, their results and notes deleted.", "success")
    return redirect(url_for("employees"))


@app.route("/employees/<int:emp_id>")
def employee_detail(emp_id):
    row = db.get_employee(emp_id)
    if not row:
        flash("Employee not found.", "danger")
        return redirect(url_for("employees"))
    employee = Employee.from_row(row)

    results, scores = load_scores()
    history = scores[scores["employee_id"] == emp_id].sort_values("month")
    latest = history["month"].iloc[-1] if not history.empty else None

    # Latest month KPI breakdown for this employee
    breakdown = results[(results["employee_id"] == emp_id) & (results["month"] == latest)]
    breakdown = breakdown.assign(achievement=breakdown["achievement"].round(1)).to_dict("records")

    # ML prediction for this employee (if there is enough data)
    ml = ml_model.train_and_predict(scores)
    prediction = None
    if ml:
        prediction = next((p for p in ml["predictions"] if p["employee_id"] == emp_id), None)

    return render_template(
        "employee_detail.html",
        employee=employee,
        history=history.to_dict("records"),
        chart={"labels": list(history["month"]), "values": list(history["score"])},
        latest=latest,
        breakdown=breakdown,
        prediction=prediction,
        insights=analytics.employee_insights(scores, emp_id),
        notes=db.get_notes(emp_id),
        note_kinds=Note.KINDS,
        today=date.today().isoformat(),
    )


# ---------------- Manager notes ----------------
def read_note_form():
    return Note(request.form.get("text"), request.form.get("kind"), request.form.get("date"))


@app.route("/employees/<int:emp_id>/notes", methods=["POST"])
def add_note(emp_id):
    if not db.get_employee(emp_id):
        flash("Employee not found.", "danger")
        return redirect(url_for("employees"))
    try:
        db.add_note(emp_id, read_note_form())
        flash("Note added.", "success")
    except InvalidDataError as error:
        flash(str(error), "danger")
    return redirect(url_for("employee_detail", emp_id=emp_id) + "#notes")


@app.route("/notes/<int:note_id>/edit", methods=["GET", "POST"])
def edit_note(note_id):
    note = db.get_note(note_id)
    if not note:
        flash("Note not found.", "danger")
        return redirect(url_for("employees"))
    if request.method == "POST":
        try:
            db.update_note(note_id, read_note_form())
            flash("Note updated.", "success")
            return redirect(url_for("employee_detail", emp_id=note["employee_id"]) + "#notes")
        except InvalidDataError as error:
            flash(str(error), "danger")
            note = {**note, **request.form}
    return render_template("note_form.html", note=note, note_kinds=Note.KINDS)


@app.route("/notes/<int:note_id>/delete", methods=["POST"])
def delete_note(note_id):
    note = db.get_note(note_id)
    if not note:
        flash("Note not found.", "danger")
        return redirect(url_for("employees"))
    db.delete_note(note_id)
    flash("Note deleted.", "success")
    return redirect(url_for("employee_detail", emp_id=note["employee_id"]) + "#notes")


# ---------------- KPIs ----------------
def read_kpi_form():
    name = request.form["name"].strip()
    target = to_number(request.form["target"], "Target")
    weight = to_number(request.form["weight"], "Weight")
    if not name:
        raise InvalidDataError("KPI name is required")
    if target <= 0 or weight <= 0:
        raise InvalidDataError("Target and weight must be greater than zero")
    lower_is_better = "lower_is_better" in request.form   # checkbox is only sent when ticked
    return name, target, weight, lower_is_better


@app.route("/kpis", methods=["GET", "POST"])
def kpis():
    if request.method == "POST":
        try:
            db.add_kpi(*read_kpi_form())
            flash("KPI added.", "success")
            return redirect(url_for("kpis"))
        except InvalidDataError as error:
            flash(str(error), "danger")
        except Exception:
            flash("A KPI with that name already exists.", "danger")
    all_kpis = db.get_kpis()
    total_weight = sum(k["weight"] for k in all_kpis)
    return render_template("kpis.html", kpis=all_kpis, total_weight=total_weight)


@app.route("/kpis/<int:kpi_id>/edit", methods=["GET", "POST"])
def edit_kpi(kpi_id):
    kpi = db.get_kpi(kpi_id)
    if not kpi:
        flash("KPI not found.", "danger")
        return redirect(url_for("kpis"))
    if request.method == "POST":
        try:
            db.update_kpi(kpi_id, *read_kpi_form())
            flash("KPI updated.", "success")
            return redirect(url_for("kpis"))
        except InvalidDataError as error:
            flash(str(error), "danger")
        except Exception:
            flash("A KPI with that name already exists.", "danger")
    return render_template("kpi_form.html", kpi=kpi)


@app.route("/kpis/<int:kpi_id>/delete", methods=["POST"])
def delete_kpi(kpi_id):
    db.delete_kpi(kpi_id)
    flash("KPI and its results deleted.", "success")
    return redirect(url_for("kpis"))


# ---------------- Monthly results ----------------
@app.route("/results", methods=["GET", "POST"])
def results():
    all_kpis = db.get_kpis()
    if request.method == "POST":
        try:
            employee_id = int(request.form["employee_id"])
            if not db.get_employee(employee_id):
                raise InvalidDataError("Employee not found")
            month = request.form["month"]
            if not re.fullmatch(r"\d{4}-\d{2}", month):
                raise InvalidDataError("Please choose a month")
            values = {}
            for kpi in all_kpis:
                actual = to_number(request.form.get(f"kpi_{kpi['id']}"), kpi["name"])
                if actual < 0:
                    raise InvalidDataError(f"{kpi['name']} cannot be negative")
                values[kpi["id"]] = actual
            db.save_monthly_results(employee_id, month, values)
            flash(f"Results for {month} saved.", "success")
            return redirect(url_for("employee_detail", emp_id=employee_id))
        except (InvalidDataError, ValueError, KeyError) as error:
            logger.warning("Bad result form: %s", error)
            flash(str(error) if isinstance(error, InvalidDataError) else "Please choose an employee.", "danger")
    return render_template("results.html", employees=db.get_employees(), kpis=all_kpis, form=request.form)


# ---------------- Reports ----------------
@app.route("/reports")
def reports():
    results, scores = load_scores()
    months = db.get_months()
    month = request.args.get("month") or (months[-1] if months else None)
    month_scores = scores[scores["month"] == month].sort_values("score", ascending=False)
    return render_template(
        "reports.html",
        months=months,
        month=month,
        scores=month_scores.to_dict("records"),
        departments=analytics.department_average(scores, month),
        gaps=analytics.kpi_gaps(results, month),
        work_days=month_working_days(month),
    )


def month_working_days(month):
    """Working days in a month, using holidays downloaded on the External Data page.
    Returns None when no holidays have been downloaded for that year yet."""
    if not month:
        return None
    for country in db.get_holiday_countries():
        dates = {h["date"] for h in db.get_holidays(country)}
        in_month = sorted(d for d in dates if d.startswith(month))
        if any(d.startswith(month[:4]) for d in dates):
            return {"country": country, "days": external_data.working_days(month, dates),
                    "holidays": len(in_month)}
    return None


# ---------------- CSV import and export (file handling) ----------------
IMPORT_COLUMNS = {"employee_id", "kpi_id", "month", "actual"}


def import_results_file(file):
    """Read an uploaded results CSV row by row. Good rows are saved,
    bad rows are skipped and listed with the reason."""
    text = file.read().decode("utf-8-sig")  # utf-8-sig also handles files saved by Excel
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or not IMPORT_COLUMNS.issubset(reader.fieldnames):
        raise InvalidDataError("The file needs these columns: employee_id, kpi_id, month, actual")

    employee_ids = {e["id"] for e in db.get_employees()}
    kpi_ids = {k["id"] for k in db.get_kpis()}
    saved, errors = 0, []
    for line_number, row in enumerate(reader, start=2):  # line 1 is the header
        try:
            employee_id, kpi_id, month, actual = clean_result_row(row)
            if employee_id not in employee_ids:
                raise InvalidDataError(f"No employee with id {employee_id}")
            if kpi_id not in kpi_ids:
                raise InvalidDataError(f"No KPI with id {kpi_id}")
            db.save_one_result(employee_id, kpi_id, month, actual)
            saved += 1
        except InvalidDataError as error:
            errors.append({"line": line_number, "reason": str(error)})
    logger.info("CSV import: %s saved, %s skipped", saved, len(errors))
    return saved, errors


@app.route("/import", methods=["GET", "POST"])
def import_results():
    summary = None
    if request.method == "POST":
        file = request.files.get("file")
        try:
            if not file or not file.filename:
                raise InvalidDataError("Please choose a file")
            if not file.filename.lower().endswith(".csv"):
                raise InvalidDataError("Only .csv files can be imported")
            saved, errors = import_results_file(file)
            if saved == 0 and not errors:
                raise InvalidDataError("The file has no rows")
            summary = {"saved": saved, "errors": errors}
            flash(f"Imported {saved} results, skipped {len(errors)} bad rows.", "success" if saved else "warning")
        except InvalidDataError as error:
            flash(str(error), "danger")
        except UnicodeDecodeError:
            flash("This file is not a readable text CSV.", "danger")
    return render_template("import.html", summary=summary, kpis=db.get_kpis())


@app.route("/import/sample")
def import_sample():
    sample = pd.DataFrame([[1, 1, "2027-01", 18], [1, 2, "2027-01", 85]],
                          columns=["employee_id", "kpi_id", "month", "actual"])
    return csv_download(sample, "sample_results.csv")


@app.errorhandler(413)
def file_too_big(_error):
    flash("That file is too big (max 2 MB).", "danger")
    return redirect(url_for("import_results"))


def csv_download(table, filename):
    """Send a pandas table to the browser as a CSV file download."""
    return Response(table.to_csv(index=False), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@app.route("/reports/export")
def export_report():
    _, scores = load_scores()
    month = request.args.get("month", "")
    table = scores[scores["month"] == month].sort_values("score", ascending=False)
    table = table[["name", "department", "month", "score", "category"]]
    return csv_download(table, f"report_{month or 'empty'}.csv")


@app.route("/employees/export")
def export_employees():
    table = pd.DataFrame(db.get_employees(), columns=["id", "name", "department", "position", "email"])
    return csv_download(table, "employees.csv")


# ---------------- Outside data: public API + web scraping ----------------
@app.route("/external")
def external():
    months = db.get_months()
    default_year = int(months[-1][:4]) if months else date.today().year
    countries = db.get_holiday_countries()
    country = request.args.get("country") or (countries[0] if countries else config.DEFAULT_HOLIDAY_COUNTRY)
    holidays = db.get_holidays(country)
    holiday_dates = {h["date"] for h in holidays}
    years = sorted({h["date"][:4] for h in holidays})
    # Working days for every month of each year we have holidays for
    work_days = [{"month": f"{y}-{m:02d}", "days": external_data.working_days(f"{y}-{m:02d}", holiday_dates),
                  "holidays": sum(1 for d in holiday_dates if d.startswith(f"{y}-{m:02d}"))}
                 for y in years for m in range(1, 13)]

    hours = db.get_working_hours()
    hours_info = None
    if hours:
        hours_frame = pd.DataFrame(hours)
        pakistan = hours_frame[hours_frame["country"] == "Pakistan"]
        hours_info = {
            "count": len(hours_frame),
            "average": round(hours_frame["hours"].mean()),
            "pakistan": int(pakistan["hours"].iloc[0]) if not pakistan.empty else None,
            "pakistan_rank": int(pakistan.index[0]) + 1 if not pakistan.empty else None,
        }
    return render_template("external.html", default_year=default_year, country=country,
                           countries=countries, holidays=holidays, work_days=work_days,
                           hours=hours, hours_info=hours_info)


@app.route("/external/holidays", methods=["POST"])
def fetch_holidays():
    try:
        year, country = external_data.check_holiday_input(request.form.get("year"), request.form.get("country"))
        holidays = external_data.fetch_holidays(year, country)       # Extract + Transform
        db.save_holidays(year, country, holidays)                     # Load
        flash(f"Downloaded {len(holidays)} public holidays for {country} in {year}.", "success")
        return redirect(url_for("external", country=country))
    except (InvalidDataError, external_data.ExternalDataError) as error:
        flash(str(error), "danger")
        return redirect(url_for("external"))


@app.route("/external/hours", methods=["POST"])
def scrape_hours():
    try:
        rows = external_data.scrape_working_hours()                  # Extract + Transform
        db.save_working_hours(rows)                                   # Load
        flash(f"Scraped working hours for {len(rows)} countries.", "success")
    except external_data.ExternalDataError as error:
        flash(str(error), "danger")
    return redirect(url_for("external") + "#hours")


# ---------------- ML predictions ----------------
@app.route("/predictions")
def predictions():
    results, scores = load_scores()
    ml = ml_model.train_and_predict(scores)
    risky = []
    if ml:
        for person in ml_model.at_risk(ml["predictions"]):
            risky.append({**person, "weakest": analytics.weakest_kpi(results, person["employee_id"])})
    # Employees with fewer than 2 months of scores cannot get a prediction
    months_per_employee = scores.groupby("name")["month"].nunique() if not scores.empty else {}
    too_new = [name for name, count in dict(months_per_employee).items() if count < 2]
    return render_template("predictions.html", ml=ml, min_rows=ml_model.MIN_ROWS, too_new=too_new,
                           risky=risky, drop=ml_model.AT_RISK_DROP)


if __name__ == "__main__":
    app.run(debug=True, port=config.PORT)
