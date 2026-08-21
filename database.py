"""
database.py
------------
Handles everything related to SQLite: connecting, creating tables,
and seeding demo data. Using sqlite3's Row factory lets us access
columns by name (row["name"]) instead of by index, which keeps the
code in app.py readable.
"""

import sqlite3
import os
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

from config import Config


def get_db_connection():
    """
    Open a new connection to the SQLite database.
    Each request gets its own connection (see app.py's teardown handler),
    which is the recommended pattern for Flask + sqlite3.
    """
    os.makedirs(os.path.dirname(Config.DATABASE_PATH), exist_ok=True)
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    # Enforce foreign key constraints (SQLite disables this by default).
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(seed_demo_data=True):
    """
    Create all tables if they do not already exist, and optionally
    insert demo accounts / sample reports so the app is usable
    immediately after a fresh install.
    """
    conn = get_db_connection()
    cur = conn.cursor()

    # ---------- users ----------
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('student', 'mentor', 'admin')),
            phone TEXT,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'inactive'))
        )
    """)

    # ---------- student_profiles ----------
    cur.execute("""
        CREATE TABLE IF NOT EXISTS student_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            student_id TEXT NOT NULL UNIQUE,
            course TEXT,
            department TEXT,
            year TEXT,
            mentor_id INTEGER,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (mentor_id) REFERENCES users(id) ON DELETE SET NULL
        )
    """)

    # ---------- eod_reports ----------
    cur.execute("""
        CREATE TABLE IF NOT EXISTS eod_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            report_date TEXT NOT NULL,
            tasks TEXT NOT NULL,
            completed_tasks TEXT,
            pending_tasks TEXT,
            hours_worked REAL NOT NULL,
            technologies TEXT,
            learning TEXT,
            challenges TEXT,
            solution TEXT,
            mentor_help TEXT,
            tomorrow_plan TEXT,
            additional_notes TEXT,
            status TEXT NOT NULL DEFAULT 'Submitted'
                CHECK(status IN ('Pending', 'Submitted', 'Reviewed', 'Requires Improvement')),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(student_id, report_date)
        )
    """)

    # ---------- feedback ----------
    cur.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id INTEGER NOT NULL,
            mentor_id INTEGER NOT NULL,
            feedback_text TEXT NOT NULL,
            rating INTEGER CHECK(rating BETWEEN 1 AND 5),
            created_at TEXT NOT NULL,
            FOREIGN KEY (report_id) REFERENCES eod_reports(id) ON DELETE CASCADE,
            FOREIGN KEY (mentor_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # ---------- notifications ----------
    cur.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    conn.commit()

    if seed_demo_data:
        _seed_demo_data(conn)

    conn.close()


def _seed_demo_data(conn):
    """Insert demo admin / mentor / student accounts and a few sample
    reports, but only if the users table is currently empty. This makes
    init_db() safe to call every time the app starts."""
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS c FROM users")
    if cur.fetchone()["c"] > 0:
        return  # Already seeded — do nothing.

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # --- Demo admin ---
    cur.execute(
        "INSERT INTO users (name, email, password, role, phone, created_at, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("System Admin", "admin@example.com", generate_password_hash("admin123"),
         "admin", "9999999999", now, "active"),
    )

    # --- Demo mentor ---
    cur.execute(
        "INSERT INTO users (name, email, password, role, phone, created_at, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("Mentor Sharma", "mentor@example.com", generate_password_hash("mentor123"),
         "mentor", "9888888888", now, "active"),
    )
    mentor_id = cur.lastrowid

    # --- Demo student ---
    cur.execute(
        "INSERT INTO users (name, email, password, role, phone, created_at, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("Aditi Verma", "student@example.com", generate_password_hash("student123"),
         "student", "9777777777", now, "active"),
    )
    student_id = cur.lastrowid

    cur.execute(
        "INSERT INTO student_profiles (user_id, student_id, course, department, year, mentor_id) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (student_id, "STU2026001", "B.Tech Computer Science", "Computer Science", "Final Year", mentor_id),
    )

    # --- A couple of sample EOD reports for the demo student ---
    sample_reports = [
        {
            "days_ago": 2,
            "tasks": "Worked on Flask authentication module",
            "completed": "Login and registration routes",
            "pending": "Password reset flow",
            "hours": 6.5,
            "tech": "Python, Flask, SQLite",
            "learning": "Session-based authentication and password hashing with Werkzeug",
            "challenges": "Handling duplicate email registration",
            "solution": "Added a UNIQUE constraint and friendly error message",
            "mentor_help": "No",
            "plan": "Start on the student dashboard UI",
            "notes": "",
            "status": "Reviewed",
        },
        {
            "days_ago": 1,
            "tasks": "Built the student dashboard UI",
            "completed": "Dashboard cards and sidebar navigation",
            "pending": "Weekly progress chart",
            "hours": 7,
            "tech": "HTML, CSS, JavaScript, Chart.js",
            "learning": "How to structure a responsive sidebar layout",
            "challenges": "Sidebar collapsing on mobile view",
            "solution": "Used a CSS class toggle with JavaScript",
            "mentor_help": "Yes",
            "plan": "Integrate Chart.js for weekly progress",
            "notes": "Requested a short call with mentor tomorrow",
            "status": "Submitted",
        },
    ]

    for r in sample_reports:
        report_date = (datetime.now() - timedelta(days=r["days_ago"])).strftime("%Y-%m-%d")
        cur.execute("""
            INSERT INTO eod_reports
            (student_id, report_date, tasks, completed_tasks, pending_tasks, hours_worked,
             technologies, learning, challenges, solution, mentor_help, tomorrow_plan,
             additional_notes, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            student_id, report_date, r["tasks"], r["completed"], r["pending"], r["hours"],
            r["tech"], r["learning"], r["challenges"], r["solution"], r["mentor_help"],
            r["plan"], r["notes"], r["status"], now, now,
        ))
        report_id = cur.lastrowid

        if r["status"] == "Reviewed":
            cur.execute("""
                INSERT INTO feedback (report_id, mentor_id, feedback_text, rating, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (report_id, mentor_id,
                  "Good progress! Make sure to write unit tests for the auth routes next.",
                  4, now))

    # --- Welcome notification ---
    cur.execute("""
        INSERT INTO notifications (user_id, title, message, is_read, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (student_id, "Welcome!", "Welcome to the EOD Report system. Please submit today's report.", 0, now))

    conn.commit()
