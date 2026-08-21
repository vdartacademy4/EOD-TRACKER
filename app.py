import re
import sqlite3
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, g, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config
from database import get_db_connection, init_db

app = Flask(__name__)
app.config.from_object(Config)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.context_processor
def inject_today():
    """Makes today's date (YYYY-MM-DD) available to every template, e.g. for
    setting the max attribute on date inputs."""
    return dict(today=datetime.now().strftime("%Y-%m-%d"))


# ----------------------------------------------------------------------
# Database connection handling
# ----------------------------------------------------------------------
def get_db():
    """Return a per-request database connection (stored on flask.g)."""
    if "db" not in g:
        g.db = get_db_connection()
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    """Close the database connection at the end of each request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ----------------------------------------------------------------------
# Auth helper decorators
# ----------------------------------------------------------------------
def login_required(view):
    """Redirect to login page if the user is not logged in."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    """Restrict a route to one or more roles, e.g. @role_required('admin')."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login"))
            if session.get("role") not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def current_user():
    """Fetch the currently logged-in user's row, or None."""
    if "user_id" not in session:
        return None
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()


@app.context_processor
def inject_user():
    """Makes `current_user` and unread notification count available in every template."""
    user = current_user()
    unread_count = 0
    if user:
        db = get_db()
        row = db.execute(
            "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND is_read = 0",
            (user["id"],)
        ).fetchone()
        unread_count = row["c"]
    return dict(current_user=user, unread_notifications=unread_count)


