from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
import os
import time

app = Flask(__name__)
CORS(app)

def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "db"),
        user=os.getenv("DB_USER", "studentuser"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME", "student_db")
    )

def initialize_database():
    for attempt in range(30):
        try:
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS students (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(150) NOT NULL UNIQUE,
                    course VARCHAR(100) NOT NULL
                )
            """)
            conn.commit()
            cursor.close()
            conn.close()
            print("Database initialized successfully")
            return
        except mysql.connector.Error as error:
            print(f"Database not ready: {error}")
            time.sleep(3)
    raise RuntimeError("Could not connect to MySQL after 30 attempts")

# Gunicorn imports this module, so initialize the table during startup.
initialize_database()

@app.route("/health")
def health():
    try:
        conn = get_db()
        conn.close()
        return jsonify({"status": "healthy", "database": "connected"})
    except Exception:
        return jsonify({"status": "unhealthy", "database": "disconnected"}), 503

@app.route("/students", methods=["GET"])
def get_students():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM students ORDER BY id DESC")
    students = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(students)

@app.route("/students", methods=["POST"])
def add_student():
    data = request.get_json(silent=True) or {}
    if not all(data.get(key) for key in ("name", "email", "course")):
        return jsonify({"error": "Name, email and course are required"}), 400

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO students (name, email, course) VALUES (%s, %s, %s)",
            (data["name"], data["email"], data["course"])
        )
        conn.commit()
        return jsonify({"message": "Student added successfully"}), 201
    except mysql.connector.IntegrityError:
        return jsonify({"error": "Email already exists"}), 409
    finally:
        cursor.close()
        conn.close()

@app.route("/students/<int:student_id>", methods=["DELETE"])
def delete_student(student_id):
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM students WHERE id = %s", (student_id,))
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({"error": "Student not found"}), 404
        return jsonify({"message": "Student deleted successfully"})
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
