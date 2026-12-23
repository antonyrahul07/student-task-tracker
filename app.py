from flask import Flask, request, redirect, render_template_string

app = Flask(__name__)

tasks = []

HTML = """
<h1>Student Task Tracker</h1>

<form method="POST" action="/add">
    <input type="text" name="task" placeholder="Enter your task" required>
    <button type="submit">Add Task</button>
</form>

<h2>My Tasks</h2>

<ul>
{% for task in tasks %}
    <li>{{ task }}</li>
{% endfor %}
</ul>
"""

@app.route("/")
def home():
    return render_template_string(HTML, tasks=tasks)

@app.route("/add", methods=["POST"])
def add_task():
    task = request.form.get("task")
    if task:
        tasks.append(task)
    return redirect("/")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)