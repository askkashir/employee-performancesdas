"""
ETL: load sample data from CSV files into the database (Lab 10).

  Extract   -> read rows from the CSV files in data/
  Transform -> clean text, convert numbers, skip bad rows
  Load      -> insert into SQLite

Run once:   python seed.py
WARNING: this deletes everything already in the database first.
"""
from performance import database as db
from performance.utils import InvalidDataError, clean_result_row, logger, read_csv_rows, to_number


def load_employees():
    count = 0
    for row in read_csv_rows("data/employees.csv"):
        db.run_change(
            "INSERT INTO employees (id, name, department, position, email) VALUES (?, ?, ?, ?, ?)",
            (int(row["id"]), row["name"].strip(), row["department"].strip(),
             row["position"].strip(), row["email"].strip().lower()),
        )
        count += 1
    return count


def load_kpis():
    count = 0
    for row in read_csv_rows("data/kpis.csv"):
        db.run_change(
            "INSERT INTO kpis (id, name, target, weight, lower_is_better) VALUES (?, ?, ?, ?, ?)",
            (int(row["id"]), row["name"].strip(), to_number(row["target"], "target"),
             to_number(row["weight"], "weight"), int(row.get("lower_is_better") or 0)),
        )
        count += 1
    return count


def load_results():
    loaded, skipped = 0, 0
    for row in read_csv_rows("data/results.csv"):
        try:
            db.run_change(
                "INSERT INTO results (employee_id, kpi_id, month, actual) VALUES (?, ?, ?, ?)",
                clean_result_row(row),
            )
            loaded += 1
        except InvalidDataError as error:
            skipped += 1
            logger.warning("Skipped bad row %s: %s", row, error)
    return loaded, skipped


if __name__ == "__main__":
    db.create_tables()
    db.clear_all()
    employees = load_employees()
    kpis = load_kpis()
    loaded, skipped = load_results()
    print(f"Loaded {employees} employees, {kpis} KPIs, {loaded} results ({skipped} bad rows skipped).")
