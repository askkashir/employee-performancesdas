"""
Getting data from OUTSIDE the project (Lab 8: APIs, Lab 10: ETL, Lab 11: web scraping).

Two outside sources:
1. Public holidays  - from a free public REST API (date.nager.at), as JSON.
   Used to work out how many WORKING DAYS each month has.
2. Working hours per country - SCRAPED from a Wikipedia table with
   BeautifulSoup. Used as a world benchmark on the External Data page.

Each source follows the same ETL steps:
  Extract   -> fetch_...()   download the data from the internet
  Transform -> parse_...()   clean it into simple dictionaries (no internet needed,
                             so these are easy to unit test)
  Load      -> database.save_...()   store it in SQLite
"""
import calendar
from datetime import date

import requests
from bs4 import BeautifulSoup

from . import config
from .utils import InvalidDataError, logger

HOLIDAY_API = "https://date.nager.at/api/v3/PublicHolidays/{year}/{country}"
HOURS_PAGE = "https://en.wikipedia.org/wiki/List_of_countries_by_average_annual_labor_hours"
# Polite scraping: say who we are, and never wait forever
HEADERS = {"User-Agent": "EmployeePerformanceStudentProject/1.0 (university lab)"}
TIMEOUT = config.REQUEST_TIMEOUT  # seconds


class ExternalDataError(Exception):
    """Raised when an outside source cannot be reached or sends something unexpected."""
    pass


def download(url):
    """GET a web address and return the response. Turns every network problem
    into one clear ExternalDataError message."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    except requests.RequestException as error:
        logger.error("Could not reach %s: %s", url, error)
        raise ExternalDataError("Could not connect. Check your internet connection and try again.")
    if response.status_code not in (200, 204):  # 204 = "no content", handled by the caller
        logger.error("%s answered with status %s", url, response.status_code)
        raise ExternalDataError(f"The website answered with error {response.status_code}.")
    return response


# ---------------- 1. Public holidays (REST API, JSON) ----------------

def check_holiday_input(year, country):
    """Validate the form input before calling the API."""
    country = (country or "").strip().upper()
    if len(country) != 2 or not country.isalpha():
        raise InvalidDataError("Country must be a 2-letter code, e.g. GB or US.")
    try:
        year = int(year)
    except (TypeError, ValueError):
        raise InvalidDataError("Year must be a number.")
    if not 2000 <= year <= 2100:
        raise InvalidDataError("Year must be between 2000 and 2100.")
    return year, country


def fetch_holidays(year, country):
    """EXTRACT: ask the API for one country's holidays in one year."""
    response = download(HOLIDAY_API.format(year=year, country=country))
    # The API answers 200 with an empty body (or 204) for countries it does not cover
    if not response.text.strip():
        raise ExternalDataError(f"The holiday API has no data for '{country}'. Try another country, e.g. GB or US.")
    return parse_holidays(response.json(), country)


def parse_holidays(items, country):
    """TRANSFORM: keep only the date and the English name of each holiday."""
    holidays = []
    for item in items:
        try:
            day = date.fromisoformat(item["date"]).isoformat()
        except (KeyError, TypeError, ValueError):
            continue  # skip anything that is not a proper date
        holidays.append({"date": day, "name": item.get("name") or "Holiday", "country": country})
    return holidays


def working_days(month, holiday_dates):
    """Monday-to-Friday days in a month (format YYYY-MM), minus public holidays
    that fall on a weekday."""
    year, month_number = int(month[:4]), int(month[5:7])
    days_in_month = calendar.monthrange(year, month_number)[1]
    count = 0
    for day in range(1, days_in_month + 1):
        current = date(year, month_number, day)
        if current.weekday() < 5 and current.isoformat() not in holiday_dates:
            count += 1
    return count


# ---------------- 2. Working hours per country (web scraping) ----------------

def scrape_working_hours():
    """EXTRACT: download the Wikipedia page."""
    return parse_working_hours(download(HOURS_PAGE).text)


def parse_working_hours(html):
    """TRANSFORM: read the first table on the page.
    Each row looks like: Country | hours per worker (e.g. "2,658")."""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", class_="wikitable")
    if table is None:
        raise ExternalDataError("Could not find the table on the page. The page layout may have changed.")
    rows = []
    for tr in table.find_all("tr"):
        cells = [cell.get_text(strip=True) for cell in tr.find_all(["th", "td"])]
        if len(cells) < 2:
            continue
        country, hours_text = cells[0], cells[1].replace(",", "")
        if not hours_text.isdigit():
            continue  # header rows and empty cells are skipped
        rows.append({"country": country, "hours": int(hours_text)})
    if not rows:
        raise ExternalDataError("The table was found but had no usable rows.")
    return rows
