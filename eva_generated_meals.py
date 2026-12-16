import json

from contextlib import closing
from datetime import date, timedelta

from meal_recipe_details import (
    validate_recipe_details,
    save_recipe_details
)

from recipe_scheduling import validate_meal_date


MAX_GENERATED_MEALS = 7


def validate_generated_recipe(recipe, servings):

    if not isinstance(recipe, dict):
        raise ValueError("Invalid generated recipe")

    title = recipe.get("title")

    if not isinstance(title, str):
        raise ValueError("Invalid meal title")

    title = title.strip()

    if not title or len(title) > 200:
        raise ValueError("Invalid meal title")

    if (
        type(recipe.get("servings")) is not int
        or recipe["servings"] != servings
    ):
        raise ValueError("Incorrect recipe servings")

    details = validate_recipe_details(recipe)

    if not details["steps"]:
        raise ValueError("Cooking instructions are required")

    ingredients = recipe.get("ingredients")

    if (
        not isinstance(ingredients, list)
        or not 1 <= len(ingredients) <= 100
    ):
        raise ValueError("Invalid recipe ingredients")

    cleaned = []

    for ingredient in ingredients:

        if not isinstance(ingredient, dict):
            raise ValueError("Invalid ingredient")

        name = ingredient.get("name")
        quantity = ingredient.get("quantity")

        if (
            not isinstance(name, str)
            or not isinstance(quantity, str)
        ):
            raise ValueError("Invalid ingredient")

        name = name.strip()
        quantity = quantity.strip()

        if (
            not name
            or len(name) > 150
            or not quantity
            or len(quantity) > 49
        ):
            raise ValueError("Invalid ingredient details")

        cleaned.append({
            "name": name,
            "quantity": quantity
        })

    result = {
        "title": title,
        "ingredients": cleaned,
        **details
    }

    if len(json.dumps(result).encode("utf-8")) > 20000:

        raise ValueError(
            "Generated recipe exceeds the size limit"
        )

    return result


def validate_generated_action(action, today):

    title = action.get("title")

    if not isinstance(title, str):
        raise ValueError("Invalid meal name")

    title = title.strip()

    if not title or len(title) > 200:
        raise ValueError("Invalid meal name")

    meal_date = validate_meal_date(
        action.get("meal_date", action.get("date"))
    )

    target = date.fromisoformat(meal_date)

    if not today <= target <= today + timedelta(days=366):

        raise ValueError("Invalid dinner date")

    servings = action.get(
        "servings", action.get("quantity")
    )

    if type(servings) is not int or not 1 <= servings <= 12:

        raise ValueError("Choose 1 to 12 servings")

    groceries = action.get("generate_groceries", False)

    if type(groceries) is not bool:

        raise ValueError("Invalid grocery transfer option")

    payload = {
        "title": title,
        "meal_date": meal_date,
        "servings": servings,
        "generate_groceries": groceries
    }

    if "recipe" in action:

        recipe = validate_generated_recipe(
            action["recipe"], servings
        )

        payload["recipe"] = recipe
        payload["title"] = recipe["title"]

    return {
        "kind": "generated_meal",
        "description": (
            f'Schedule {payload["title"]} on {meal_date} '
            f'for {servings} servings'
            + (" with groceries?" if groceries else "?")
        ),
        "payload": payload
    }


def prepare_generated_meals(actions, connection_factory):

    from eva_actions import household_date

    generated = [
        action for action in actions
        if action["kind"] == "generated_meal"
    ]

    if not generated:
        return actions

    if len(generated) > MAX_GENERATED_MEALS:

        raise ValueError(
            "Generate up to seven new dinners at a time"
        )

    dates = set()

    # Check every proposed dinner before consuming
    # recipe generation requests.

    with closing(connection_factory()) as conn:

        conn.execute("PRAGMA query_only = ON")
        conn.execute("BEGIN")

        for action in actions:

            if action["kind"] not in (
                "generated_meal", "recipe_schedule"
            ):
                continue

            target = action["payload"]["meal_date"]

            if target in dates:

                raise ValueError(
                    "Only one dinner can be scheduled per date"
                )

            dates.add(target)

            existing = conn.execute("""
                SELECT title FROM meals
                WHERE meal_date = ?
            """, (target,)).fetchone()

            if existing:

                raise ValueError(
                    f'{target} already has '
                    f'"{existing["title"]}" scheduled'
                )

    from meal_ai import (
        generate_recipe_data,
        RecipeGenerationError
    )

    result = []

    for action in actions:

        if action["kind"] != "generated_meal":

            result.append(action)
            continue

        payload = action["payload"]

        try:

            recipe = generate_recipe_data(
                payload["title"],
                payload["servings"]
            )

        except RecipeGenerationError as error:

            raise ValueError(
                f'Could not generate "{payload["title"]}": '
                + str(error)
            ) from None

        prepared = validate_generated_action(
            {
                **payload,
                "recipe": recipe
            },
            household_date()
        )

        result.append(prepared)

    return result


def execute_generated_meal(conn, payload):

    from grocery_lifecycle import (
        reconcile_meal_contributions
    )

    from smart_grocery import (
        transfer_smart_ingredients
    )

    if "recipe" not in payload:

        raise ValueError(
            "A complete generated recipe is required"
        )

    recipe = validate_generated_recipe(
        payload["recipe"],
        payload["servings"]
    )

    existing = conn.execute("""
        SELECT id FROM meals
        WHERE meal_date = ?
    """, (payload["meal_date"],)).fetchone()

    if existing:

        raise ValueError(
            "Dinner is already scheduled for "
            + payload["meal_date"]
        )

    cursor = conn.execute("""
        INSERT INTO meals (meal_date, title)
        VALUES (?, ?)
    """, (
        payload["meal_date"],
        recipe["title"]
    ))

    meal_id = cursor.lastrowid

    conn.executemany("""
        INSERT INTO meal_ingredients (
            meal_id, name, quantity
        )
        VALUES (?, ?, ?)
    """, [
        (
            meal_id,
            ingredient["name"],
            ingredient["quantity"]
        )
        for ingredient in recipe["ingredients"]
    ])

    save_recipe_details(conn, meal_id, recipe)

    reconcile_meal_contributions(conn, meal_id)

    groceries = {
        "added": 0,
        "merged": 0,
        "skipped": 0
    }

    if payload["generate_groceries"]:

        selected = [
            row["id"]
            for row in conn.execute("""
                SELECT id FROM meal_ingredients
                WHERE meal_id = ?
                ORDER BY id
            """, (meal_id,))
        ]

        groceries = transfer_smart_ingredients(
            conn, meal_id, selected
        )

    return {
        "id": meal_id,
        "meal_date": payload["meal_date"],
        "servings": payload["servings"],
        "groceries_generated":
            payload["generate_groceries"],
        "grocery_result": groceries
    }
