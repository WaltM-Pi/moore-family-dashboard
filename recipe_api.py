# ========================================
# MOORE FAMILY HUB - RECIPE API
# ========================================

import math

from meal_replacement import (
    validate_replacement_token,
    StaleMealError
)

from recipe_scaling import scale_recipe

from recipe_scheduling import (
    schedule_recipe,
    validate_meal_date,
    MealConflictError
)

from recipe_scaling import validate_servings

from contextlib import closing
from flask import Blueprint, request, jsonify


RECIPE_CATEGORIES = (
    "Breakfast",
    "Lunch",
    "Dinner",
    "Snack",
    "Dessert",
    "Side Dish",
    "Drink",
    "Other"
)


def clean_text(value, label, maximum, required=False):

    if not isinstance(value, str):
        raise ValueError(f"Invalid {label}")

    value = value.strip()

    if len(value) > maximum:
        raise ValueError(f"{label} is too long")

    if required and not value:
        raise ValueError(f"{label} is required")

    return value


def clean_integer(value, label, minimum, maximum):

    if type(value) is not int:
        raise ValueError(f"Invalid {label}")

    if not minimum <= value <= maximum:
        raise ValueError(f"Invalid {label}")

    return value


def validate_recipe(data):

    if not isinstance(data, dict):
        raise ValueError("Invalid recipe data")

    title = clean_text(
        data.get("title", ""),
        "recipe title",
        200,
        True
    )

    category = data.get("category", "Dinner")

    if category not in RECIPE_CATEGORIES:
        raise ValueError("Invalid recipe category")

    servings = clean_integer(
        data.get("servings", 4),
        "servings", 1, 100
    )

    prep_time = clean_integer(
        data.get("prep_time", 0),
        "preparation time", 0, 10080
    )

    cook_time = clean_integer(
        data.get("cook_time", 0),
        "cooking time", 0, 10080
    )

    notes = clean_text(
        data.get("notes", ""),
        "notes", 10000
    )

    raw_ingredients = data.get("ingredients", [])

    if (
        not isinstance(raw_ingredients, list)
        or len(raw_ingredients) > 100
    ):
        raise ValueError("Invalid ingredients")

    ingredients = []

    for item in raw_ingredients:

        if not isinstance(item, dict):
            raise ValueError("Invalid ingredient")

        name = clean_text(
            item.get("name", ""),
            "ingredient name", 150, True
        )

        quantity = item.get("quantity")

        if quantity is not None:

            if (
                type(quantity) not in (int, float)
                or not 0 < quantity <= 1000000
                or not math.isfinite(quantity)
            ):
                raise ValueError("Invalid ingredient quantity")

        unit = clean_text(
            item.get("unit", ""),
            "ingredient unit", 40
        )

        ingredients.append((name, quantity, unit))

    raw_steps = data.get("steps", [])

    if (
        not isinstance(raw_steps, list)
        or len(raw_steps) > 100
    ):
        raise ValueError("Invalid cooking instructions")

    steps = [
        clean_text(step, "cooking instruction", 5000, True)
        for step in raw_steps
    ]

    return (
        title,
        category,
        servings,
        prep_time,
        cook_time,
        notes,
        ingredients,
        steps
    )


from recipe_images import IMAGE_DIR, remove_recipe_image


