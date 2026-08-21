# EOD Student Daily Report Management System

A complete, professional **End-of-Day (EOD) Student Daily Report Management System** built with
**Python Flask, SQLite, HTML5, CSS3, and JavaScript**. Designed for college final-year projects
and internship demonstrations.

---

## 1. Project Introduction

This web application allows **students** to submit daily EOD reports, **mentors** to review those
reports and provide feedback, and **administrators** to manage students, mentors, and overall
system analytics — all through a modern, responsive dashboard interface.

---

## 2. Features

- Role-based authentication (Student / Mentor / Admin) with secure password hashing
- Student EOD report submission, editing, and history with duplicate-date prevention
- Mentor review workflow: change report status, leave ratings + feedback
- Admin panel: manage students, manage mentors, assign mentors to students, view all reports
- Dashboards with live Chart.js analytics (weekly progress, submissions, status breakdown)
- Notifications system (report reviewed, feedback added, etc.)
- Search, filtering, and pagination on report tables
- Fully responsive design with a collapsible sidebar for mobile
- Friendly custom error pages (404 / 403 / 500)

---

## 3. Technology Stack

| Layer          | Technology                          |
|----------------|--------------------------------------|
| Backend        | Python 3, Flask                      |
| Database       | SQLite (via Python's `sqlite3`)      |
| Frontend       | HTML5, CSS3, Vanilla JavaScript      |
| Templates      | Jinja2                               |
| Charts         | Chart.js (CDN)                       |
| Icons          | Font Awesome (CDN)                   |
| Auth           | Flask sessions + Werkzeug hashing    |

---

## 4. Folder Structure

```
EOD-Project/
│
├── app.py                  # Main Flask application & routes
├── config.py                # App configuration
├── database.py               # Database connection + schema + seed data
├── requirements.txt
├── README.md
│
├── database/
│   └── eod.db                # Created automatically on first run
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── student_dashboard.html
│   ├── eod_report.html
│   ├── report_history.html
│   ├── report_details.html
│   ├── weekly_report.html
│   ├── analytics.html
│   ├── profile.html
│   ├── mentor_dashboard.html
│   ├── student_reports.html   # shared: mentor students/reports + admin reports list
│   ├── review_report.html
│   ├── feedback.html
│   ├── admin_dashboard.html
│   ├── manage_students.html   # also reused for "Manage Users"
│   ├── manage_mentors.html
│   ├── partials/
│   │   ├── flash.html
│   │   └── status_badge.html
│   └── errors/
│       ├── 404.html
│       ├── 403.html
│       └── 500.html
│
├── static/
│   ├── css/style.css
│   ├── js/script.js
│   └── images/logo.png
│
└── instance/
```

---

## 5. Installation & Setup (Windows / VS Code)

### Step 1 — Open the project folder

```powershell
cd EOD-Project
```

### Step 2 — Create a virtual environment

```powershell
python -m venv venv
```

### Step 3 — Activate the virtual environment

```powershell
venv\Scripts\activate
```

> If PowerShell blocks the activation script, run PowerShell as Administrator and execute:
> `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`

### Step 4 — Install requirements

```powershell
pip install -r requirements.txt
```

### Step 5 — Run the application

```powershell
python app.py
```

The database (`database/eod.db`) and demo accounts are created **automatically** the first time
you run the app — there is no separate "init" command needed. If you ever want to reset the
database, just delete `database/eod.db` and run `python app.py` again.

### Step 6 — Open in your browser

```
http://127.0.0.1:5000
```

---

## 6. Demo Login Credentials

> ⚠️ These are **development/demo accounts** created automatically for testing. Change or remove
> them before deploying to a real environment.

| Role    | Email                | Password    |
|---------|-----------------------|-------------|
| Admin   | admin@example.com     | admin123    |
| Mentor  | mentor@example.com    | mentor123   |
| Student | student@example.com   | student123  |

You can also register a brand-new student account from the **Register** page.

---

## 7. How Students Submit EOD Reports

1. Log in with a student account (or register a new one).
2. From the Student Dashboard, click **"Submit EOD Report"**.
3. Fill in the report date, tasks, hours worked, technologies used, learnings, challenges, and
   tomorrow's plan.
4. Submit — the system prevents submitting more than one report for the same date.
5. View submitted reports under **Report History**, and edit any report that is still
   `Pending` or `Submitted` (not yet reviewed).
6. Mentor feedback appears on the report's detail page and on the dashboard.

## 8. How Mentors Review Reports

1. Log in with a mentor account.
2. **My Students** shows everyone assigned to you; **Student Reports** shows all their EOD
   reports with search/filter by student, date, and status.
3. Open a report and click **Review** to update its status
   (`Pending`, `Submitted`, `Reviewed`, `Requires Improvement`).
4. Click **Feedback** to leave a written comment plus a 1–5 star rating — this automatically
   marks the report as `Reviewed` and notifies the student.

## 9. How Admins Manage the System

1. Log in with the admin account.
2. **Admin Dashboard** shows system-wide totals and charts (daily/weekly submissions, mentor
   activity).
3. **Manage Students** — search students, assign/reassign a mentor, activate/deactivate, or
   delete an account.
4. **Manage Mentors** — add new mentor accounts, and activate/deactivate/delete existing ones.
5. **All EOD Reports** — browse every report in the system with filters for status, course, and
   date.
6. **Manage Users** — a combined view of every account (student, mentor, admin) in the system.

---

## 10. Database Schema (Summary)

- **users** — all accounts (students, mentors, admins), with hashed passwords and status.
- **student_profiles** — extra student fields (student ID, course, department, year, mentor_id).
- **eod_reports** — one row per submitted EOD report; `UNIQUE(student_id, report_date)` prevents
  duplicate submissions for the same day.
- **feedback** — mentor feedback + rating tied to a specific report.
- **notifications** — in-app notifications per user.

---

## 11. Security Notes

- Passwords are hashed with Werkzeug's `generate_password_hash` / `check_password_hash` —
  plain-text passwords are never stored.
- All SQL queries use parameterized statements (`?` placeholders) to prevent SQL injection.
- Role-based route decorators (`@login_required`, `@role_required(...)`) block students from
  reaching mentor/admin pages and mentors from reaching admin pages.
- Server-side validation covers required fields, numeric hours, valid dates, and duplicate
  report prevention.

---

## 12. Troubleshooting

| Problem | Solution |
|---|---|
| `'flask' is not recognized` | Make sure the virtual environment is activated (`venv\Scripts\activate`) before running `pip install` or `python app.py`. |
| Port 5000 already in use | Stop the other process, or run `app.run(debug=True, port=5050)` in `app.py` and open that port instead. |
| Database looks empty / missing demo accounts | Delete `database/eod.db` and restart the app — it will be recreated with seed data. |
| Styles/icons not loading | Check your internet connection — Font Awesome and Chart.js load from a CDN. |
| `sqlite3.OperationalError: database is locked` | Close any other program (e.g. DB Browser for SQLite) that has `eod.db` open, then retry. |
| Changes to templates not showing | Make sure Flask is running with `debug=True` (already set in `app.py`), then hard-refresh the browser (Ctrl+F5). |

---

## 13. Future Enhancements

- Email notifications when a report is reviewed or feedback is added
- Export reports to PDF/Excel
- Mentor-to-mentor student reassignment history log
- Rich text editor for report fields
- Dark mode toggle
- REST API layer for a future mobile app
- Automated reminders for students who haven't submitted a report by end of day

---

## License

This project is provided as a college/internship demonstration project and may be freely used
and modified for educational purposes.
_______________________________________________________________________________________________________
DONE BY : Enrollment ID:A2579 | Name: ASHWIN RAJ.A
          Enrollment ID:A2580 | Name: KARTHICK RAJA.R
          Enrollment ID:A2521 | Name: MOHAMED ARZADH.S 
          Enrollment ID:A2520 | Name: AASIM.Z
