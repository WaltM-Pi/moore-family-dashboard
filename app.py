# ========================================
# IMPORTS
# ========================================

from flask import Flask, render_template, request, jsonify
from weather import get_weather
from pathlib import Path
from datetime import date, time
from contextlib import closing
import sqlite3


# ========================================
# APPLICATION CONFIGURATION
# ========================================

app = Flask(__name__)

DATABASE = Path(__file__).resolve().parent / "dashboard.db"


# ========================================
# DATABASE CONNECTION
# ========================================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# ========================================
# INITIALIZE DATABASE
# ========================================

def init_db():
    with closing(get_db_connection()) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                title TEXT NOT NULL,
                time TEXT,
                category TEXT NOT NULL
            )
        """)

        conn.commit()


# ========================================
# DASHBOARD HOME PAGE
# ========================================

@app.route("/")
def home():
    weather = get_weather()

    return render_template(
        "index.html",
        weather=weather
    )


# ========================================
# GET ALL EVENTS
# ========================================

@app.route("/api/events", methods=["GET"])
def get_events():

    with closing(get_db_connection()) as conn:
        events = conn.execute("""
            SELECT * FROM events
            ORDER BY date, time
        """).fetchall()

    return jsonify([dict(event) for event in events])


# ========================================
# CREATE NEW EVENT
# ========================================

@app.route("/api/events", methods=["POST"])
def add_event():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid event data"}), 400

    event_date = data.get("date", "")
    title = data.get("title", "")
    event_time = data.get("time", "")
    category = data.get("category", "Other")

    if not all(isinstance(value, str) for value in
               (event_date, title, event_time, category)):
        return jsonify({"error": "Invalid field type"}), 400

    title = title.strip()

    if not event_date or not title:
        return jsonify({
            "error": "Date and title are required"
        }), 400

    if len(title) > 200:
        return jsonify({"error": "Event name is too long"}), 400

    try:
        event_date = date.fromisoformat(event_date).isoformat()

        if event_time:
            event_time = time.fromisoformat(event_time).strftime("%H:%M")

    except ValueError:
        return jsonify({"error": "Invalid date or time"}), 400

    if category not in ("Family", "Work", "Appointment", "Other"):
        return jsonify({"error": "Invalid category"}), 400

    with closing(get_db_connection()) as conn:
        cursor = conn.execute("""
            INSERT INTO events (date, title, time, category)
            VALUES (?, ?, ?, ?)
        """, (event_date, title, event_time, category))

        event_id = cursor.lastrowid
        conn.commit()

    return jsonify({
        "message": "Event saved successfully",
        "id": event_id
    }), 201


# ========================================
# DELETE EVENT
# ========================================

@app.route("/api/events/<int:event_id>", methods=["DELETE"])
def delete_event(event_id):

    with closing(get_db_connection()) as conn:
        cursor = conn.execute(
            "DELETE FROM events WHERE id = ?",
            (event_id,)
        )

        deleted = cursor.rowcount
        conn.commit()

    if deleted == 0:
        return jsonify({"error": "Event not found"}), 404

    return jsonify({
        "message": "Event deleted successfully"
    })


# ========================================
# START APPLICATION
# ========================================

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)
