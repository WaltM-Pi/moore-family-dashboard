# ========================================
# IMPORTS
# ========================================

from flask import Flask, render_template, request, jsonify
from weather import get_weather
from pathlib import Path
from datetime import date, time, timedelta
from contextlib import closing
import sqlite3


# ========================================
# APPLICATION CONFIGURATION
# ========================================

app = Flask(__name__)

DATABASE = Path(__file__).resolve().parent / "dashboard.db"

VALID_LIST_TYPES = ("todo", "grocery")


# ========================================
# DATABASE CONNECTION
# ========================================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ========================================
# INITIALIZE DATABASE
# ========================================

def init_db():

    with closing(get_db_connection()) as conn:

        # Family calendar table

        conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                title TEXT NOT NULL,
                time TEXT,
                category TEXT NOT NULL
            )
        """)

        # Shared to-do and grocery list table

        conn.execute("""
            CREATE TABLE IF NOT EXISTS list_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                list_type TEXT NOT NULL
                    CHECK (list_type IN ('todo', 'grocery')),
                title TEXT NOT NULL,
                completed INTEGER NOT NULL DEFAULT 0
                    CHECK (completed IN (0, 1))
            )
        """)


        # Weekly meal planner table

        conn.execute("""
            CREATE TABLE IF NOT EXISTS meals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal_date TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL
            )
        """)

        # Meal ingredients table

        conn.execute("""
            CREATE TABLE IF NOT EXISTS meal_ingredients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                quantity TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (meal_id)
                    REFERENCES meals(id)
                    ON DELETE CASCADE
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
    from calendar_engine import expand_calendar

    try:
        today = date.today()

        start = date.fromisoformat(
            request.args.get(
                "start",
                today.replace(day=1).isoformat()
            )
        )

        end = date.fromisoformat(
            request.args.get(
                "end",
                (today + timedelta(days=366)).isoformat()
            )
        )

        if end < start or (end - start).days > 400:
            raise ValueError()

    except ValueError:
        return jsonify({"error": "Invalid date range"}), 400

    with closing(get_db_connection()) as conn:
        return jsonify(expand_calendar(conn, start, end))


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

    if not title or len(title) > 200:
        return jsonify({"error": "Invalid event title"}), 400

    try:
        event_date = date.fromisoformat(event_date).isoformat()

        if event_time:
            event_time = time.fromisoformat(
                event_time
            ).strftime("%H:%M")

    except ValueError:
        return jsonify({"error": "Invalid date or time"}), 400

    if category not in (
        "Family", "Work", "Appointment",
        "Other", "Birthday", "Anniversary"
    ):
        return jsonify({"error": "Invalid category"}), 400

    default = (
        "yearly"
        if category in ("Birthday", "Anniversary")
        else "none"
    )

    recurrence = data.get("recurrence", default)

    if recurrence not in (
        "none", "weekly", "monthly", "yearly"
    ):
        return jsonify({"error": "Invalid recurrence"}), 400

    with closing(get_db_connection()) as conn:

        cursor = conn.execute("""
            INSERT INTO events
            (date, title, time, category, recurrence)
            VALUES (?, ?, ?, ?, ?)
        """, (
            event_date, title, event_time,
            category, recurrence
        ))

        event_id = cursor.lastrowid
        conn.commit()

    return jsonify({
        "id": event_id,
        "message": "Event saved"
    }), 201


# ========================================
# DELETE EVENT
# ========================================

@app.route("/api/events/<int:event_id>", methods=["DELETE"])
def delete_event(event_id):
    from calendar_engine import event_occurs

    occurrence = request.args.get("occurrence")

    with closing(get_db_connection()) as conn:

        row = conn.execute(
            "SELECT * FROM events WHERE id = ?",
            (event_id,)
        ).fetchone()

        if row is None:
            return jsonify({"error": "Event not found"}), 404

        if occurrence is not None:

            try:
                day = date.fromisoformat(occurrence)

                if row["recurrence"] == "none":
                    raise ValueError()

                if not event_occurs(dict(row), day):
                    raise ValueError()

            except ValueError:
                return jsonify({
                    "error": "Invalid occurrence"
                }), 400

            conn.execute("""
                INSERT OR IGNORE INTO event_exceptions
                (event_id, occurrence_date)
                VALUES (?, ?)
            """, (event_id, day.isoformat()))

        else:
            conn.execute(
                "DELETE FROM events WHERE id = ?",
                (event_id,)
            )

        conn.commit()

    return jsonify({"message": "Event deleted"})


# ========================================
# GET LIST ITEMS
# ========================================

@app.route("/api/lists/<list_type>", methods=["GET"])
def get_list_items(list_type):

    if list_type not in VALID_LIST_TYPES:
        return jsonify({"error": "Invalid list type"}), 400

    with closing(get_db_connection()) as conn:

        if list_type == "grocery":

            from grocery_categories import categorize_groceries

            return jsonify(categorize_groceries(conn))

        items = conn.execute("""
            SELECT * FROM list_items
            WHERE list_type = ?
            ORDER BY completed ASC, id ASC
        """, (list_type,)).fetchall()

    return jsonify([dict(item) for item in items])


