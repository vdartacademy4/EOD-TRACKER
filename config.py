"""
config.py
---------
Central configuration for the EOD Student Daily Report Management System.
Keeping configuration in one place makes it easy to change settings
(like the secret key or database path) without hunting through app.py.
"""

import os

# BASE_DIR = the folder this file lives in (the project root)
BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Secret key is used by Flask to sign session cookies.
    # In a real production app this should come from an environment
    # variable and never be hard-coded / committed to source control.
    SECRET_KEY = os.environ.get("EOD_SECRET_KEY", "dev-secret-key-change-this-in-production")

    # Path to the SQLite database file.
    DATABASE_PATH = os.path.join(BASE_DIR, "database", "eod.db")

    # Maximum length (in characters) allowed for long text fields in forms.
    MAX_TEXT_LENGTH = 2000

    # Number of rows to show per page when paginating tables.
    REPORTS_PER_PAGE = 10

    # Demo/development login credentials (documented here + in README).
    DEMO_ACCOUNTS = {
        "admin": {"email": "admin@example.com", "password": "admin123"},
        "mentor": {"email": "mentor@example.com", "password": "mentor123"},
        "student": {"email": "student@example.com", "password": "student123"},
    }
