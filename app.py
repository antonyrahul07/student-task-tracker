
from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3

app = Flask(__name__)

# Change this to a long random secret before real deployment
app.secret_key = "student-task-tracker-secret-key"

DATABASE = "tasks.db"

# Demo login credentials
USERNAME = "student"
PASSWORD = "student123"


# Connect to SQLite database
def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


# Create database table
def create_table():
    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            completed INTEGER DEFAULT 0
        )
    """)

    connection.commit()
    connection.close()


# Login page
@app.route("/", methods=["GET", "POST"])
def login():

    if "username" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        if username == USERNAME and password == PASSWORD:
            session["username"] = username
            return redirect(url_for("dashboard"))

        flash("Invalid username or password!")

    return render_template("login.html")


# Dashboard
@app.route("/dashboard")
def dashboard():

    if "username" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    tasks = connection.execute(
        "SELECT * FROM tasks ORDER BY id DESC"
    ).fetchall()

    total = len(tasks)
    completed = sum(task["completed"] for task in tasks)
    pending = total - completed

    progress = 0

    if total > 0:
        progress = int((completed / total) * 100)

    connection.close()

    return render_template(
        "dashboard.html",
        tasks=tasks,
        total=total,
        completed=completed,
        pending=pending,
        progress=progress
    )


# Add task
@app.route("/add", methods=["POST"])
def add_task():

    if "username" not in session:
        return redirect(url_for("login"))

    title = request.form["title"].strip()
    description = request.form.get("description", "").strip()

    if title:

        connection = get_db_connection()

        connection.execute(
            "INSERT INTO tasks (title, description) VALUES (?, ?)",
            (title, description)
        )

        connection.commit()
        connection.close()

        flash("Task added successfully!")

    return redirect(url_for("dashboard"))


# Complete or undo task
@app.route("/toggle/<int:task_id>", methods=["POST"])
def toggle_task(task_id):

    if "username" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    connection.execute("""
        UPDATE tasks
        SET completed = CASE
            WHEN completed = 0 THEN 1
            ELSE 0
        END
        WHERE id = ?
    """, (task_id,))

    connection.commit()
    connection.close()

    return redirect(url_for("dashboard"))


# Delete task
@app.route("/delete/<int:task_id>", methods=["POST"])
def delete_task(task_id):

    if "username" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    connection.execute(
        "DELETE FROM tasks WHERE id = ?",
        (task_id,)
    )

    connection.commit()
    connection.close()

    flash("Task deleted!")

    return redirect(url_for("dashboard"))


# Logout
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


if __name__ == "__main__":
    create_table()
    app.run(host="0.0.0.0", port=5000, debug=True)
