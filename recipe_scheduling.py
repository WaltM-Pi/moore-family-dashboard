# ========================================
# MOORE FAMILY HUB - RECIPE SCHEDULING
# ========================================

from datetime import date
from fractions import Fraction
from meal_replacement import (
    meal_fingerprint,
    validate_replacement_token,
    StaleMealError
)

from recipe_scaling import (
    scale_recipe,
    validate_servings
)


class MealConflictError(Exception):

    def __init__(self, meal, token=None):

        self.meal = dict(meal)

        self.token = token

        super().__init__(
            "A meal is already scheduled for this date"
        )


def validate_meal_date(value):

    if not isinstance(value, str):
        raise ValueError("Invalid meal date")

    try:

        parsed = date.fromisoformat(value)

    except ValueError as error:

        raise ValueError(
            "Invalid meal date"
        ) from error

    if parsed.isoformat() != value:
        raise ValueError("Use YYYY-MM-DD date format")

    return value


def format_meal_quantity(ingredient):

    unit = ingredient.get("unit", "").strip()

    exact = ingredient.get("exact_quantity")

    if exact is None:
        return unit

    fraction = Fraction(exact)

    if fraction.denominator == 1:

        number = str(fraction.numerator)

    else:

        number = str(fraction)

    quantity = " ".join(
        part for part in [number, unit]
        if part
    )

    if len(quantity) > 49:

        raise ValueError(
            "Scaled quantity is too long for the meal planner"
        )

    return quantity


def schedule_recipe(
    conn,
    recipe,
    meal_date,
    servings,
    reconcile,
    generate_groceries=False,
    replacement_token=None
):

    validate_meal_date(meal_date)

    validate_servings(servings)

    if type(generate_groceries) is not bool:
        raise ValueError("Invalid grocery generation option")

    replacement_token = validate_replacement_token(
        replacement_token
    )

    scaled = scale_recipe(recipe, servings)

    existing = conn.execute("""
        SELECT id, meal_date, title
        FROM meals
        WHERE meal_date = ?
    """, (meal_date,)).fetchone()

    replacing = existing is not None

    if replacing:

        current_token = meal_fingerprint(
            conn,
            existing
        )

        if replacement_token is None:

            raise MealConflictError(
                existing,
                current_token
            )

        if replacement_token != current_token:

            raise StaleMealError(
                "The existing meal has changed. "
                "Review it before replacing."
            )

    elif replacement_token is not None:

        raise StaleMealError(
            "The existing meal no longer exists. "
            "Review the meal planner before continuing."
        )

    ingredients = [
        (
            ingredient["name"],
            format_meal_quantity(ingredient)
        )
        for ingredient in scaled["ingredients"]
    ]

    if replacing:

        meal_id = existing["id"]

        conn.execute("""
            UPDATE meals
            SET title = ?
            WHERE id = ?
        """, (scaled["title"], meal_id))

        conn.execute("""
            DELETE FROM meal_ingredients
            WHERE meal_id = ?
        """, (meal_id,))

    else:

        cursor = conn.execute("""
            INSERT INTO meals (meal_date, title)
            VALUES (?, ?)
        """, (
            meal_date,
            scaled["title"]
        ))

        meal_id = cursor.lastrowid

    conn.executemany("""
        INSERT INTO meal_ingredients (
            meal_id,
            name,
            quantity
        )
        VALUES (?, ?, ?)
    """, [
        (meal_id, name, quantity)
        for name, quantity in ingredients
    ])

    from meal_recipe_details import save_recipe_details

    save_recipe_details(
        conn,
        meal_id,
        {
            "servings": servings,
            "prep_time": scaled.get("prep_time", 0),
            "cook_time": scaled.get("cook_time", 0),
            "steps": scaled.get("steps", []),
            "notes": scaled.get("notes", "")
        }
    )

    reconcile(conn, meal_id)

    grocery_result = {
        "added": 0,
        "skipped": 0,
        "merged": 0
    }

    if generate_groceries:

        from smart_grocery import transfer_smart_ingredients

        selected = [
            row["id"]
            for row in conn.execute(
                "SELECT id FROM meal_ingredients "
                "WHERE meal_id = ? ORDER BY id",
                (meal_id,)
            )
        ]

        if selected:

            grocery_result = transfer_smart_ingredients(
                conn,
                meal_id,
                selected
            )

    return {
        "id": meal_id,
        "recipe_id": recipe["id"],
        "replaced": replacing,
        "title": scaled["title"],
        "meal_date": meal_date,
        "servings": servings,
        "ingredient_count": len(ingredients),
        "groceries_generated": generate_groceries,
        "grocery_result": grocery_result,
        "ingredients": [
            {
                "name": name,
                "quantity": quantity
            }
            for name, quantity in ingredients
        ],
        "message": (
            "Meal replaced successfully"
            if replacing
            else "Recipe scheduled successfully"
        )
    }
