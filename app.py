
import os
import re
import sqlite3
import logging
import secrets
import hmac

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, abort
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from apscheduler.schedulers.background import BackgroundScheduler

try:
    from twilio.rest import Client
except ImportError:
    Client = None


app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "change-this-secret-before-deployment"
)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

DATABASE = os.environ.get(
    "DATABASE_PATH",
    os.path.join(BASE_DIR, "tasks.db")
)

TIMEZONE = ZoneInfo("Asia/Kolkata")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# DATABASE CONNECTION

def get_db_connection():

    connection = sqlite3.connect(DATABASE, timeout=30)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# CREATE TABLES

def create_tables():

    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT UNIQUE,
            username TEXT UNIQUE,
            password_hash TEXT NOT NULL,
            sms_opt_in INTEGER DEFAULT 0,
            created_at TEXT
        )
    """)

    demo = connection.execute(
        "SELECT id FROM users WHERE username = ?",
        ("student",)
    ).fetchone()

    if demo is None:

        connection.execute("""
            INSERT INTO users
            (id, full_name, username, password_hash, created_at)
            VALUES (1, ?, ?, ?, ?)
        """, (
            "Demo Student",
            "student",
            generate_password_hash("student123"),
            datetime.now(TIMEZONE).isoformat()
        ))

    connection.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            completed INTEGER DEFAULT 0,
            user_id INTEGER NOT NULL DEFAULT 1,
            due_at TEXT,
            priority TEXT DEFAULT 'Medium',
            reminder_sent INTEGER DEFAULT 0,
            created_at TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(tasks)")
    }

    migrations = {
        "user_id": "ALTER TABLE tasks ADD COLUMN user_id INTEGER NOT NULL DEFAULT 1",
        "due_at": "ALTER TABLE tasks ADD COLUMN due_at TEXT",
        "priority": "ALTER TABLE tasks ADD COLUMN priority TEXT DEFAULT 'Medium'",
        "reminder_sent": "ALTER TABLE tasks ADD COLUMN reminder_sent INTEGER DEFAULT 0",
        "created_at": "ALTER TABLE tasks ADD COLUMN created_at TEXT"
    }

    for column, sql in migrations.items():

        if column not in columns:
            connection.execute(sql)

    connection.execute("""
        UPDATE tasks
        SET created_at = ?
        WHERE created_at IS NULL
    """, (datetime.now(TIMEZONE).isoformat(),))

    connection.commit()
    connection.close()


# SECURITY

def current_user_id():
    return session.get("user_id")


@app.context_processor
def inject_helpers():

    return {
        "csrf_token": csrf_token
    }


def csrf_token():

    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)

    return session["_csrf_token"]


@app.before_request
def protect_posts():

    if request.method == "POST":

        submitted = request.form.get("_csrf_token", "")
        expected = session.get("_csrf_token", "")

        if not submitted or not expected:
            abort(400)

        if not hmac.compare_digest(submitted, expected):
            abort(400)


def login_required():

    if not current_user_id():
        return redirect(url_for("login"))

    return None


def valid_phone(phone):

    return bool(
        re.fullmatch(r"\+[1-9]\d{7,14}", phone)
    )


# LOGIN

@app.route("/", methods=["GET", "POST"])
def login():

    if current_user_id():
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        login_id = request.form.get("login_id", "").strip()
        password = request.form.get("password", "")

        connection = get_db_connection()

        user = connection.execute("""
            SELECT * FROM users
            WHERE phone = ? OR username = ?
        """, (login_id, login_id)).fetchone()

        connection.close()

        if user and check_password_hash(
            user["password_hash"], password
        ):

            session.clear()

            session["user_id"] = user["id"]
            session["full_name"] = user["full_name"]
            session["phone"] = user["phone"]
            session["_csrf_token"] = secrets.token_urlsafe(32)

            return redirect(url_for("dashboard"))

        flash("Invalid login details.", "error")

    return render_template("login.html")


# REGISTER

@app.route("/register", methods=["GET", "POST"])
def register():

    if current_user_id():
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        sms_opt_in = (
            1 if request.form.get("sms_opt_in") == "on" else 0
        )

        if len(name) < 2:

            flash("Enter your full name.", "error")

        elif not valid_phone(phone):

            flash("Use international mobile format, e.g. +919876543210.", "error")

        elif len(password) < 8:

            flash("Password must contain at least 8 characters.", "error")

        elif password != confirm:

            flash("Passwords do not match.", "error")

        else:

            connection = get_db_connection()

            try:

                connection.execute("""
                    INSERT INTO users
                    (full_name, phone, password_hash, sms_opt_in, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    name,
                    phone,
                    generate_password_hash(password),
                    sms_opt_in,
                    datetime.now(TIMEZONE).isoformat()
                ))

                connection.commit()

                flash("Registration successful. Please login.", "success")

                return redirect(url_for("login"))

            except sqlite3.IntegrityError:

                flash("Mobile number already registered.", "error")

            finally:

                connection.close()

    return render_template("register.html")


