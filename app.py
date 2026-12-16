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

        from calendar_engine import migrate_calendar
        migrate_calendar(conn)


# ========================================
# DASHBOARD HOME PAGE
# ========================================

@app.route("/")
def home():

    from flask import request

    if request.args.get("kiosk") == "1":

        weather = get_weather()

        return render_template(
            "index.html",
            weather=weather
        )

    response = app.send_static_file("v2/index.html")
    response.headers["Cache-Control"] = "no-cache"

    return response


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

    milestone_year = data.get("milestone_year")

    if milestone_year is not None:

        if (
            category not in ("Birthday", "Anniversary")
            or recurrence not in ("none", "yearly")
            or type(milestone_year) is not int
            or not 1 <= milestone_year <= date.fromisoformat(event_date).year
        ):
            return jsonify({
                "error": "Enter a valid starting year for this event"
            }), 400

    with closing(get_db_connection()) as conn:

        cursor = conn.execute("""
            INSERT INTO events
            (date, title, time, category, recurrence, milestone_year)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            event_date, title, event_time,
            category, recurrence, milestone_year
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

            from grocery_edit import grocery_details

            from grocery_revisions import (
                initialize_grocery_revisions,
                grocery_revision
            )

            conn.execute("BEGIN IMMEDIATE")

            items = [
                grocery_details(conn, item)
                for item in categorize_groceries(conn)
            ]

            initialize_grocery_revisions(conn)

            for item in items:
                item["revision"] = grocery_revision(
                    conn, item["id"]
                )

            conn.commit()

            return jsonify(items)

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

        if list_type == "grocery":

            if "quantity" in data or "unit" in data:

                from grocery_edit import merge_manual_grocery

                conn.execute("BEGIN IMMEDIATE")

                try:

                    merged_id = merge_manual_grocery(
                        conn,
                        title,
                        data.get("quantity", 1),
                        data.get("unit", "each")
                    )

                except (ValueError, LookupError) as error:

                    conn.rollback()

                    return jsonify({
                        "error": str(error)
                    }), 400

                if merged_id is not None:

                    conn.commit()

                    return jsonify({
                        "message": "Grocery quantity increased",
                        "id": merged_id,
                        "merged": True
                    }), 201

        cursor = conn.execute("""
            INSERT INTO list_items (list_type, title, completed)
            VALUES (?, ?, 0)
        """, (list_type, title))

        item_id = cursor.lastrowid

        if list_type == "grocery":

            if "quantity" in data or "unit" in data:

                from grocery_edit import save_grocery_override

                try:

                    save_grocery_override(
                        conn,
                        item_id,
                        {
                            "quantity": data.get("quantity", 1),
                            "unit": data.get("unit", "each")
                        }
                    )

                except (ValueError, LookupError) as error:

                    conn.rollback()

                    return jsonify({
                        "error": str(error)
                    }), 400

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

            from grocery_revisions import (
                initialize_grocery_revisions,
                validate_expected_revision,
                revision_matches
            )

            initialize_grocery_revisions(conn)

            if "expected_revision" in data:

                try:
                    expected = validate_expected_revision(
                        data["expected_revision"]
                    )
                except ValueError as error:
                    return jsonify(error=str(error)), 400

                current = conn.execute("""
                    SELECT id, completed
                    FROM list_items
                    WHERE id = ?
                      AND list_type = 'grocery'
                """, (item_id,)).fetchone()

                if current is None:

                    return jsonify(
                        error="Grocery item no longer exists.",
                        code="grocery_conflict"
                    ), 409

                if not revision_matches(
                    conn, item_id, expected
                ):

                    return jsonify(
                        error="This grocery item changed on another device.",
                        code="grocery_conflict"
                    ), 409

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

                affected_meals = conn.execute("""
                    SELECT DISTINCT meal_id
                    FROM grocery_contributions
                    WHERE grocery_id = ?
                """, (item_id,)).fetchall()

                reversed_count = reverse_grocery_purchase(
                    conn, item_id
                )

                if reversed_count:

                    from grocery_lifecycle import (
                        reconcile_meal_contributions
                    )

                    for meal in affected_meals:

                        reconcile_meal_contributions(
                            conn, meal["meal_id"]
                        )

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


from household_chore_api import (
    create_household_chore_blueprint
)

app.register_blueprint(
    create_household_chore_blueprint(get_db_connection)
)


@app.route("/api/groceries/history", methods=["GET"])
def shopping_history_api():

    from shopping_history import get_shopping_history

    with closing(get_db_connection()) as conn:

        history = get_shopping_history(conn)
        conn.commit()

    return jsonify(history)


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

from meal_recipe_details import (
    initialize_meal_recipe_details,
    validate_recipe_details,
    save_recipe_details,
    get_recipe_details,
    delete_recipe_details
)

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

        initialize_meal_recipe_details(conn)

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

            item["recipe_details"] = get_recipe_details(
                conn, meal["id"]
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

    create_only = data.get("create_only", False)

    if type(create_only) is not bool:
        return jsonify(error="Invalid creation option"), 400

    supplied_details = "recipe_details" in data
    recipe_details = data.get("recipe_details")

    if supplied_details and recipe_details is not None:

        try:
            recipe_details = validate_recipe_details(recipe_details)
        except ValueError as error:
            return jsonify(error=str(error)), 400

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

        conn.execute("BEGIN IMMEDIATE")

        initialize_meal_recipe_details(conn)

        previous = conn.execute("""
            SELECT id, title FROM meals
            WHERE meal_date = ?
        """, (meal_date,)).fetchone()

        if create_only and previous:
            return jsonify(
                error="Dinner is already scheduled for this date.",
                code="meal_conflict"
            ), 409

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

        if supplied_details:

            if recipe_details is None:
                delete_recipe_details(conn, meal_id)
            else:
                save_recipe_details(conn, meal_id, recipe_details)

        elif previous and previous["title"] != title:

            delete_recipe_details(conn, meal_id)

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

        initialize_meal_recipe_details(conn)

        if meal:

            delete_recipe_details(conn, meal["id"])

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



@app.route(
    "/api/groceries/<int:item_id>/quantity",
    methods=["PATCH"]
)
def edit_grocery_quantity(item_id):

    from grocery_edit import save_grocery_override

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid data"}), 400

    with closing(get_db_connection()) as conn:

        conn.execute("BEGIN IMMEDIATE")

        try:

            item = save_grocery_override(
                conn, item_id, data
            )

        except LookupError as error:
            return jsonify({"error": str(error)}), 404

        except ValueError as error:
            return jsonify({"error": str(error)}), 400

        conn.commit()

    return jsonify(item)



@app.route(
    "/api/groceries/<int:item_id>/category",
    methods=["PATCH"]
)
def edit_grocery_category(item_id):

    from grocery_categories import save_category_override

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "category" not in data:
        return jsonify({"error": "Invalid category data"}), 400

    with closing(get_db_connection()) as conn:

        conn.execute("BEGIN IMMEDIATE")

        try:
            save_category_override(
                conn, item_id, data["category"]
            )

        except LookupError as error:
            return jsonify({"error": str(error)}), 404

        except ValueError as error:
            return jsonify({"error": str(error)}), 400

        conn.commit()

    return jsonify({"success": True})



@app.route(
    "/api/groceries/<int:item_id>/identify",
    methods=["POST"]
)
def identify_grocery_ingredient(item_id):

    from ingredient_ai import (
        suggest_ingredient,
        approve_ingredient
    )

    from grocery_categories import categorize_groceries
    import requests

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify(error="Invalid request"), 400

    action = data.get("action")

    if action not in ("suggest", "approve"):
        return jsonify(error="Invalid action"), 400

    with closing(get_db_connection()) as conn:

        if action == "approve":
            conn.execute("BEGIN IMMEDIATE")

        item = next(
            (
                row for row in categorize_groceries(conn)
                if row["id"] == item_id
            ),
            None
        )

        if item is None:
            return jsonify(error="Grocery not found"), 404

        if item["completed"]:
            return jsonify(error="Uncheck this item first"), 400

        if not item["ai_eligible"]:
            return jsonify(
                error="Ingredient already recognized"
            ), 409

        name = item["ingredient_lookup_name"]

        if not name or len(name) > 150:
            return jsonify(error="Invalid ingredient name"), 400

        try:

            if action == "suggest":

                suggestion, cached = suggest_ingredient(
                    conn, name
                )

                return jsonify(
                    suggestion=suggestion,
                    cached=cached
                )

            suggestion = approve_ingredient(conn, name)
            conn.commit()

            return jsonify(
                success=True,
                suggestion=suggestion
            )

        except RuntimeError as error:
            return jsonify(error=str(error)), 429

        except requests.Timeout:
            return jsonify(error="EVA timed out"), 504

        except requests.RequestException:
            return jsonify(error="AI request failed"), 502

        except (ValueError, TypeError, KeyError):
            return jsonify(error="Unable to identify ingredient"), 400



@app.route("/api/todos/clear", methods=["POST"])
def clear_todos():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify(error="Invalid request"), 400

    mode = data.get("mode")

    if mode not in ("completed", "all"):
        return jsonify(error="Invalid cleanup mode"), 400

    with closing(get_db_connection()) as conn:

        conn.execute("BEGIN IMMEDIATE")

        if mode == "completed":

            cursor = conn.execute("""
                DELETE FROM list_items
                WHERE list_type = 'todo'
                AND completed = 1
            """)

        else:

            cursor = conn.execute("""
                DELETE FROM list_items
                WHERE list_type = 'todo'
            """)

        deleted = cursor.rowcount
        conn.commit()

    return jsonify(success=True, deleted=deleted)



@app.route(
    "/api/calendar/settings",
    methods=["GET", "PATCH"]
)
def calendar_settings_api():

    from calendar_settings import (
        read_calendar_settings,
        save_calendar_settings
    )

    with closing(get_db_connection()) as conn:

        if request.method == "GET":
            return jsonify(read_calendar_settings(conn))

        data = request.get_json(silent=True)

        conn.execute("BEGIN IMMEDIATE")

        try:
            settings = save_calendar_settings(
                conn, data
            )

        except ValueError as error:
            return jsonify(error=str(error)), 400

        conn.commit()

    return jsonify(settings)



# ========================================
# PROGRESSIVE WEB APP
# ========================================

@app.route("/service-worker.js")
def pwa_service_worker():
    from flask import send_from_directory

    response = send_from_directory(
        app.static_folder,
        "service-worker.js",
        mimetype="application/javascript"
    )

    response.headers["Cache-Control"] = "no-cache"
    response.headers["Service-Worker-Allowed"] = "/"

    return response



# ========================================
# FAMILY RECIPE BOOK
# ========================================

from recipe_database import initialize_recipe_database
from recipe_api import create_recipe_blueprint

app.register_blueprint(
    create_recipe_blueprint(get_db_connection)
)


def init_recipe_book():

    with closing(get_db_connection()) as conn:

        with conn:
            initialize_recipe_database(conn)



# ========================================
# FAMILY RECIPE PHOTOGRAPHS
# ========================================

from recipe_photo_api import create_recipe_photo_blueprint

app.register_blueprint(
    create_recipe_photo_blueprint(get_db_connection)
)



# ========================================
# ATLAS FAMILY ASSISTANT
# ========================================

from atlas_api import create_atlas_blueprint
from atlas_assistant import assistant_respond

app.register_blueprint(
    create_atlas_blueprint(
        get_db_connection,
        responder=assistant_respond
    )
)



# ========================================
# FAMILY HUB NOTIFICATIONS
# ========================================

from notification_api import notification_api

app.register_blueprint(notification_api)


if __name__ == "__main__":
    init_db()
    init_recipe_book()
    app.run(host="0.0.0.0", port=5000)
