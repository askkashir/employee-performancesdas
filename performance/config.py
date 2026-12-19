"""
Settings for the whole project in one place (Lab 1: config files).
Change a value here instead of hunting through the code.
Secret values are read from environment variables, never written in the code.
"""
import os

DB_PATH = os.environ.get("DB_PATH", "performance.db")    # the SQLite database file
LOG_FILE = os.environ.get("LOG_FILE", "app.log")          # where actions and errors are written
PORT = int(os.environ.get("PORT", 5050))                  # web address: http://127.0.0.1:5050
SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-for-real-use")  # needed by Flask for messages

DEFAULT_HOLIDAY_COUNTRY = "GB"   # Pakistan is not covered by the free holiday API
REQUEST_TIMEOUT = 10             # seconds to wait for an outside website
