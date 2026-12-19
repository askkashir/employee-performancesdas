"""
Everything that talks to the SQLite database (Lab 9: SQLite, CRUD, transactions).

Tables:
- employees: id, name, department, position, email
- kpis:      id, name, target, weight, lower_is_better (1 = e.g. complaints)
- results:   one row = one employee's result for one KPI in one month
- notes:     manager notes / goals about an employee
- holidays:  public holidays downloaded from a public API (external_data.py)
- working_hours: average yearly working hours per country, scraped from Wikipedia
"""
import sqlite3

from . import config
from .utils import log_action

DB_PATH = config.DB_PATH


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row          # rows behave like dictionaries
    conn.execute("PRAGMA foreign_keys = ON")  # needed for ON DELETE CASCADE
    return conn


def run_query(sql, params=()):
    """Run a SELECT and return a list of dictionaries."""
    conn = get_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def run_change(sql, params=()):
    """Run an INSERT / UPDATE / DELETE and save it. Returns the new row id."""
    conn = get_connection()
    try:
        cursor = conn.execute(sql, params)
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def create_tables():
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS employees (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT NOT NULL,
            department TEXT NOT NULL,
            position   TEXT,
            email      TEXT
        );
        CREATE TABLE IF NOT EXISTS kpis (
            id     INTEGER PRIMARY KEY AUTOINCREMENT,
            name   TEXT NOT NULL UNIQUE,
            target REAL NOT NULL,
            weight REAL NOT NULL,
            lower_is_better INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS results (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
            kpi_id      INTEGER NOT NULL REFERENCES kpis(id) ON DELETE CASCADE,
            month       TEXT NOT NULL,          -- format: YYYY-MM
            actual      REAL NOT NULL,
            UNIQUE (employee_id, kpi_id, month)
        );
        CREATE TABLE IF NOT EXISTS notes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
            date        TEXT NOT NULL,          -- format: YYYY-MM-DD
            kind        TEXT NOT NULL,          -- 'Note' or 'Goal'
            text        TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS holidays (
            date    TEXT NOT NULL,              -- format: YYYY-MM-DD
            name    TEXT NOT NULL,
            country TEXT NOT NULL,              -- 2-letter code, e.g. GB
            PRIMARY KEY (date, country)
        );
        CREATE TABLE IF NOT EXISTS working_hours (
            country TEXT PRIMARY KEY,
            hours   INTEGER NOT NULL            -- average hours worked per year
        );
    """)
    # Older databases were made before the lower_is_better column existed: add it
    columns = [row["name"] for row in conn.execute("PRAGMA table_info(kpis)")]
    if "lower_is_better" not in columns:
        conn.execute("ALTER TABLE kpis ADD COLUMN lower_is_better INTEGER NOT NULL DEFAULT 0")
        conn.commit()
    conn.close()


def clear_all():
    """Delete all data (used by seed.py before loading sample data)."""
    conn = get_connection()
    conn.executescript("DELETE FROM notes; DELETE FROM results; DELETE FROM kpis; DELETE FROM employees;")
    conn.close()


# ---------------- Employees (CRUD) ----------------
def get_employees(search=""):
    """All employees, or only those whose name/department/position matches the search."""
    like = f"%{search}%"
    return run_query(
        "SELECT * FROM employees WHERE name LIKE ? OR department LIKE ? OR position LIKE ? ORDER BY name",
        (like, like, like),
    )


def get_employee(emp_id):
    rows = run_query("SELECT * FROM employees WHERE id = ?", (emp_id,))
    return rows[0] if rows else None


@log_action
def add_employee(employee):
    return run_change(
        "INSERT INTO employees (name, department, position, email) VALUES (?, ?, ?, ?)",
        (employee.name, employee.department, employee.position, employee.email),
    )


@log_action
def update_employee(emp_id, employee):
    run_change(
        "UPDATE employees SET name = ?, department = ?, position = ?, email = ? WHERE id = ?",
        (employee.name, employee.department, employee.position, employee.email, emp_id),
    )


@log_action
def delete_employee(emp_id):
    # Their monthly results are removed too (ON DELETE CASCADE)
    run_change("DELETE FROM employees WHERE id = ?", (emp_id,))


# ---------------- KPIs (CRUD) ----------------
def get_kpis():
    return run_query("SELECT * FROM kpis ORDER BY id")


def get_kpi(kpi_id):
    rows = run_query("SELECT * FROM kpis WHERE id = ?", (kpi_id,))
    return rows[0] if rows else None


@log_action
def add_kpi(name, target, weight, lower_is_better=False):
    return run_change("INSERT INTO kpis (name, target, weight, lower_is_better) VALUES (?, ?, ?, ?)",
                      (name, target, weight, int(lower_is_better)))


@log_action
def update_kpi(kpi_id, name, target, weight, lower_is_better=False):
    run_change("UPDATE kpis SET name = ?, target = ?, weight = ?, lower_is_better = ? WHERE id = ?",
               (name, target, weight, int(lower_is_better), kpi_id))


@log_action
def delete_kpi(kpi_id):
    run_change("DELETE FROM kpis WHERE id = ?", (kpi_id,))


# ---------------- Monthly results ----------------
def save_one_result(employee_id, kpi_id, month, actual):
    """Save (or replace) a single result. Used by the CSV import."""
    run_change(
        """INSERT INTO results (employee_id, kpi_id, month, actual) VALUES (?, ?, ?, ?)
           ON CONFLICT (employee_id, kpi_id, month) DO UPDATE SET actual = excluded.actual""",
        (employee_id, kpi_id, month, actual),
    )


@log_action
def save_monthly_results(employee_id, month, values):
    """Save all KPI results for one employee and one month.
    values = {kpi_id: actual}

    This is a TRANSACTION: either every KPI is saved, or (if anything fails)
    nothing is saved at all."""
    conn = get_connection()
    try:
        for kpi_id, actual in values.items():
            # If a result already exists for this month, replace it
            conn.execute(
                """INSERT INTO results (employee_id, kpi_id, month, actual) VALUES (?, ?, ?, ?)
                   ON CONFLICT (employee_id, kpi_id, month) DO UPDATE SET actual = excluded.actual""",
                (employee_id, kpi_id, month, actual),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_all_results():
    """Every result joined with its employee and KPI details (used for analytics)."""
    return run_query("""
        SELECT r.employee_id, e.name, e.department, r.month,
               k.id AS kpi_id, k.name AS kpi_name, k.target, k.weight, k.lower_is_better, r.actual
        FROM results r
        JOIN employees e ON e.id = r.employee_id
        JOIN kpis k      ON k.id = r.kpi_id
        ORDER BY r.month, e.name, k.id
    """)


def get_months():
    rows = run_query("SELECT DISTINCT month FROM results ORDER BY month")
    return [row["month"] for row in rows]


# ---------------- Manager notes (CRUD) ----------------
def get_notes(employee_id):
    return run_query("SELECT * FROM notes WHERE employee_id = ? ORDER BY date DESC, id DESC", (employee_id,))


def get_note(note_id):
    rows = run_query("SELECT * FROM notes WHERE id = ?", (note_id,))
    return rows[0] if rows else None


@log_action
def add_note(employee_id, note):
    return run_change("INSERT INTO notes (employee_id, date, kind, text) VALUES (?, ?, ?, ?)",
                      (employee_id, note.date, note.kind, note.text))


@log_action
def update_note(note_id, note):
    run_change("UPDATE notes SET date = ?, kind = ?, text = ? WHERE id = ?",
               (note.date, note.kind, note.text, note_id))


@log_action
def delete_note(note_id):
    run_change("DELETE FROM notes WHERE id = ?", (note_id,))


# ---------------- Outside data (holidays API + scraped working hours) ----------------


@log_action
def save_holidays(year, country, holidays):
    """LOAD step for the holiday API. Replaces that country's holidays for that
    year in one transaction, so a failed download never leaves half the data."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM holidays WHERE country = ? AND date LIKE ?", (country, f"{year}-%"))
        conn.executemany(
            "INSERT OR REPLACE INTO holidays (date, name, country) VALUES (?, ?, ?)",
            [(h["date"], h["name"], h["country"]) for h in holidays],
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_holidays(country=None):
    if country:
        return run_query("SELECT * FROM holidays WHERE country = ? ORDER BY date", (country,))
    return run_query("SELECT * FROM holidays ORDER BY date")


def get_holiday_countries():
    return [row["country"] for row in run_query("SELECT DISTINCT country FROM holidays ORDER BY country")]


@log_action
def save_working_hours(rows):
    """LOAD step for the scraper: replace the whole table in one transaction."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM working_hours")
        conn.executemany("INSERT OR REPLACE INTO working_hours (country, hours) VALUES (?, ?)",
                         [(r["country"], r["hours"]) for r in rows])
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_working_hours():
    return run_query("SELECT * FROM working_hours ORDER BY hours DESC")
