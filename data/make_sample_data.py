"""
Makes the sample CSV files in this folder (employees.csv, kpis.csv, results.csv).

You only need this if you want fresh sample data:
    python data/make_sample_data.py
    python seed.py

Every employee gets a "pattern" so the data looks realistic:
  improving, declining, steady, or up-and-down.
"""
import csv
import math
import os
import random

random.seed(42)  # same data every time
FOLDER = os.path.dirname(os.path.abspath(__file__))

# Months: 2025-01 to 2026-12 (24 months)
MONTHS = [f"{year}-{month:02d}" for year in (2025, 2026) for month in range(1, 13)]

# (id, name, target, weight, lower_is_better)
KPIS = [
    (1, "Task Completion", 20, 20, 0),
    (2, "Quality Score", 90, 20, 0),
    (3, "Attendance Days", 22, 15, 0),
    (4, "Customer Satisfaction", 4.5, 15, 0),
    (5, "Training Hours", 8, 10, 0),
    (6, "Projects Delivered", 3, 10, 0),
    (7, "Customer Complaints", 2, 5, 1),
    (8, "Late Arrivals", 2, 5, 1),
]

# (name, department, position, pattern)
EMPLOYEES = [
    ("Ali Raza", "Sales", "Sales Executive", "declining"),
    ("Ayesha Khan", "Sales", "Sales Manager", "steady_high"),
    ("Bilal Ahmed", "Sales", "Sales Executive", "steady_low"),
    ("Hira Javed", "Sales", "Sales Associate", "improving"),
    ("Kamran Akmal", "Sales", "Sales Associate", "up_down"),
    ("Fatima Noor", "IT", "Software Engineer", "steady_high"),
    ("Hamza Iqbal", "IT", "Senior Developer", "improving"),
    ("Danish Riaz", "IT", "QA Engineer", "steady"),
    ("Mahnoor Asif", "IT", "Data Analyst", "improving"),
    ("Saad Hussain", "IT", "System Administrator", "declining"),
    ("Sara Malik", "HR", "HR Manager", "steady_high"),
    ("Usman Tariq", "HR", "HR Officer", "up_down"),
    ("Iqra Aziz", "HR", "Recruiter", "steady"),
    ("Faisal Qureshi", "HR", "Payroll Officer", "steady_low"),
    ("Zainab Ali", "Marketing", "Marketing Executive", "steady"),
    ("Omar Farooq", "Marketing", "Content Writer", "improving"),
    ("Mehwish Hayat", "Marketing", "Social Media Manager", "declining"),
    ("Taimoor Shah", "Marketing", "Graphic Designer", "up_down"),
    ("Maryam Shah", "Finance", "Accountant", "steady_high"),
    ("Junaid Khan", "Finance", "Financial Analyst", "steady"),
    ("Sana Tahir", "Finance", "Auditor", "improving"),
    ("Waqas Butt", "Finance", "Finance Officer", "declining"),
    ("Nida Yasir", "Operations", "Operations Manager", "steady_high"),
    ("Asad Mehmood", "Operations", "Logistics Officer", "steady_low"),
    ("Rabia Anwar", "Operations", "Supply Chain Analyst", "improving"),
    ("Shoaib Malik", "Operations", "Warehouse Supervisor", "up_down"),
    ("Kiran Ashraf", "Operations", "Operations Officer", "steady"),
    ("Adeel Hassan", "IT", "Network Engineer", "steady_low"),
    ("Laiba Fatima", "Marketing", "SEO Specialist", "steady_high"),
    ("Hassan Raza", "Sales", "Regional Manager", "improving"),
]


def performance_level(pattern, month_index):
    """A number around 0.5 (weak) to 1.05 (strong) for this employee this month."""
    t = month_index / (len(MONTHS) - 1)  # 0.0 at the start, 1.0 at the end
    if pattern == "improving":
        level = 0.50 + 0.48 * t
    elif pattern == "declining":
        level = 0.97 - 0.47 * t
    elif pattern == "steady_high":
        level = 0.97
    elif pattern == "steady_low":
        level = 0.52
    elif pattern == "up_down":
        level = 0.78 + 0.14 * math.sin(month_index / 2.5)
    else:  # steady
        level = 0.82
    return level + random.uniform(-0.05, 0.05)  # a little noise every month


def make_actual(target, lower_is_better, level):
    if lower_is_better:
        # strong employees have few complaints / late arrivals
        value = target * (1.6 - level) * random.uniform(0.7, 1.3)
        return max(0, round(value))
    value = target * level * random.uniform(0.92, 1.08)
    return round(value, 1) if target < 10 else round(value)


def write_csv(name, header, rows):
    with open(os.path.join(FOLDER, name), "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


if __name__ == "__main__":
    write_csv("employees.csv", ["id", "name", "department", "position", "email"],
              [(i, name, dept, pos, name.lower().replace(" ", ".") + "@company.com")
               for i, (name, dept, pos, _) in enumerate(EMPLOYEES, start=1)])
    write_csv("kpis.csv", ["id", "name", "target", "weight", "lower_is_better"], KPIS)

    results = []
    for emp_id, (_, _, _, pattern) in enumerate(EMPLOYEES, start=1):
        for index, month in enumerate(MONTHS):
            level = performance_level(pattern, index)
            for kpi_id, _, target, _, lower in KPIS:
                results.append((emp_id, kpi_id, month, make_actual(target, lower, level)))
    # Deliberately bad rows, so seed.py can show how it skips bad data
    results.append((3, 2, "2026-13", "abc"))
    results.append((5, 1, "2026-05", -4))
    write_csv("results.csv", ["employee_id", "kpi_id", "month", "actual"], results)
    print(f"Wrote {len(EMPLOYEES)} employees, {len(KPIS)} KPIs, {len(results)} result rows.")
