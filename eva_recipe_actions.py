import hashlib
import json

from contextlib import closing
from datetime import date, timedelta

from recipe_scaling import validate_servings
from recipe_scheduling import (
    validate_meal_date,
    schedule_recipe,
    MealConflictError
)


def load_recipe(conn, recipe_id):

    from recipe_api import get_recipe

    return get_recipe(conn, recipe_id)


def recipe_fingerprint(recipe):

    return hashlib.sha256(
        json.dumps(
            recipe,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()


def validate_recipe_action(action, today):

    title = action.get("title")

    if not isinstance(title, str):
        raise ValueError("Invalid recipe title")

    title = " ".join(title.split())

    if not title or len(title) > 200:
        raise ValueError("Invalid recipe title")

    meal_date = validate_meal_date(
        action.get("meal_date", action.get("date"))
    )

    target = date.fromisoformat(meal_date)

    if not today <= target <= today + timedelta(days=366):
        raise ValueError(
            "Dinner must be scheduled within the next year"
        )

    servings = validate_servings(
        action.get("servings", action.get("quantity"))
    )

    groceries = action.get("generate_groceries", False)

    if type(groceries) is not bool:
        raise ValueError("Invalid grocery transfer option")

    payload = {
        "title": title,
        "meal_date": meal_date,
        "servings": servings,
        "generate_groceries": groceries
    }

    recipe_id = action.get("recipe_id")
    fingerprint = action.get("recipe_fingerprint")

    if recipe_id is not None or fingerprint is not None:

        if type(recipe_id) is not int or recipe_id < 1:
            raise ValueError("Invalid recipe ID")

        if (
            not isinstance(fingerprint, str)
            or len(fingerprint) != 64
            or any(c not in "0123456789abcdef"
                   for c in fingerprint)
        ):
            raise ValueError("Invalid recipe fingerprint")

        payload["recipe_id"] = recipe_id
        payload["recipe_fingerprint"] = fingerprint

    return {
        "kind": "recipe_schedule",
        "description": (
            f"Schedule {title} on {meal_date} "
            f"for {servings} servings"
            + (" and add its groceries?"
               if groceries else "?")
        ),
        "payload": payload
    }


def bind_recipe_proposals(actions, connection_factory):

    if not any(
        action["kind"] == "recipe_schedule"
        for action in actions
    ):
        return actions

    from eva_actions import household_date

    result = []
    occupied_dates = set()

    with closing(connection_factory()) as conn:

        conn.execute("PRAGMA query_only = ON")
        conn.execute("BEGIN")

        for action in actions:

            if action["kind"] != "recipe_schedule":

                result.append(action)
                continue

            payload = action["payload"]

            title = payload["title"]
            meal_date = payload["meal_date"]

            if meal_date in occupied_dates:
                raise ValueError(
                    "Only one dinner can be scheduled per date"
                )

            matches = [
                row for row in conn.execute(
                    "SELECT id, title FROM recipes"
                ).fetchall()
                if " ".join(
                    row["title"].split()
                ).casefold() == title.casefold()
            ]

            if not matches:
                raise LookupError(
                    f'No saved recipe named "{title}".'
                )

            if len(matches) != 1:
                raise ValueError(
                    f'Multiple saved recipes match "{title}". '
                    "Choose the recipe from your recipe book."
                )

            existing = conn.execute("""
                SELECT title FROM meals
                WHERE meal_date = ?
            """, (meal_date,)).fetchone()

            if existing:
                raise ValueError(
                    f'{meal_date} already has '
                    f'"{existing["title"]}" scheduled. '
                    "Use the meal planner to replace it."
                )

            recipe = load_recipe(
                conn, matches[0]["id"]
            )

            if recipe is None:
                raise LookupError("Recipe not found")

            bound = validate_recipe_action(
                {
                    **payload,
                    "title": recipe["title"],
                    "recipe_id": recipe["id"],
                    "recipe_fingerprint":
                        recipe_fingerprint(recipe)
                },
                household_date()
            )

            result.append(bound)
            occupied_dates.add(meal_date)

    return result


def execute_recipe_schedule(conn, payload):

    from grocery_lifecycle import (
        reconcile_meal_contributions
    )

    recipe_id = payload.get("recipe_id")

    if recipe_id is None:
        raise ValueError(
            "Recipe proposal must be resolved before approval"
        )

    recipe = load_recipe(conn, recipe_id)

    if recipe is None:
        raise LookupError("Recipe no longer exists")

    if (
        recipe_fingerprint(recipe)
        != payload.get("recipe_fingerprint")
    ):
        raise ValueError(
            "The recipe changed after approval was requested. "
            "Ask EVA again."
        )

    try:

        result = schedule_recipe(
            conn,
            recipe,
            payload["meal_date"],
            payload["servings"],
            reconcile_meal_contributions,
            generate_groceries=payload[
                "generate_groceries"
            ]
        )

    except MealConflictError:

        raise ValueError(
            "Dinner is already scheduled for this date. "
            "No changes were saved."
        ) from None

    # Never commit here.
    # EVA's batch execution owns the transaction.

    return {
        "id": result["id"],
        "meal_date": result["meal_date"],
        "servings": result["servings"],
        "groceries_generated":
            result["groceries_generated"],
        "grocery_result": result["grocery_result"]
    }
