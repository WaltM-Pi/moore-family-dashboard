# ========================================
# MOORE FAMILY HUB - RECIPE SCHEDULING
# ========================================

from datetime import date
from fractions import Fraction

from recipe_scaling import (
    scale_recipe,
    validate_servings
)


class MealConflictError(Exception):

    def __init__(self, meal):

        self.meal = dict(meal)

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
    reconcile
):

    validate_meal_date(meal_date)

    validate_servings(servings)

    scaled = scale_recipe(recipe, servings)

    existing = conn.execute("""
        SELECT id, meal_date, title
        FROM meals
        WHERE meal_date = ?
    """, (meal_date,)).fetchone()

    if existing is not None:

        raise MealConflictError(existing)

    ingredients = [
        (
            ingredient["name"],
            format_meal_quantity(ingredient)
        )
        for ingredient in scaled["ingredients"]
    ]

    cursor = conn.execute("""
        INSERT INTO meals (
            meal_date,
            title
        )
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

    reconcile(conn, meal_id)

    return {
        "id": meal_id,
        "recipe_id": recipe["id"],
        "title": scaled["title"],
        "meal_date": meal_date,
        "servings": servings,
        "ingredient_count": len(ingredients),
        "ingredients": [
            {
                "name": name,
                "quantity": quantity
            }
            for name, quantity in ingredients
        ],
        "message": "Recipe scheduled successfully"
    }
