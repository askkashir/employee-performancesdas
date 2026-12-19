"""
Small helper tools used across the project.

Course topics shown here:
- Logging (Lab 5)
- Custom exception (Lab 5)
- Decorator (Lab 2)
- Generator (Lab 2)
"""
import csv
import functools
import logging

from . import config
import re

# ---------- Logging ----------
# Every important action is written to app.log so we can see what happened.
logging.basicConfig(
    filename=config.LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("performance_app")


# ---------- Custom exception ----------
class InvalidDataError(Exception):
    """Raised when the user enters data that does not make sense
    (for example a negative result or a KPI target of zero)."""
    pass


# ---------- Decorator ----------
def log_action(func):
    """Decorator: writes a log line every time the wrapped function runs,
    and logs the error if the function fails."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        logger.info("Running %s", func.__name__)
        try:
            return func(*args, **kwargs)
        except Exception as error:
            logger.error("%s failed: %s", func.__name__, error)
            raise
    return wrapper


# ---------- Generator ----------
def read_csv_rows(path):
    """Generator: gives back one CSV row at a time (as a dictionary)
    instead of loading the whole file into memory at once."""
    with open(path, newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            yield row


def to_number(value, field_name):
    """Turn text from a form or CSV into a number, or raise a clear error."""
    try:
        return float(value)
    except (TypeError, ValueError):
        raise InvalidDataError(f"{field_name} must be a number, got '{value}'")


def clean_result_row(row):
    """Check one results row (from a CSV file) and return clean values:
    (employee_id, kpi_id, month, actual). Raises InvalidDataError if anything is wrong.
    Used by seed.py and by the CSV upload page."""
    try:
        employee_id = int(row.get("employee_id") or "")
        kpi_id = int(row.get("kpi_id") or "")
    except ValueError:
        raise InvalidDataError("employee_id and kpi_id must be whole numbers")
    month = (row.get("month") or "").strip()
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise InvalidDataError(f"Bad month '{month}' (use YYYY-MM)")
    actual = to_number(row.get("actual"), "actual")
    if actual < 0:
        raise InvalidDataError("Result cannot be negative")
    return employee_id, kpi_id, month, actual