# DASHBOARD

@app.route("/dashboard")
def dashboard():

    response = login_required()

    if response:
        return response

    connection = get_db_connection()

    tasks = connection.execute("""
        SELECT * FROM tasks
        WHERE user_id = ?
        ORDER BY
        CASE WHEN completed = 0 THEN 0 ELSE 1 END,
        CASE priority
            WHEN 'High' THEN 1
            WHEN 'Medium' THEN 2
            ELSE 3
        END,
        due_at ASC
    """, (current_user_id(),)).fetchall()

    user = connection.execute(
        "SELECT * FROM users WHERE id = ?",
        (current_user_id(),)
    ).fetchone()

    connection.close()

    total = len(tasks)

    completed = sum(
        task["completed"] for task in tasks
    )

    pending = total - completed

    progress = (
        round(completed / total * 100)
        if total else 0
    )

    high_priority = sum(
        1 for task in tasks
        if task["priority"] == "High"
        and not task["completed"]
    )

    return render_template(
        "dashboard.html",
        tasks=tasks,
        user=user,
        total=total,
        completed=completed,
        pending=pending,
        progress=progress,
        high_priority=high_priority,
        today=datetime.now(TIMEZONE).strftime(
            "%A, %d %B %Y"
        )
    )


# ADD TASK

@app.route("/add", methods=["POST"])
def add_task():

    response = login_required()

    if response:
        return response

    title = request.form.get("title", "").strip()

    description = request.form.get(
        "description", ""
    ).strip()

    due_input = request.form.get("due_at", "").strip()

    priority = request.form.get("priority", "Medium")

    if not title:

        flash("Task title is required.", "error")

        return redirect(url_for("dashboard"))

    if priority not in ["Low", "Medium", "High"]:
        priority = "Medium"

    due_at = None

    if due_input:

        try:

            parsed = datetime.fromisoformat(due_input)

            if parsed <= datetime.now():

                flash("Choose a future deadline.", "error")

                return redirect(url_for("dashboard"))

            due_at = parsed.isoformat(timespec="minutes")

        except ValueError:

            flash("Invalid deadline.", "error")

            return redirect(url_for("dashboard"))

    connection = get_db_connection()

    connection.execute("""
        INSERT INTO tasks
        (title, description, user_id, due_at,
         priority, reminder_sent, created_at)
        VALUES (?, ?, ?, ?, ?, 0, ?)
    """, (
        title,
        description,
        current_user_id(),
        due_at,
        priority,
        datetime.now(TIMEZONE).isoformat()
    ))

    connection.commit()
    connection.close()

    flash("Task added successfully.", "success")

    return redirect(url_for("dashboard"))


# COMPLETE / UNDO TASK

