import math
import re

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

TIMEZONE = ZoneInfo("America/New_York")

MAX_ACTIONS = 20

GROCERY_UNITS = {
    "each", "lb", "oz"
}

EVENT_CATEGORIES = {
    "Family", "Work", "Appointment", "Other"
}

ACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {
            "type": "string",
            "enum": ["grocery", "todo", "event", "recipe_schedule", "generated_meal"]
        },
        "title": {"type": "string"},
        "quantity": {"type": "number"},
        "unit": {"type": "string"},
        "date": {"type": "string"},
        "time": {"type": "string"},
        "category": {"type": "string"},
        "generate_groceries": {"type": "boolean"}
    },
    "required": [
        "kind", "title", "quantity", "unit",
        "date", "time", "category", "generate_groceries"
    ],
    "additionalProperties": False
}


def household_date():

    return datetime.now(TIMEZONE).date()


def clean_title(value):

    if not isinstance(value, str):

        raise ValueError("Invalid action title")

    value = " ".join(value.split())

    if not value or len(value) > 200:

        raise ValueError("Invalid action title")

    return value


def validate_action(action, today=None):

    today = today or household_date()

    if not isinstance(action, dict):

        raise ValueError("Invalid action")

    kind = action.get("kind")

    if kind == "generated_meal":

        from eva_generated_meals import validate_generated_action

        return validate_generated_action(action, today)

    if kind == "recipe_schedule":

        from eva_recipe_actions import validate_recipe_action

        return validate_recipe_action(action, today)

    if kind in ("memory_save", "memory_forget"):

        from eva_memory import validate_memory

        title, category = validate_memory(
            action.get("title"),
            action.get("category", "General")
        )

        payload = {"title": title}

        if kind == "memory_save":

            payload["category"] = category
            description = f"Remember: {title}?"

        else:

            memory_id = action.get("memory_id")

            if type(memory_id) is not int or memory_id < 1:
                raise ValueError("Invalid memory ID")

            payload["memory_id"] = memory_id
            description = f"Forget: {title}?"

        return {
            "kind": kind,
            "description": description,
            "payload": payload
        }

    title = clean_title(action.get("title"))

    if kind == "grocery":

        quantity = action.get("quantity")
        unit = action.get("unit")

        if (
            type(quantity) not in (int, float)
            or not math.isfinite(quantity)
            or not 0 < quantity <= 10000
        ):

            raise ValueError("Invalid grocery quantity")

        if unit not in GROCERY_UNITS:

            raise ValueError("Unsupported grocery unit")

        return {
            "kind": "grocery",
            "description": (
                f"Add {quantity:g} {unit} of "
                f"{title} to the grocery list?"
            ),
            "payload": {
                "title": title,
                "quantity": quantity,
                "unit": unit
            }
        }

    if kind == "todo":

        return {
            "kind": "todo",
            "description": f"Create task: {title}?",
            "payload": {
                "title": title
            }
        }

    if kind == "event":

        raw_date = action.get("date")

        if not isinstance(raw_date, str):

            raise ValueError("Invalid event date")

        try:

            target = date.fromisoformat(raw_date)

        except ValueError:

            raise ValueError(
                "Invalid event date"
            ) from None

        if target.isoformat() != raw_date:

            raise ValueError("Invalid event date format")

        if not today <= target <= today + timedelta(days=366):

            raise ValueError(
                "Event must be within the next year"
            )

        clock = action.get("time", "")

        if not isinstance(clock, str):

            raise ValueError("Invalid event time")

        if clock and not re.fullmatch(
            r"(?:[01]\d|2[0-3]):[0-5]\d",
            clock
        ):

            raise ValueError("Invalid event time")

        category = action.get("category", "Other")

        if category not in EVENT_CATEGORIES:

            raise ValueError("Invalid event category")

        return {
            "kind": "event",
            "description": (
                f"Add {title} on {target.isoformat()} "
                f"at {clock or 'All day'}?"
            ),
            "payload": {
                "title": title,
                "date": target.isoformat(),
                "time": clock,
                "category": category,
                "recurrence": "none"
            }
        }

    raise ValueError("Unsupported action type")


def validate_actions(actions, today=None):

    if not isinstance(actions, list):

        raise ValueError("Invalid action list")

    if len(actions) > MAX_ACTIONS:

        raise ValueError("Too many proposed actions")

    today = today or household_date()

    return [
        validate_action(action, today)
        for action in actions
    ]


def requires_cloud(message):

    text = message.casefold().strip()

    text = re.sub(
        r"^(?:hey\s+)?(?:eva|atlas)[,\s]+",
        "",
        text
    )

    # Prevent the legacy parser from treating a compound
    # request or quantity as a single grocery item.

    if not text.startswith("add "):

        return False

    if re.search(
        r"[,;\n]|\b(?:and|also|then)\b",
        text
    ):

        return True

    if "grocery list" in text:

        if re.search(
            r"\b(?:\d+(?:\.\d+)?|one|two|three|four|five|"
            r"six|seven|eight|nine|ten|half|dozen|"
            r"pound|pounds|lbs?|ounce|ounces|oz|"
            r"gallon|gallons|cup|cups|package|packages)\b",
            text
        ):

            return True

    return False
