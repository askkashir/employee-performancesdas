# QA flows – Employee Performance Intelligence System

Site: http://localhost:5050 (no login)

1. **Dashboard** – open `/`; 4 stat cards show numbers; trend line, category doughnut and department bar charts all draw; KPI summary table lists 5 KPIs.
2. **Add + search employee** – Employees > Add: submit blank name (error), blank department (error), then valid `QA-Tester` / `QA Dept`; appears in list; search "QA-" finds it; Clear resets.
3. **Edit + view employee** – edit QA employee (change position); detail page shows summary line; a seeded employee (Bilal Ahmed) shows score cards, ML prediction, trend chart, KPI breakdown with "Below target" lines; `/employees/9999` redirects with "not found".
4. **Delete employee** – click Delete, then Cancel the confirm box; employee stays. (Real delete only with Raja's OK.)
5. **KPIs** – add `QA-KPI` target 10 weight 5; try target 0, duplicate name "Quality Score"; edit QA-KPI weight; "Share of score" column adds to ~100%.
6. **Enter results** – pick QA employee, month 2026-12, fill every KPI, save → lands on employee page with score; submit again with new values → replaced, not duplicated; try with no employee chosen; try a negative value.
7. **Reports** – switch month dropdown; scores ranked high→low with category badges; department averages; KPI gap table; employee links work.
8. **Predictions** – MAE, R², train/test counts shown; table of all employees with predicted score, change (+/- coloured), category; links work.
9. **Mobile** – at phone width, navbar collapses to a menu button that opens; tables and charts don't break the layout.
10. **Dashboard department filter** – pick "IT" in the dropdown; title says "Dashboard – IT"; stat cards change; bar chart shows IT employees; "All departments" restores; "At risk next month" card links to Predictions.
11. **Employees sort + filter** – sort by Score (high to low) and (low to high); filter category "Needs Improvement"; count in heading matches rows; Latest score + category columns filled; Clear resets.
12. **Compare** – nav Compare; pick 1 employee → "pick at least 2"; pick 3 → line chart with 3 lines + average/latest table; pick 5 → warning, 4 shown.
13. **Employee insights** – detail page shows trend arrow, department rank, best/worst month, average; KPI breakdown: "Customer Complaints"/"Late Arrivals" marked "(lower is better)" and say "Over target by" when missed.
14. **Manager notes** – on an employee page add a `QA-` Goal; empty text → error; edit it; delete it (confirm box). HTML in text shows as plain text.
15. **CSV import/export** – Import CSV page: download sample, upload a file with good + bad rows → summary with line errors; .txt rejected; Employees and Reports "Download CSV" buttons download files.
16. **Predictions model comparison** – both models listed with MAE/R², the one used highlighted; At-risk table with weakest KPI.

## 17. External data (API + scraping)
1. Open External Data. Download holidays for GB 2026: success message, working days table, holiday list.
2. Try PK, "G1", year 1800: each shows a clear error, nothing saved.
3. Press Scrape now: success message, ~98 countries, Pakistan highlighted.
4. Reports for a 2026 month shows "N working days".
