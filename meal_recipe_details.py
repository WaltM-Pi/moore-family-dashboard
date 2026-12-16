import json


def initialize_meal_recipe_details(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS meal_recipe_details (
            meal_id INTEGER PRIMARY KEY,
            servings INTEGER,
            prep_time INTEGER NOT NULL DEFAULT 0,
            cook_time INTEGER NOT NULL DEFAULT 0,
            steps_json TEXT NOT NULL DEFAULT '[]',
            notes TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (meal_id)
                REFERENCES meals(id)
                ON DELETE CASCADE
        )
    """)


def validate_recipe_details(data):

    if not isinstance(data, dict):
        raise ValueError("Invalid recipe details")

    servings = data.get("servings")

    if servings is not None:

        if type(servings) is not int or not 1 <= servings <= 100:
            raise ValueError("Servings must be between 1 and 100")

    result = {"servings": servings}

    for field in ("prep_time", "cook_time"):

        value = data.get(field, 0)

        if type(value) is not int or not 0 <= value <= 10080:
            raise ValueError("Invalid recipe time")

        result[field] = value

    steps = data.get("steps", [])

    if not isinstance(steps, list) or len(steps) > 100:
        raise ValueError("Invalid cooking instructions")

    cleaned = []

    for step in steps:

        if not isinstance(step, str):
            raise ValueError("Invalid cooking instruction")

        step = step.strip()

        if not step or len(step) > 5000:
            raise ValueError("Invalid cooking instruction length")

        cleaned.append(step)

    notes = data.get("notes", "")

    if not isinstance(notes, str) or len(notes) > 10000:
        raise ValueError("Invalid recipe notes")

    result["steps"] = cleaned
    result["notes"] = notes.strip()

    return result


def save_recipe_details(conn, meal_id, data):

    details = validate_recipe_details(data)

    initialize_meal_recipe_details(conn)

    conn.execute("""
        INSERT INTO meal_recipe_details (
            meal_id, servings, prep_time,
            cook_time, steps_json, notes
        )
        VALUES (?, ?, ?, ?, ?, ?)

        ON CONFLICT(meal_id) DO UPDATE SET
            servings = excluded.servings,
            prep_time = excluded.prep_time,
            cook_time = excluded.cook_time,
            steps_json = excluded.steps_json,
            notes = excluded.notes

    """, (
        meal_id,
        details["servings"],
        details["prep_time"],
        details["cook_time"],
        json.dumps(details["steps"], ensure_ascii=False),
        details["notes"]
    ))


def get_recipe_details(conn, meal_id):

    row = conn.execute("""
        SELECT servings, prep_time, cook_time,
               steps_json, notes
        FROM meal_recipe_details
        WHERE meal_id = ?
    """, (meal_id,)).fetchone()

    if row is None:
        return None

    return {
        "servings": row[0],
        "prep_time": row[1],
        "cook_time": row[2],
        "steps": json.loads(row[3]),
        "notes": row[4]
    }


def delete_recipe_details(conn, meal_id):

    conn.execute("""
        DELETE FROM meal_recipe_details
        WHERE meal_id = ?
    """, (meal_id,))
