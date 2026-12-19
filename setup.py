"""
Makes the "performance" folder an installable Python package (Lab 4: packages).

Install it (run this inside the project folder):   pip install .
"""
from setuptools import setup

setup(
    name="performance",
    version="1.0.0",
    description="Employee Performance Intelligence: scoring, analytics, ML and data collection",
    packages=["performance"],
    python_requires=">=3.9",
    install_requires=["pandas", "scikit-learn", "requests", "beautifulsoup4"],
)
