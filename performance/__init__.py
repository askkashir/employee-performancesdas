"""
performance - the Employee Performance Intelligence package (Lab 4: packages).

Everything except the website itself lives here, split into modules:
  config         settings (database file, log file, port, ...)
  utils          logging, our error type, decorator, CSV generator, data checks
  models         classes: Person, Employee, Note, PerformanceCalculator
  database       SQLite tables and CRUD
  analytics      pandas calculations (scores, trends, gaps, ...)
  ml_model       machine learning predictions
  external_data  holiday API and Wikipedia scraper

Install it with:   pip install .
Use it with:       from performance import analytics
                   from performance.models import PerformanceCalculator
"""
__version__ = "1.0.0"

# The most used names, so you can write:  from performance import PerformanceCalculator
from .utils import InvalidDataError
from .models import Employee, Note, PerformanceCalculator
