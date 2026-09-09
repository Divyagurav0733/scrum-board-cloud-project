"""
task-service/app.py
Python (Flask) + MySQL microservice
Manages Scrum board tasks across stages: To-Do, In Progress, Done.

All DB configuration is pulled from environment variables - nothing is
hardcoded, per the architectural constraints of the assignment.
"""

import os
import time
from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
from mysql.connector import Error

app = Flask(__name__)
CORS(app)

DB_HOST = os.environ.get("DB_HOST")
DB_PORT = int(os.environ.get("DB_PORT", 3306))
DB_USER = os.environ.get("DB_USER")
DB_PASSWORD = os.environ.get("DB_PASSWORD")
DB_NAME = os.environ.get("DB_NAME")
PORT = int(os.environ.get("PORT", 5002))

VALID_STATUSES = ("To-Do", "In Progress", "Done")


def get_connection():
    return mysql.connector.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
    )


def init_db():
    """Create the tasks table, retrying until MySQL is ready (important
    when the DB container/VM boots slower than the app container)."""
    retries = 10
    while retries:
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(200) NOT NULL,
                    description TEXT,
                    assignee_id INT,
                    status VARCHAR(20) DEFAULT 'To-Do',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()
            cursor.close()
            conn.close()
            print("[task-service] Connected to MySQL and ensured tasks table exists.")
            return
        except Error as e:
            print(f"[task-service] DB not ready yet ({e}), retrying... ({retries} left)")
            retries -= 1
            time.sleep(3)
    print("[task-service] Could not connect to MySQL after retries.")


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "task-service"})


@app.route("/tasks", methods=["POST"])
def create_task():
    data = request.get_json(force=True)
    title = data.get("title")
    description = data.get("description", "")
    assignee_id = data.get("assignee_id")
    status = data.get("status", "To-Do")

    if not title:
        return jsonify({"error": "title is required"}), 400
    if status not in VALID_STATUSES:
        return jsonify({"error": f"status must be one of {VALID_STATUSES}"}), 400

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "INSERT INTO tasks (title, description, assignee_id, status) VALUES (%s, %s, %s, %s)",
        (title, description, assignee_id, status),
    )
    conn.commit()
    new_id = cursor.lastrowid
    cursor.execute("SELECT * FROM tasks WHERE id = %s", (new_id,))
    task = cursor.fetchone()
    cursor.close()
    conn.close()
    return jsonify(task), 201


@app.route("/tasks", methods=["GET"])
def list_tasks():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM tasks ORDER BY id ASC")
    tasks = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(tasks)


@app.route("/tasks/<int:task_id>", methods=["GET"])
def get_task(task_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM tasks WHERE id = %s", (task_id,))
    task = cursor.fetchone()
    cursor.close()
    conn.close()
    if not task:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(task)


@app.route("/tasks/<int:task_id>", methods=["PUT"])
def update_task(task_id):
    """Used mainly to move a task between stages (To-Do -> In Progress -> Done)."""
    data = request.get_json(force=True)
    fields = []
    values = []

    if "title" in data:
        fields.append("title = %s")
        values.append(data["title"])
    if "description" in data:
        fields.append("description = %s")
        values.append(data["description"])
    if "assignee_id" in data:
        fields.append("assignee_id = %s")
        values.append(data["assignee_id"])
    if "status" in data:
        if data["status"] not in VALID_STATUSES:
            return jsonify({"error": f"status must be one of {VALID_STATUSES}"}), 400
        fields.append("status = %s")
        values.append(data["status"])

    if not fields:
        return jsonify({"error": "No valid fields provided"}), 400

    values.append(task_id)
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id = %s", values)
    conn.commit()
    cursor.execute("SELECT * FROM tasks WHERE id = %s", (task_id,))
    task = cursor.fetchone()
    cursor.close()
    conn.close()
    if not task:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(task)


@app.route("/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return "", 204


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=PORT)