# ========================================
# CREATE LIST ITEM
# ========================================

@app.route("/api/lists/<list_type>", methods=["POST"])
def add_list_item(list_type):

    if list_type not in VALID_LIST_TYPES:
        return jsonify({"error": "Invalid list type"}), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid item data"}), 400

    title = data.get("title", "")

    if not isinstance(title, str):
        return jsonify({"error": "Invalid item title"}), 400

    title = title.strip()

    if not title:
        return jsonify({"error": "Item title is required"}), 400

    if len(title) > 200:
        return jsonify({"error": "Item title is too long"}), 400

    with closing(get_db_connection()) as conn:

        cursor = conn.execute("""
            INSERT INTO list_items (list_type, title, completed)
            VALUES (?, ?, 0)
        """, (list_type, title))

        item_id = cursor.lastrowid

        conn.commit()

    return jsonify({
        "message": "Item added successfully",
        "id": item_id
    }), 201


# ========================================
# UPDATE LIST ITEM
# ========================================

@app.route(
    "/api/lists/<list_type>/<int:item_id>",
    methods=["PATCH"]
)
def update_list_item(list_type, item_id):

    if list_type not in VALID_LIST_TYPES:
        return jsonify({"error": "Invalid list type"}), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid item data"}), 400

    completed = data.get("completed")

    if not isinstance(completed, bool):
        return jsonify({
            "error": "Completed must be true or false"
        }), 400

    with closing(get_db_connection()) as conn:

        conn.execute("BEGIN IMMEDIATE")

        if list_type == "grocery":
            from smart_grocery import init_smart_grocery

            init_smart_grocery(conn)

        cursor = conn.execute("""
            UPDATE list_items
            SET completed = ?
            WHERE id = ? AND list_type = ?
        """, (int(completed), item_id, list_type))

        updated = cursor.rowcount

        if updated and list_type == "grocery":

            from grocery_ledger import (
                record_grocery_purchase,
                reverse_grocery_purchase
            )

            if completed:
                record_grocery_purchase(conn, item_id)
            else:
                reverse_grocery_purchase(conn, item_id)

        conn.commit()

    if updated == 0:
        return jsonify({"error": "Item not found"}), 404

    return jsonify({
        "message": "Item updated successfully"
    })


# ========================================
# DELETE LIST ITEM
# ========================================

@app.route(
    "/api/lists/<list_type>/<int:item_id>",
    methods=["DELETE"]
)
def delete_list_item(list_type, item_id):

    if list_type not in VALID_LIST_TYPES:
        return jsonify({"error": "Invalid list type"}), 400

    with closing(get_db_connection()) as conn:

        conn.execute("BEGIN IMMEDIATE")

        if list_type == "grocery":

            item = conn.execute("""
                SELECT id FROM list_items
                WHERE id = ?
                AND list_type = 'grocery'
            """, (item_id,)).fetchone()

            if item:
                clear_grocery_transfer_history(
                    conn, item_id
                )

        cursor = conn.execute("""
            DELETE FROM list_items
            WHERE id = ? AND list_type = ?
        """, (item_id, list_type))

        deleted = cursor.rowcount

        conn.commit()

    if deleted == 0:
        return jsonify({"error": "Item not found"}), 404

    return jsonify({
        "message": "Item deleted successfully"
    })


# ========================================
# START APPLICATION
# ========================================


@app.route("/api/groceries/clear", methods=["POST"])
def bulk_clear_groceries():

    from grocery_cleanup import clear_groceries

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request"}), 400

    mode = data.get("mode")

    if mode not in ("completed", "all"):
        return jsonify({"error": "Invalid cleanup mode"}), 400

    with closing(get_db_connection()) as conn:

        conn.execute("BEGIN IMMEDIATE")

        deleted = clear_groceries(conn, mode)

        conn.commit()

    return jsonify({
        "deleted": deleted,
        "mode": mode
    })


@app.route("/api/weather")
def weather_api():
    return jsonify(get_weather())




# ========================================
# WEEKLY MEAL PLANNER API
# ========================================

@app.route("/api/meals", methods=["GET"])
def get_meals():

    from grocery_status import ingredient_transfer_status
    from ingredients import load_database_catalog

    load_database_catalog()


    try:
        start = date.fromisoformat(
            request.args.get("start", date.today().isoformat())
        )
        end = start + timedelta(days=6)

    except (ValueError, OverflowError):
        return jsonify({"error": "Invalid date"}), 400

    with closing(get_db_connection()) as conn:

        meals = conn.execute("""
            SELECT * FROM meals
            WHERE meal_date BETWEEN ? AND ?
            ORDER BY meal_date
        """, (start.isoformat(), end.isoformat())).fetchall()

        result = []

        for meal in meals:

            item = dict(meal)

            ingredients = conn.execute("""
                SELECT id, name, quantity
                FROM meal_ingredients
                WHERE meal_id = ?
                ORDER BY id
            """, (meal["id"],)).fetchall()

            item["ingredients"] = ingredient_transfer_status(
                conn, meal["id"], ingredients
            )

            result.append(item)

    return jsonify(result)