def create_recipe_blueprint(
    connection_factory,
    image_dir=IMAGE_DIR
):

    api = Blueprint("recipe_api", __name__)

    def connect():

        conn = connection_factory()

        conn.execute("PRAGMA foreign_keys = ON")

        return conn

    def get_recipe(conn, recipe_id):

        row = conn.execute("""
            SELECT * FROM recipes
            WHERE id = ?
        """, (recipe_id,)).fetchone()

        if row is None:
            return None

        result = dict(row)

        result["ingredients"] = [
            dict(item)
            for item in conn.execute("""
                SELECT id, name, quantity, unit, sort_order
                FROM recipe_ingredients
                WHERE recipe_id = ?
                ORDER BY sort_order, id
            """, (recipe_id,)).fetchall()
        ]

        result["steps"] = [
            item["instruction"]
            for item in conn.execute("""
                SELECT instruction
                FROM recipe_steps
                WHERE recipe_id = ?
                ORDER BY step_number
            """, (recipe_id,)).fetchall()
        ]

        return result

    def save_children(conn, recipe_id, ingredients, steps):

        conn.execute("""
            DELETE FROM recipe_ingredients
            WHERE recipe_id = ?
        """, (recipe_id,))

        conn.execute("""
            DELETE FROM recipe_steps
            WHERE recipe_id = ?
        """, (recipe_id,))

        conn.executemany("""
            INSERT INTO recipe_ingredients
            (recipe_id, name, quantity, unit, sort_order)
            VALUES (?, ?, ?, ?, ?)
        """, [
            (recipe_id, name, quantity, unit, index)
            for index, (name, quantity, unit)
            in enumerate(ingredients, 1)
        ])

        conn.executemany("""
            INSERT INTO recipe_steps
            (recipe_id, step_number, instruction)
            VALUES (?, ?, ?)
        """, [
            (recipe_id, index, instruction)
            for index, instruction
            in enumerate(steps, 1)
        ])

    @api.get("/api/recipes")
    def list_recipes():

        with closing(connect()) as conn:

            rows = conn.execute("""
                SELECT
                    recipes.*,

                    (
                        SELECT COUNT(*)
                        FROM recipe_ingredients
                        WHERE recipe_id = recipes.id
                    ) AS ingredient_count

                FROM recipes
                ORDER BY favorite DESC, title COLLATE NOCASE
            """).fetchall()

            return jsonify([dict(row) for row in rows])

    @api.get("/api/recipes/<int:recipe_id>")
    def recipe_details(recipe_id):

        with closing(connect()) as conn:

            result = get_recipe(conn, recipe_id)

            if result is None:
                return jsonify(error="Recipe not found"), 404

            return jsonify(result)

    @api.get("/api/recipes/<int:recipe_id>/scale")
    def scaled_recipe(recipe_id):

        raw_servings = request.args.get("servings", "")

        if (
            not raw_servings.isascii()
            or not raw_servings.isdecimal()
            or len(raw_servings) > 3
        ):
            return jsonify(
                error="Invalid serving count"
            ), 400

        desired = int(raw_servings)

        with closing(connect()) as conn:

            with conn:

                conn.execute("BEGIN")

                recipe = get_recipe(conn, recipe_id)

                if recipe is None:
                    return jsonify(
                        error="Recipe not found"
                    ), 404

                try:

                    result = scale_recipe(
                        recipe,
                        desired
                    )

                except ValueError as error:

                    return jsonify(
                        error=str(error)
                    ), 400

            response = jsonify(result)

            response.headers["Cache-Control"] = "no-store"

            return response

    @api.post("/api/recipes/<int:recipe_id>/schedule")
    def schedule_saved_recipe(recipe_id):

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            return jsonify(
                error="Invalid scheduling request"
            ), 400

        try:

            meal_date = validate_meal_date(
                data.get("meal_date")
            )

            servings = validate_servings(
                data.get("servings")
            )

            replacement_token = validate_replacement_token(
                data.get("replacement_token")
            )

            generate_groceries = data.get(
                "generate_groceries", False
            )

            if type(generate_groceries) is not bool:

                raise ValueError(
                    "Invalid grocery generation option"
                )

        except ValueError as error:

            return jsonify(
                error=str(error)
            ), 400

        try:

            with closing(connect()) as conn:

                with conn:

                    conn.execute("BEGIN IMMEDIATE")

                    recipe = get_recipe(conn, recipe_id)

                    if recipe is None:

                        return jsonify(
                            error="Recipe not found"
                        ), 404

                    from grocery_lifecycle import (
                        reconcile_meal_contributions
                    )

                    result = schedule_recipe(
                        conn,
                        recipe,
                        meal_date,
                        servings,
                        reconcile_meal_contributions,
                        generate_groceries=generate_groceries,
                        replacement_token=replacement_token
                    )

            return jsonify(result), (
                200 if result["replaced"] else 201
            )

        except StaleMealError as error:

            return jsonify(
                error=str(error),
                code="stale_meal"
            ), 409

        except MealConflictError as error:

            return jsonify(
                error=str(error),
                code="meal_conflict",
                existing_meal=error.meal,
                replacement_token=error.token
            ), 409

        except ValueError as error:

            return jsonify(
                error=str(error)
            ), 400

    @api.post("/api/recipes")
    def create_recipe():

        try:
            values = validate_recipe(
                request.get_json(silent=True)
            )

        except ValueError as error:
            return jsonify(error=str(error)), 400

        with closing(connect()) as conn:

            with conn:

                cursor = conn.execute("""
                    INSERT INTO recipes
                    (
                        title, category, servings,
                        prep_time, cook_time, notes
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, values[:6])

                recipe_id = cursor.lastrowid

                save_children(
                    conn,
                    recipe_id,
                    values[6],
                    values[7]
                )

            return jsonify(
                get_recipe(conn, recipe_id)
            ), 201

    @api.put("/api/recipes/<int:recipe_id>")
    def update_recipe(recipe_id):

        try:
            values = validate_recipe(
                request.get_json(silent=True)
            )

        except ValueError as error:
            return jsonify(error=str(error)), 400

        with closing(connect()) as conn:

            with conn:

                cursor = conn.execute("""
                    UPDATE recipes
                    SET title = ?,
                        category = ?,
                        servings = ?,
                        prep_time = ?,
                        cook_time = ?,
                        notes = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (*values[:6], recipe_id))

                if cursor.rowcount == 0:
                    return jsonify(error="Recipe not found"), 404

                save_children(
                    conn,
                    recipe_id,
                    values[6],
                    values[7]
                )

            return jsonify(get_recipe(conn, recipe_id))

    @api.patch("/api/recipes/<int:recipe_id>/favorite")
    def favorite_recipe(recipe_id):

        data = request.get_json(silent=True)

        if (
            not isinstance(data, dict)
            or type(data.get("favorite")) is not bool
        ):
            return jsonify(error="Invalid favorite status"), 400

        with closing(connect()) as conn:

            with conn:

                cursor = conn.execute("""
                    UPDATE recipes
                    SET favorite = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (int(data["favorite"]), recipe_id))

                if cursor.rowcount == 0:
                    return jsonify(error="Recipe not found"), 404

            return jsonify(get_recipe(conn, recipe_id))

    @api.delete("/api/recipes/<int:recipe_id>")
    def delete_recipe(recipe_id):

        with closing(connect()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                recipe = conn.execute("""
                    SELECT photo_path
                    FROM recipes
                    WHERE id = ?
                """, (recipe_id,)).fetchone()

                if recipe is None:
                    return jsonify(error="Recipe not found"), 404

                photo_path = recipe["photo_path"]

                conn.execute("""
                    DELETE FROM recipes
                    WHERE id = ?
                """, (recipe_id,))

        remove_recipe_image(photo_path, image_dir)

        return jsonify(message="Recipe deleted")

    return api