@app.route("/toggle/<int:task_id>", methods=["POST"])
def toggle_task(task_id):

    response = login_required()

    if response:
        return response

    connection = get_db_connection()

    task = connection.execute("""
        SELECT completed FROM tasks
        WHERE id = ? AND user_id = ?
    """, (
        task_id,
        current_user_id()
    )).fetchone()

    if task:

        status = 0 if task["completed"] else 1

        connection.execute("""
            UPDATE tasks
            SET completed = ?, reminder_sent = 1
            WHERE id = ? AND user_id = ?
        """, (
            status,
            task_id,
            current_user_id()
        ))

        connection.commit()

    connection.close()

    return redirect(url_for("dashboard"))


# DELETE TASK

@app.route("/delete/<int:task_id>", methods=["POST"])
def delete_task(task_id):

    response = login_required()

    if response:
        return response

    connection = get_db_connection()

    connection.execute("""
        DELETE FROM tasks
        WHERE id = ? AND user_id = ?
    """, (
        task_id,
        current_user_id()
    ))

    connection.commit()
    connection.close()

    flash("Task deleted.", "success")

    return redirect(url_for("dashboard"))


# SMS PREFERENCE

@app.route("/notifications", methods=["POST"])
def update_notifications():

    response = login_required()

    if response:
        return response

    enabled = (
        1 if request.form.get("sms_opt_in") == "on" else 0
    )

    connection = get_db_connection()

    connection.execute("""
        UPDATE users
        SET sms_opt_in = ?
        WHERE id = ?
    """, (
        enabled,
        current_user_id()
    ))

    connection.commit()
    connection.close()

    flash("Reminder preference updated.", "success")

    return redirect(url_for("dashboard"))


# LOGOUT

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# SEND SMS

def send_sms(phone, message):

    sid = os.environ.get("TWILIO_ACCOUNT_SID")
    token = os.environ.get("TWILIO_AUTH_TOKEN")
    sender = os.environ.get("TWILIO_PHONE_NUMBER")

    if not all([sid, token, sender]):
        logger.warning("Twilio is not configured.")
        return False

    if Client is None:
        return False

    try:

        client = Client(sid, token)

        client.messages.create(
            body=message,
            from_=sender,
            to=phone
        )

        return True

    except Exception:

        logger.exception("SMS sending failed.")

        return False


# CHECK TASK DEADLINES

def check_task_reminders():

    now = datetime.now(TIMEZONE).replace(tzinfo=None)

    limit = now + timedelta(minutes=5)

    connection = get_db_connection()

    tasks = connection.execute("""
        SELECT
            tasks.id,
            tasks.title,
            tasks.due_at,
            users.phone,
            users.full_name
        FROM tasks
        JOIN users ON users.id = tasks.user_id
        WHERE tasks.completed = 0
        AND tasks.reminder_sent = 0
        AND tasks.due_at IS NOT NULL
        AND users.sms_opt_in = 1
        AND users.phone IS NOT NULL
    """).fetchall()

    for task in tasks:

        try:

            due = datetime.fromisoformat(task["due_at"])

            if now < due <= limit:

                message = (
                    f"Hi {task['full_name']}, reminder: "
                    f"{task['title']} is due in 5 minutes."
                )

                if send_sms(task["phone"], message):

                    connection.execute("""
                        UPDATE tasks
                        SET reminder_sent = 1
                        WHERE id = ?
                    """, (task["id"],))

                    connection.commit()

        except (ValueError, TypeError):

            logger.exception("Invalid task deadline.")

    connection.close()


# SCHEDULER

def start_scheduler():

    scheduler = BackgroundScheduler(
        timezone=TIMEZONE
    )

    scheduler.add_job(
        check_task_reminders,
        "interval",
        seconds=30,
        id="task_reminders",
        replace_existing=True,
        max_instances=1
    )

    scheduler.start()


create_tables()

try:
    start_scheduler()
except Exception:
    logger.exception("Scheduler startup failed.")


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        use_reloader=False
    )