def add_notification(db, user_id, title, message):
    db.execute(
        "INSERT INTO notifications (user_id, title, message, is_read, created_at) "
        "VALUES (?, ?, ?, 0, ?)",
        (user_id, title, message, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )


# ----------------------------------------------------------------------
# Public pages
# ----------------------------------------------------------------------
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for(f"{session['role']}_dashboard"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        phone = request.form.get("phone", "").strip()
        course = request.form.get("course", "").strip()
        department = request.form.get("department", "").strip()
        year = request.form.get("year", "").strip()

        errors = []
        if not name:
            errors.append("Name is required.")
        if not email or not EMAIL_REGEX.match(email):
            errors.append("A valid email address is required.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        db = get_db()
        if not errors:
            existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if existing:
                errors.append("An account with this email already exists.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("register.html", form=request.form)

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = db.execute(
            "INSERT INTO users (name, email, password, role, phone, created_at, status) "
            "VALUES (?, ?, ?, 'student', ?, ?, 'active')",
            (name, email, generate_password_hash(password), phone, now),
        )
        user_id = cur.lastrowid

        # Auto-generate a simple student ID like STU2026003
        year_prefix = datetime.now().strftime("%Y")
        student_code = f"STU{year_prefix}{user_id:03d}"
        db.execute(
            "INSERT INTO student_profiles (user_id, student_id, course, department, year, mentor_id) "
            "VALUES (?, ?, ?, ?, ?, NULL)",
            (user_id, student_code, course, department, year),
        )
        add_notification(db, user_id, "Welcome!", "Your account was created successfully. Please submit your first EOD report.")
        db.commit()

        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", form={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        if user is None or not check_password_hash(user["password"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        if user["status"] != "active":
            flash("Your account has been deactivated. Please contact the administrator.", "danger")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user["id"]
        session["role"] = user["role"]
        session["name"] = user["name"]

        flash(f"Welcome back, {user['name']}!", "success")
        return redirect(url_for(f"{user['role']}_dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ----------------------------------------------------------------------
# Shared: notifications & profile
# ----------------------------------------------------------------------
@app.route("/notifications/mark-read/<int:notif_id>")
@login_required
def mark_notification_read(notif_id):
    db = get_db()
    db.execute(
        "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
        (notif_id, session["user_id"]),
    )
    db.commit()
    return redirect(request.referrer or url_for("index"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db = get_db()
    user = current_user()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "update_profile":
            name = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()
            if not name:
                flash("Name cannot be empty.", "danger")
            else:
                db.execute("UPDATE users SET name = ?, phone = ? WHERE id = ?",
                           (name, phone, user["id"]))
                if user["role"] == "student":
                    course = request.form.get("course", "").strip()
                    department = request.form.get("department", "").strip()
                    year = request.form.get("year", "").strip()
                    db.execute(
                        "UPDATE student_profiles SET course = ?, department = ?, year = ? WHERE user_id = ?",
                        (course, department, year, user["id"]),
                    )
                db.commit()
                session["name"] = name
                flash("Profile updated successfully.", "success")

        elif action == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_new_password", "")

            if not check_password_hash(user["password"], current_pw):
                flash("Current password is incorrect.", "danger")
            elif len(new_pw) < 6:
                flash("New password must be at least 6 characters long.", "danger")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
            else:
                db.execute("UPDATE users SET password = ? WHERE id = ?",
                           (generate_password_hash(new_pw), user["id"]))
                db.commit()
                flash("Password changed successfully.", "success")

        return redirect(url_for("profile"))

    student_profile = None
    if user["role"] == "student":
        student_profile = db.execute(
            "SELECT * FROM student_profiles WHERE user_id = ?", (user["id"],)
        ).fetchone()

    return render_template("profile.html", user=user, student_profile=student_profile)


# ----------------------------------------------------------------------
# STUDENT ROUTES
# ----------------------------------------------------------------------
@app.route("/student/dashboard")
@role_required("student")
def student_dashboard():
    db = get_db()
    student_id = session["user_id"]

    total_reports = db.execute(
        "SELECT COUNT(*) AS c FROM eod_reports WHERE student_id = ?", (student_id,)
    ).fetchone()["c"]

    submitted = db.execute(
        "SELECT COUNT(*) AS c FROM eod_reports WHERE student_id = ? AND status = 'Submitted'",
        (student_id,)
    ).fetchone()["c"]

    reviewed = db.execute(
        "SELECT COUNT(*) AS c FROM eod_reports WHERE student_id = ? AND status = 'Reviewed'",
        (student_id,)
    ).fetchone()["c"]

    avg_hours_row = db.execute(
        "SELECT AVG(hours_worked) AS avg_h FROM eod_reports WHERE student_id = ?", (student_id,)
    ).fetchone()
    avg_hours = round(avg_hours_row["avg_h"], 1) if avg_hours_row["avg_h"] else 0

    today = datetime.now().strftime("%Y-%m-%d")
    today_report = db.execute(
        "SELECT * FROM eod_reports WHERE student_id = ? AND report_date = ?",
        (student_id, today)
    ).fetchone()

    recent_reports = db.execute(
        "SELECT * FROM eod_reports WHERE student_id = ? ORDER BY report_date DESC LIMIT 5",
        (student_id,)
    ).fetchall()

    recent_feedback = db.execute("""
        SELECT feedback.*, eod_reports.report_date, users.name AS mentor_name
        FROM feedback
        JOIN eod_reports ON feedback.report_id = eod_reports.id
        JOIN users ON feedback.mentor_id = users.id
        WHERE eod_reports.student_id = ?
        ORDER BY feedback.created_at DESC LIMIT 5
    """, (student_id,)).fetchall()

    # Last 7 days for the weekly progress chart
    chart_labels, chart_hours = [], []
    for i in range(6, -1, -1):
        day = (datetime.now() - timedelta(days=i))
        row = db.execute(
            "SELECT hours_worked FROM eod_reports WHERE student_id = ? AND report_date = ?",
            (student_id, day.strftime("%Y-%m-%d"))
        ).fetchone()
        chart_labels.append(day.strftime("%a"))
        chart_hours.append(row["hours_worked"] if row else 0)

    progress_percentage = min(100, int((reviewed / total_reports) * 100)) if total_reports else 0

    return render_template(
        "student_dashboard.html",
        total_reports=total_reports, submitted=submitted, reviewed=reviewed,
        avg_hours=avg_hours, today_report=today_report, recent_reports=recent_reports,
        recent_feedback=recent_feedback, chart_labels=chart_labels, chart_hours=chart_hours,
        progress_percentage=progress_percentage,
    )


@app.route("/student/eod-report", methods=["GET", "POST"], defaults={"report_id": None})
@app.route("/student/eod-report/<int:report_id>", methods=["GET", "POST"])
@role_required("student")
def eod_report(report_id):
    """Create a new EOD report, or edit an existing one owned by this student."""
    db = get_db()
    student_id = session["user_id"]
    editing_report = None

    if report_id is not None:
        editing_report = db.execute(
            "SELECT * FROM eod_reports WHERE id = ? AND student_id = ?", (report_id, student_id)
        ).fetchone()
        if editing_report is None:
            abort(404)

    if request.method == "POST":
        report_date = request.form.get("report_date", "").strip()
        tasks = request.form.get("tasks", "").strip()
        completed_tasks = request.form.get("completed_tasks", "").strip()
        pending_tasks = request.form.get("pending_tasks", "").strip()
        hours_worked = request.form.get("hours_worked", "").strip()
        technologies = request.form.get("technologies", "").strip()
        learning = request.form.get("learning", "").strip()
        challenges = request.form.get("challenges", "").strip()
        solution = request.form.get("solution", "").strip()
        mentor_help = request.form.get("mentor_help", "").strip()
        tomorrow_plan = request.form.get("tomorrow_plan", "").strip()
        additional_notes = request.form.get("additional_notes", "").strip()

        errors = []
        if not report_date:
            errors.append("Report date is required.")
        else:
            try:
                datetime.strptime(report_date, "%Y-%m-%d")
            except ValueError:
                errors.append("Report date is not a valid date.")
        if not tasks:
            errors.append("Today's tasks field is required.")
        try:
            hours_worked_val = float(hours_worked)
            if hours_worked_val < 0 or hours_worked_val > 24:
                errors.append("Hours worked must be between 0 and 24.")
        except ValueError:
            errors.append("Hours worked must be a valid number.")
            hours_worked_val = 0

        # Prevent duplicate report for same student + date (skip check when editing same record)
        if not errors:
            dup = db.execute(
                "SELECT id FROM eod_reports WHERE student_id = ? AND report_date = ? AND id != ?",
                (student_id, report_date, report_id or 0)
            ).fetchone()
            if dup:
                errors.append("You have already submitted a report for this date.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("eod_report.html", report=request.form, editing_report=editing_report)

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if editing_report:
            db.execute("""
                UPDATE eod_reports SET report_date=?, tasks=?, completed_tasks=?, pending_tasks=?,
                    hours_worked=?, technologies=?, learning=?, challenges=?, solution=?,
                    mentor_help=?, tomorrow_plan=?, additional_notes=?, updated_at=?
                WHERE id = ? AND student_id = ?
            """, (report_date, tasks, completed_tasks, pending_tasks, hours_worked_val,
                  technologies, learning, challenges, solution, mentor_help, tomorrow_plan,
                  additional_notes, now, report_id, student_id))
            flash("EOD report updated successfully.", "success")
        else:
            db.execute("""
                INSERT INTO eod_reports
                (student_id, report_date, tasks, completed_tasks, pending_tasks, hours_worked,
                 technologies, learning, challenges, solution, mentor_help, tomorrow_plan,
                 additional_notes, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Submitted', ?, ?)
            """, (student_id, report_date, tasks, completed_tasks, pending_tasks, hours_worked_val,
                  technologies, learning, challenges, solution, mentor_help, tomorrow_plan,
                  additional_notes, now, now))
            flash("EOD report submitted successfully.", "success")

        db.commit()
        return redirect(url_for("report_history"))

    return render_template("eod_report.html", report=editing_report, editing_report=editing_report)


@app.route("/student/reports")
@role_required("student")
def report_history():
    db = get_db()
    student_id = session["user_id"]

    status_filter = request.args.get("status", "")
    date_filter = request.args.get("date", "")
    page = max(1, request.args.get("page", 1, type=int))
    per_page = Config.REPORTS_PER_PAGE

    query = "SELECT * FROM eod_reports WHERE student_id = ?"
    params = [student_id]
    if status_filter:
        query += " AND status = ?"
        params.append(status_filter)
    if date_filter:
        query += " AND report_date = ?"
        params.append(date_filter)

    total = db.execute(f"SELECT COUNT(*) AS c FROM ({query})", params).fetchone()["c"]
    query += " ORDER BY report_date DESC LIMIT ? OFFSET ?"
    params += [per_page, (page - 1) * per_page]
    reports = db.execute(query, params).fetchall()

    total_pages = max(1, (total + per_page - 1) // per_page)

    return render_template(
        "report_history.html", reports=reports, status_filter=status_filter,
        date_filter=date_filter, page=page, total_pages=total_pages,
    )


@app.route("/student/report/<int:report_id>")
@role_required("student")
def student_report_details(report_id):
    db = get_db()
    report = db.execute(
        "SELECT * FROM eod_reports WHERE id = ? AND student_id = ?",
        (report_id, session["user_id"])
    ).fetchone()
    if report is None:
        abort(404)

    feedback_list = db.execute("""
        SELECT feedback.*, users.name AS mentor_name FROM feedback
        JOIN users ON feedback.mentor_id = users.id
        WHERE report_id = ? ORDER BY feedback.created_at DESC
    """, (report_id,)).fetchall()

    return render_template("report_details.html", report=report, feedback_list=feedback_list, back_url=url_for("report_history"))


@app.route("/student/weekly-report")
@role_required("student")
def weekly_report():
    db = get_db()
    student_id = session["user_id"]

    start_of_week = datetime.now() - timedelta(days=datetime.now().weekday())
    days = []
    for i in range(7):
        day = start_of_week + timedelta(days=i)
        row = db.execute(
            "SELECT * FROM eod_reports WHERE student_id = ? AND report_date = ?",
            (student_id, day.strftime("%Y-%m-%d"))
        ).fetchone()
        days.append({"date": day, "report": row})

    total_hours = sum((d["report"]["hours_worked"] if d["report"] else 0) for d in days)

    return render_template("weekly_report.html", days=days, total_hours=total_hours)


@app.route("/student/analytics")
@role_required("student")
def student_analytics():
    db = get_db()
    student_id = session["user_id"]

    status_counts = db.execute("""
        SELECT status, COUNT(*) AS c FROM eod_reports WHERE student_id = ? GROUP BY status
    """, (student_id,)).fetchall()

    labels, values = [], []
    for row in status_counts:
        labels.append(row["status"])
        values.append(row["c"])

    monthly = db.execute("""
        SELECT strftime('%Y-%m', report_date) AS month, COUNT(*) AS c
        FROM eod_reports WHERE student_id = ?
        GROUP BY month ORDER BY month
    """, (student_id,)).fetchall()
    month_labels = [r["month"] for r in monthly]
    month_values = [r["c"] for r in monthly]

    return render_template(
        "analytics.html", labels=labels, values=values,
        month_labels=month_labels, month_values=month_values,
    )


# ----------------------------------------------------------------------
# MENTOR ROUTES
# ----------------------------------------------------------------------
@app.route("/mentor/dashboard")
@role_required("mentor")
def mentor_dashboard():
    db = get_db()
    mentor_id = session["user_id"]

    total_students = db.execute(
        "SELECT COUNT(*) AS c FROM student_profiles WHERE mentor_id = ?", (mentor_id,)
    ).fetchone()["c"]

    today = datetime.now().strftime("%Y-%m-%d")
    submitted_today = db.execute("""
        SELECT COUNT(*) AS c FROM eod_reports r
        JOIN student_profiles sp ON r.student_id = sp.user_id
        WHERE sp.mentor_id = ? AND r.report_date = ?
    """, (mentor_id, today)).fetchone()["c"]

    waiting_review = db.execute("""
        SELECT COUNT(*) AS c FROM eod_reports r
        JOIN student_profiles sp ON r.student_id = sp.user_id
        WHERE sp.mentor_id = ? AND r.status = 'Submitted'
    """, (mentor_id,)).fetchone()["c"]

    reviewed = db.execute("""
        SELECT COUNT(*) AS c FROM eod_reports r
        JOIN student_profiles sp ON r.student_id = sp.user_id
        WHERE sp.mentor_id = ? AND r.status = 'Reviewed'
    """, (mentor_id,)).fetchone()["c"]

    recent_reports = db.execute("""
        SELECT r.*, u.name AS student_name FROM eod_reports r
        JOIN student_profiles sp ON r.student_id = sp.user_id
        JOIN users u ON r.student_id = u.id
        WHERE sp.mentor_id = ? ORDER BY r.created_at DESC LIMIT 8
    """, (mentor_id,)).fetchall()

    # Students needing attention: no report submitted today
    students_needing_attention = db.execute("""
        SELECT u.id, u.name, sp.student_id AS code FROM student_profiles sp
        JOIN users u ON sp.user_id = u.id
        WHERE sp.mentor_id = ? AND u.id NOT IN (
            SELECT student_id FROM eod_reports WHERE report_date = ?
        )
    """, (mentor_id, today)).fetchall()

    # Chart: reports per day over last 7 days for this mentor's students
    chart_labels, chart_counts = [], []
    for i in range(6, -1, -1):
        day = datetime.now() - timedelta(days=i)
        c = db.execute("""
            SELECT COUNT(*) AS c FROM eod_reports r
            JOIN student_profiles sp ON r.student_id = sp.user_id
            WHERE sp.mentor_id = ? AND r.report_date = ?
        """, (mentor_id, day.strftime("%Y-%m-%d"))).fetchone()["c"]
        chart_labels.append(day.strftime("%a"))
        chart_counts.append(c)

    return render_template(
        "mentor_dashboard.html", total_students=total_students, submitted_today=submitted_today,
        waiting_review=waiting_review, reviewed=reviewed, recent_reports=recent_reports,
        students_needing_attention=students_needing_attention,
        chart_labels=chart_labels, chart_counts=chart_counts,
    )


@app.route("/mentor/students")
@role_required("mentor")
def mentor_students():
    db = get_db()
    mentor_id = session["user_id"]
    search = request.args.get("q", "").strip()

    query = """
        SELECT u.id, u.name, u.email, u.phone, sp.student_id AS code, sp.course, sp.department, sp.year
        FROM student_profiles sp JOIN users u ON sp.user_id = u.id
        WHERE sp.mentor_id = ?
    """
    params = [mentor_id]
    if search:
        query += " AND (u.name LIKE ? OR sp.student_id LIKE ? OR sp.course LIKE ?)"
        like = f"%{search}%"
        params += [like, like, like]
    query += " ORDER BY u.name"

    students = db.execute(query, params).fetchall()
    return render_template("student_reports.html", mode="students", students=students, search=search)


@app.route("/mentor/reports")
@role_required("mentor")
def mentor_reports():
    db = get_db()
    mentor_id = session["user_id"]

    student_filter = request.args.get("student", "")
    date_filter = request.args.get("date", "")
    status_filter = request.args.get("status", "")
    page = max(1, request.args.get("page", 1, type=int))
    per_page = Config.REPORTS_PER_PAGE

    query = """
        SELECT r.*, u.name AS student_name FROM eod_reports r
        JOIN student_profiles sp ON r.student_id = sp.user_id
        JOIN users u ON r.student_id = u.id
        WHERE sp.mentor_id = ?
    """
    params = [mentor_id]
    if student_filter:
        query += " AND r.student_id = ?"
        params.append(student_filter)
    if date_filter:
        query += " AND r.report_date = ?"
        params.append(date_filter)
    if status_filter:
        query += " AND r.status = ?"
        params.append(status_filter)

    total = db.execute(f"SELECT COUNT(*) AS c FROM ({query})", params).fetchone()["c"]
    query += " ORDER BY r.report_date DESC LIMIT ? OFFSET ?"
    params += [per_page, (page - 1) * per_page]
    reports = db.execute(query, params).fetchall()
    total_pages = max(1, (total + per_page - 1) // per_page)

    students = db.execute("""
        SELECT u.id, u.name FROM student_profiles sp JOIN users u ON sp.user_id = u.id
        WHERE sp.mentor_id = ? ORDER BY u.name
    """, (mentor_id,)).fetchall()

    return render_template(
        "student_reports.html", mode="reports", reports=reports, students=students,
        student_filter=student_filter, date_filter=date_filter, status_filter=status_filter,
        page=page, total_pages=total_pages,
    )


def _mentor_owns_report(db, mentor_id, report_id):
    return db.execute("""
        SELECT r.* FROM eod_reports r
        JOIN student_profiles sp ON r.student_id = sp.user_id
        WHERE r.id = ? AND sp.mentor_id = ?
    """, (report_id, mentor_id)).fetchone()


@app.route("/mentor/report/<int:report_id>")
@role_required("mentor")
def mentor_report_details(report_id):
    db = get_db()
    report = _mentor_owns_report(db, session["user_id"], report_id)
    if report is None:
        abort(404)
    student = db.execute("SELECT * FROM users WHERE id = ?", (report["student_id"],)).fetchone()
    feedback_list = db.execute("""
        SELECT feedback.*, users.name AS mentor_name FROM feedback
        JOIN users ON feedback.mentor_id = users.id
        WHERE report_id = ? ORDER BY feedback.created_at DESC
    """, (report_id,)).fetchall()
    return render_template("report_details.html", report=report, student=student,
                            feedback_list=feedback_list, back_url=url_for("mentor_reports"))


@app.route("/mentor/review/<int:report_id>", methods=["GET", "POST"])
@role_required("mentor")
def review_report(report_id):
    db = get_db()
    mentor_id = session["user_id"]
    report = _mentor_owns_report(db, mentor_id, report_id)
    if report is None:
        abort(404)
    student = db.execute("SELECT * FROM users WHERE id = ?", (report["student_id"],)).fetchone()

    if request.method == "POST":
        new_status = request.form.get("status")
        valid_statuses = ("Pending", "Submitted", "Reviewed", "Requires Improvement")
        if new_status not in valid_statuses:
            flash("Invalid status selected.", "danger")
        else:
            db.execute("UPDATE eod_reports SET status = ?, updated_at = ? WHERE id = ?",
                       (new_status, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), report_id))
            db.commit()
            add_notification(db, report["student_id"], "Report status updated",
                              f"Your EOD report for {report['report_date']} is now '{new_status}'.")
            db.commit()
            flash("Report status updated.", "success")
        return redirect(url_for("review_report", report_id=report_id))

    feedback_list = db.execute("""
        SELECT feedback.*, users.name AS mentor_name FROM feedback
        JOIN users ON feedback.mentor_id = users.id
        WHERE report_id = ? ORDER BY feedback.created_at DESC
    """, (report_id,)).fetchall()

    return render_template("review_report.html", report=report, student=student, feedback_list=feedback_list)


@app.route("/mentor/feedback/<int:report_id>", methods=["GET", "POST"])
@role_required("mentor")
def give_feedback(report_id):
    db = get_db()
    mentor_id = session["user_id"]
    report = _mentor_owns_report(db, mentor_id, report_id)
    if report is None:
        abort(404)
    student = db.execute("SELECT * FROM users WHERE id = ?", (report["student_id"],)).fetchone()

    if request.method == "POST":
        feedback_text = request.form.get("feedback_text", "").strip()
        rating = request.form.get("rating", "")

        errors = []
        if not feedback_text:
            errors.append("Feedback text is required.")
        try:
            rating_val = int(rating)
            if rating_val < 1 or rating_val > 5:
                errors.append("Rating must be between 1 and 5.")
        except ValueError:
            errors.append("Please select a rating.")
            rating_val = None

        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            db.execute(
                "INSERT INTO feedback (report_id, mentor_id, feedback_text, rating, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (report_id, mentor_id, feedback_text, rating_val, now),
            )
            db.execute("UPDATE eod_reports SET status = 'Reviewed', updated_at = ? WHERE id = ?",
                       (now, report_id))
            add_notification(db, report["student_id"], "New feedback received",
                              f"Your mentor added feedback on your {report['report_date']} report.")
            db.commit()
            flash("Feedback submitted successfully.", "success")
            return redirect(url_for("mentor_report_details", report_id=report_id))

    feedback_list = db.execute("""
        SELECT feedback.*, users.name AS mentor_name FROM feedback
        JOIN users ON feedback.mentor_id = users.id
        WHERE report_id = ? ORDER BY feedback.created_at DESC
    """, (report_id,)).fetchall()

    return render_template("feedback.html", report=report, student=student, feedback_list=feedback_list)


# ----------------------------------------------------------------------
# ADMIN ROUTES
# ----------------------------------------------------------------------
@app.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    db = get_db()

    total_students = db.execute("SELECT COUNT(*) AS c FROM users WHERE role='student'").fetchone()["c"]
    total_mentors = db.execute("SELECT COUNT(*) AS c FROM users WHERE role='mentor'").fetchone()["c"]
    total_reports = db.execute("SELECT COUNT(*) AS c FROM eod_reports").fetchone()["c"]

    today = datetime.now().strftime("%Y-%m-%d")
    submitted_today = db.execute(
        "SELECT COUNT(*) AS c FROM eod_reports WHERE report_date = ?", (today,)
    ).fetchone()["c"]
    pending = db.execute(
        "SELECT COUNT(*) AS c FROM eod_reports WHERE status IN ('Pending','Submitted')"
    ).fetchone()["c"]
    reviewed = db.execute(
        "SELECT COUNT(*) AS c FROM eod_reports WHERE status = 'Reviewed'"
    ).fetchone()["c"]
    active_users = db.execute("SELECT COUNT(*) AS c FROM users WHERE status='active'").fetchone()["c"]

    # Daily submissions, last 7 days
    daily_labels, daily_counts = [], []
    for i in range(6, -1, -1):
        day = datetime.now() - timedelta(days=i)
        c = db.execute(
            "SELECT COUNT(*) AS c FROM eod_reports WHERE report_date = ?",
            (day.strftime("%Y-%m-%d"),)
        ).fetchone()["c"]
        daily_labels.append(day.strftime("%a"))
        daily_counts.append(c)

    # Weekly submissions, last 6 weeks
    weekly_labels, weekly_counts = [], []
    for i in range(5, -1, -1):
        week_start = datetime.now() - timedelta(weeks=i, days=datetime.now().weekday())
        week_end = week_start + timedelta(days=6)
        c = db.execute(
            "SELECT COUNT(*) AS c FROM eod_reports WHERE report_date BETWEEN ? AND ?",
            (week_start.strftime("%Y-%m-%d"), week_end.strftime("%Y-%m-%d"))
        ).fetchone()["c"]
        weekly_labels.append(week_start.strftime("%d %b"))
        weekly_counts.append(c)

    # Mentor activity: reports reviewed by each mentor
    mentor_activity = db.execute("""
        SELECT u.name, COUNT(f.id) AS review_count FROM users u
        LEFT JOIN feedback f ON f.mentor_id = u.id
        WHERE u.role = 'mentor' GROUP BY u.id ORDER BY review_count DESC
    """).fetchall()

    return render_template(
        "admin_dashboard.html", total_students=total_students, total_mentors=total_mentors,
        total_reports=total_reports, submitted_today=submitted_today, pending=pending,
        reviewed=reviewed, active_users=active_users,
        daily_labels=daily_labels, daily_counts=daily_counts,
        weekly_labels=weekly_labels, weekly_counts=weekly_counts,
        mentor_activity=mentor_activity,
    )


@app.route("/admin/students", methods=["GET", "POST"])
@role_required("admin")
def manage_students():
    db = get_db()

    if request.method == "POST":
        action = request.form.get("action")
        user_id = request.form.get("user_id")

        if action == "assign_mentor":
            mentor_id = request.form.get("mentor_id") or None
            db.execute("UPDATE student_profiles SET mentor_id = ? WHERE user_id = ?", (mentor_id, user_id))
            db.commit()
            flash("Mentor assignment updated.", "success")
        elif action == "toggle_status":
            user = db.execute("SELECT status FROM users WHERE id = ?", (user_id,)).fetchone()
            new_status = "inactive" if user["status"] == "active" else "active"
            db.execute("UPDATE users SET status = ? WHERE id = ?", (new_status, user_id))
            db.commit()
            flash(f"Student status changed to {new_status}.", "success")
        elif action == "delete":
            db.execute("DELETE FROM users WHERE id = ?", (user_id,))
            db.commit()
            flash("Student deleted.", "success")

        return redirect(url_for("manage_students"))

    search = request.args.get("q", "").strip()
    query = """
        SELECT u.*, sp.student_id AS code, sp.course, sp.department, sp.year, sp.mentor_id,
               m.name AS mentor_name
        FROM users u
        LEFT JOIN student_profiles sp ON sp.user_id = u.id
        LEFT JOIN users m ON sp.mentor_id = m.id
        WHERE u.role = 'student'
    """
    params = []
    if search:
        query += " AND (u.name LIKE ? OR u.email LIKE ? OR sp.student_id LIKE ?)"
        like = f"%{search}%"
        params += [like, like, like]
    query += " ORDER BY u.name"

    students = db.execute(query, params).fetchall()
    mentors = db.execute("SELECT id, name FROM users WHERE role='mentor' ORDER BY name").fetchall()

    return render_template("manage_students.html", students=students, mentors=mentors, search=search)


@app.route("/admin/mentors", methods=["GET", "POST"])
@role_required("admin")
def manage_mentors():
    db = get_db()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "add_mentor":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            phone = request.form.get("phone", "").strip()

            errors = []
            if not name:
                errors.append("Name is required.")
            if not email or not EMAIL_REGEX.match(email):
                errors.append("A valid email is required.")
            if len(password) < 6:
                errors.append("Password must be at least 6 characters.")
            if not errors and db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
                errors.append("A user with this email already exists.")

            if errors:
                for e in errors:
                    flash(e, "danger")
            else:
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                db.execute(
                    "INSERT INTO users (name, email, password, role, phone, created_at, status) "
                    "VALUES (?, ?, ?, 'mentor', ?, ?, 'active')",
                    (name, email, generate_password_hash(password), phone, now),
                )
                db.commit()
                flash("Mentor added successfully.", "success")

        elif action == "toggle_status":
            user_id = request.form.get("user_id")
            user = db.execute("SELECT status FROM users WHERE id = ?", (user_id,)).fetchone()
            new_status = "inactive" if user["status"] == "active" else "active"
            db.execute("UPDATE users SET status = ? WHERE id = ?", (new_status, user_id))
            db.commit()
            flash(f"Mentor status changed to {new_status}.", "success")

        elif action == "delete":
            user_id = request.form.get("user_id")
            db.execute("DELETE FROM users WHERE id = ?", (user_id,))
            db.commit()
            flash("Mentor deleted.", "success")

        return redirect(url_for("manage_mentors"))

    mentors = db.execute("""
        SELECT u.*, (SELECT COUNT(*) FROM student_profiles sp WHERE sp.mentor_id = u.id) AS student_count
        FROM users u WHERE role='mentor' ORDER BY u.name
    """).fetchall()

    return render_template("manage_mentors.html", mentors=mentors)


@app.route("/admin/reports")
@role_required("admin")
def admin_reports():
    db = get_db()

    status_filter = request.args.get("status", "")
    course_filter = request.args.get("course", "")
    date_filter = request.args.get("date", "")
    page = max(1, request.args.get("page", 1, type=int))
    per_page = Config.REPORTS_PER_PAGE

    query = """
        SELECT r.*, u.name AS student_name, sp.course
        FROM eod_reports r
        JOIN users u ON r.student_id = u.id
        LEFT JOIN student_profiles sp ON sp.user_id = u.id
        WHERE 1=1
    """
    params = []
    if status_filter:
        query += " AND r.status = ?"
        params.append(status_filter)
    if course_filter:
        query += " AND sp.course = ?"
        params.append(course_filter)
    if date_filter:
        query += " AND r.report_date = ?"
        params.append(date_filter)

    total = db.execute(f"SELECT COUNT(*) AS c FROM ({query})", params).fetchone()["c"]
    query += " ORDER BY r.report_date DESC LIMIT ? OFFSET ?"
    params += [per_page, (page - 1) * per_page]
    reports = db.execute(query, params).fetchall()
    total_pages = max(1, (total + per_page - 1) // per_page)

    courses = db.execute("SELECT DISTINCT course FROM student_profiles WHERE course IS NOT NULL AND course != ''").fetchall()

    return render_template(
        "student_reports.html", mode="admin_reports", reports=reports, courses=courses,
        status_filter=status_filter, course_filter=course_filter, date_filter=date_filter,
        page=page, total_pages=total_pages,
    )


@app.route("/admin/report/<int:report_id>")
@role_required("admin")
def admin_report_details(report_id):
    db = get_db()
    report = db.execute("SELECT * FROM eod_reports WHERE id = ?", (report_id,)).fetchone()
    if report is None:
        abort(404)
    student = db.execute("SELECT * FROM users WHERE id = ?", (report["student_id"],)).fetchone()
    feedback_list = db.execute("""
        SELECT feedback.*, users.name AS mentor_name FROM feedback
        JOIN users ON feedback.mentor_id = users.id
        WHERE report_id = ? ORDER BY feedback.created_at DESC
    """, (report_id,)).fetchall()
    return render_template("report_details.html", report=report, student=student,
                            feedback_list=feedback_list, back_url=url_for("admin_reports"))


@app.route("/admin/users", methods=["GET", "POST"])
@role_required("admin")
def manage_users():
    """A combined view of all users (students + mentors + admins) for the admin."""
    db = get_db()

    if request.method == "POST":
        user_id = request.form.get("user_id")
        action = request.form.get("action")
        if action == "toggle_status":
            user = db.execute("SELECT status FROM users WHERE id = ?", (user_id,)).fetchone()
            new_status = "inactive" if user["status"] == "active" else "active"
            db.execute("UPDATE users SET status = ? WHERE id = ?", (new_status, user_id))
            db.commit()
            flash(f"User status changed to {new_status}.", "success")
        elif action == "delete":
            db.execute("DELETE FROM users WHERE id = ?", (user_id,))
            db.commit()
            flash("User deleted.", "success")
        return redirect(url_for("manage_users"))

    users = db.execute("SELECT * FROM users ORDER BY role, name").fetchall()
    return render_template("manage_students.html", students=users, mentors=[], search="", all_users_view=True)


# ----------------------------------------------------------------------
# Error handlers
# ----------------------------------------------------------------------
@app.errorhandler(404)
def not_found_error(error):
    return render_template("errors/404.html"), 404


@app.errorhandler(403)
def forbidden_error(error):
    return render_template("errors/403.html"), 403


@app.errorhandler(500)
def internal_error(error):
    return render_template("errors/500.html"), 500


@app.errorhandler(sqlite3.Error)
def database_error(error):
    return render_template("errors/500.html", message="A database error occurred."), 500


# ----------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------
if __name__ == "__main__":
    init_db()  # Creates tables + demo data if they don't already exist
    app.run(debug=True)