# ========================================
# CREATE OR UPDATE MEAL
# ========================================

@app.route("/api/meals/<meal_date>", methods=["PUT"])
def save_meal(meal_date):

    try:
        meal_date = date.fromisoformat(meal_date).isoformat()

    except ValueError:
        return jsonify({"error": "Invalid date"}), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid meal data"}), 400

    title = data.get("title", "")
    ingredients = data.get("ingredients", [])

    if not isinstance(title, str):
        return jsonify({"error": "Invalid meal name"}), 400

    title = title.strip()

    if not title or len(title) > 200:
        return jsonify({"error": "Invalid meal name"}), 400

    if not isinstance(ingredients, list) or len(ingredients) > 100:
        return jsonify({"error": "Invalid ingredients"}), 400

    cleaned = []

    for ingredient in ingredients:

        if not isinstance(ingredient, dict):
            return jsonify({"error": "Invalid ingredient"}), 400

        name = ingredient.get("name", "")
        quantity = ingredient.get("quantity", "")

        if not isinstance(name, str) or not isinstance(quantity, str):
            return jsonify({"error": "Invalid ingredient"}), 400

        name = name.strip()
        quantity = quantity.strip()

        if not name or len(name) > 150 or len(quantity) > 49:
            return jsonify({"error": "Invalid ingredient"}), 400

        cleaned.append((name, quantity))

    with closing(get_db_connection()) as conn:

        conn.execute("""
            INSERT INTO meals (meal_date, title)
            VALUES (?, ?)
            ON CONFLICT(meal_date)
            DO UPDATE SET title = excluded.title
        """, (meal_date, title))

        meal = conn.execute("""
            SELECT id FROM meals
            WHERE meal_date = ?
        """, (meal_date,)).fetchone()

        meal_id = meal["id"]

        conn.execute("""
            DELETE FROM meal_ingredients
            WHERE meal_id = ?
        """, (meal_id,))

        conn.executemany("""
            INSERT INTO meal_ingredients
            (meal_id, name, quantity)
            VALUES (?, ?, ?)
        """, [
            (meal_id, name, quantity)
            for name, quantity in cleaned
        ])

        reconcile_meal_contributions(conn, meal_id)

        conn.commit()

    return jsonify({
        "message": "Meal saved successfully",
        "id": meal_id
    })


# ========================================
# DELETE MEAL
# ========================================

@app.route("/api/meals/<meal_date>", methods=["DELETE"])
def delete_meal(meal_date):

    try:
        meal_date = date.fromisoformat(meal_date).isoformat()

    except ValueError:
        return jsonify({"error": "Invalid date"}), 400

    with closing(get_db_connection()) as conn:

        conn.execute("BEGIN IMMEDIATE")

        meal = conn.execute("""
            SELECT id FROM meals
            WHERE meal_date = ?
        """, (meal_date,)).fetchone()

        if meal:
            remove_meal_contributions(
                conn, meal["id"]
            )

        cursor = conn.execute("""
            DELETE FROM meals
            WHERE meal_date = ?
        """, (meal_date,))

        deleted = cursor.rowcount

        conn.commit()

    if deleted == 0:
        return jsonify({"error": "Meal not found"}), 404

    return jsonify({"message": "Meal deleted successfully"})


# ========================================
# TRANSFER INGREDIENTS TO GROCERIES
# ========================================


from smart_grocery import transfer_smart_ingredients

from grocery_lifecycle import (
    reconcile_meal_contributions,
    remove_meal_contributions,
    clear_grocery_transfer_history
)


@app.route("/api/meals/<int:meal_id>/groceries", methods=["POST"])
def transfer_ingredients(meal_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request"}), 400

    selected = data.get("ingredient_ids", [])

    if not isinstance(selected, list):
        return jsonify({"error": "Invalid ingredients"}), 400

    if not all(type(item) is int for item in selected):
        return jsonify({"error": "Invalid ingredient IDs"}), 400

    with closing(get_db_connection()) as conn:

        conn.execute("BEGIN IMMEDIATE")

        meal = conn.execute(
            "SELECT id FROM meals WHERE id = ?",
            (meal_id,)
        ).fetchone()

        if meal is None:
            return jsonify({"error": "Meal not found"}), 404

        result = transfer_smart_ingredients(
            conn, meal_id, selected
        )

        conn.commit()

    return jsonify(result)


from meal_ai import meal_ai
app.register_blueprint(meal_ai)

from discovery_ai import discovery_ai
app.register_blueprint(discovery_ai)


from automatic_photos import photo_api
app.register_blueprint(photo_api)


@app.route("/api/meals/weekly-groceries", methods=["POST"])
def weekly_grocery_api():

    from weekly_groceries import transfer_week

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request"}), 400

    try:
        start = date.fromisoformat(data.get("start", ""))
        end = start + timedelta(days=6)

    except (ValueError, TypeError, OverflowError):
        return jsonify({"error": "Invalid week date"}), 400

    with closing(get_db_connection()) as conn:

        conn.execute("BEGIN IMMEDIATE")

        result = transfer_week(conn, start)

        conn.commit()

    return jsonify(result)


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)
