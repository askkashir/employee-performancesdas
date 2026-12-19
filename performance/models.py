"""
Classes for the project (Lab 3: OOP - abstract class, inheritance, polymorphism).

- Person: abstract base class
- Employee: a real employee (inherits from Person)
- Note: a manager's note or goal (with its own validation)
- PerformanceCalculator: all the scoring maths in one place
"""
import re
from abc import ABC, abstractmethod

from .utils import InvalidDataError


class Person(ABC):
    """Abstract class: any person in the system has a name and email.
    It cannot be created directly; child classes must define summary()."""

    def __init__(self, name, email):
        if not name or not name.strip():
            raise InvalidDataError("Name is required")
        self.name = name.strip()
        self.email = (email or "").strip()

    @abstractmethod
    def summary(self):
        pass


class Employee(Person):
    """An employee of the company."""

    def __init__(self, name, department, position="", email="", emp_id=None):
        super().__init__(name, email)
        if not department or not department.strip():
            raise InvalidDataError("Department is required")
        self.id = emp_id
        self.department = department.strip()
        self.position = (position or "").strip()

    def summary(self):
        # Polymorphism: Employee gives its own version of summary()
        return f"{self.name} - {self.position or 'Employee'}, {self.department}"

    @classmethod
    def from_row(cls, row):
        """Build an Employee object from a database row (dictionary)."""
        return cls(row["name"], row["department"], row["position"], row["email"], row["id"])


class Note:
    """A manager's note or goal about an employee."""

    KINDS = ["Note", "Goal"]
    MAX_LENGTH = 500

    def __init__(self, text, kind="Note", date=""):
        text = (text or "").strip()
        if not text:
            raise InvalidDataError("Note text is required")
        if len(text) > self.MAX_LENGTH:
            raise InvalidDataError(f"Note is too long (max {self.MAX_LENGTH} characters)")
        if kind not in self.KINDS:
            raise InvalidDataError("Type must be Note or Goal")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
            raise InvalidDataError("Please choose a date")
        self.text = text
        self.kind = kind
        self.date = date


class PerformanceCalculator:
    """All performance scoring rules live here."""

    # (minimum score, category name) - checked from top to bottom
    CATEGORIES = [
        (90, "Excellent"),
        (75, "Good"),
        (60, "Average"),
        (0, "Needs Improvement"),
    ]

    @staticmethod
    def kpi_achievement(actual, target, lower_is_better=False):
        """How much of the target was reached, in percent (max 100).

        Higher is better (normal): target 20 tasks, actual 15 -> 75%.
        Lower is better (e.g. complaints): at or under the target -> 100%,
        double the target -> 50%."""
        if target <= 0:
            raise InvalidDataError("KPI target must be greater than zero")
        if actual < 0:
            raise InvalidDataError("A result cannot be negative")
        if lower_is_better:
            if actual <= target:
                return 100.0
            return target / actual * 100
        return min(actual / target * 100, 100)

    @staticmethod
    def weighted_score(items):
        """items = list of (achievement %, weight).
        Score = sum(achievement x weight) / sum(weight)."""
        total_weight = sum(weight for _, weight in items)
        if total_weight <= 0:
            raise InvalidDataError("Total KPI weight must be greater than zero")
        total = sum(achievement * weight for achievement, weight in items)
        return round(total / total_weight, 1)

    @classmethod
    def category(cls, score):
        """Turn a score (0-100) into a category name."""
        for minimum, name in cls.CATEGORIES:
            if score >= minimum:
                return name
        return cls.CATEGORIES[-1][1]
