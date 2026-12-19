# PLAN – Upgrade v2

**Goal:** make the app richer (more data, more useful features, a stronger ML part) while keeping every file short and explainable for the course.

**Not doing:** login/user accounts, external API or web scraping, deployment, a JavaScript framework, any new library beyond what we already use.

## How it works (unchanged shape)
Browser form → Flask route in `app.py` → checks in `models.py` → saved in SQLite by `database.py` → `analytics.py` (pandas) and `ml_model.py` (scikit-learn) turn the rows into scores, charts and predictions → Jinja page.

## Chunks

1. **Bigger, more realistic data**
   - 30 employees in 6 departments, 8 KPIs, 24 months (2025-01 → 2026-12), and each employee gets a personality: improving, declining, steady or up-and-down.
   - New KPI setting: **"lower is better"** (e.g. Customer Complaints, Late Arrivals), so these score correctly. This fixes the known scoring gap.
   - Test: seed runs, scores look sensible, the new tests for lower-is-better pass.
   - Risk: the database changes shape, so it needs a reseed (it's local sample data only).

2. **Import and export (file handling lab)**
   - Upload page: import a results CSV. Shows how many rows were saved and lists the bad rows with the reason why.
   - Download buttons: monthly report and employee list as CSV.
   - Test: upload a good file, a file with bad rows, and a non-CSV file; open the downloads.

3. **Better analysis pages**
   - Dashboard filter by department.
   - Employees list sortable by name, department or latest score, with a category filter.
   - **Compare page:** pick 2–4 employees, see their score lines on one chart.
   - **Employee detail:** best and worst month, a 3-month trend arrow (up, down, flat), and their rank in their department.
   - Test: every filter and sort combination, comparing zero or one employee, an employee with no data.

4. **Stronger ML**
   - Compare two models (Linear Regression and Random Forest) on the same test data and show which is more accurate. The better one makes the predictions.
   - **At-risk list:** employees predicted to drop 5 or more points or to fall into Needs Improvement, with the KPI that's dragging them down.
   - Test: the model table shows, the at-risk list matches the predictions, and it still works with tiny data.

5. **Manager notes (extra CRUD)**
   - Add, edit and delete dated notes or goals on an employee's page (a new `notes` table, deleted along with the employee).
   - Test: add, edit, delete, empty note, very long note.

Each chunk ends with tests and a QA pass before the next. The README lab-mapping table gets updated at the end.

## Edge cases covered
No data at all; an employee with only 1 month; a KPI with weight 0 or target 0; a huge or empty CSV upload; a wrong file type; a deleted employee's notes and results.

## Stops
None. Everything is local. Reseeding wipes the local sample database (you've already OK'd reseeding as a routine step).

## Only Raja can do
Nothing.
