# ========================================
# MOORE FAMILY HUB - ATLAS INTELLIGENCE
# ========================================

from datetime import date, timedelta
from contextlib import closing
import re


def normalize_message(message):

    return re.sub(
        r"\s+",
        " ",
        message.strip().casefold()
    )


def requested_date(message):

    today = date.today()

    if "tomorrow" in message:
        return today + timedelta(days=1)

    return today


def read_dinner(conn, target):

    meal = conn.execute("""
        SELECT title
        FROM meals
        WHERE meal_date = ?
    """, (target.isoformat(),)).fetchone()

    label = (
        "tonight"
        if target == date.today()
        else "tomorrow"
    )

    if meal is None:

        return f"No dinner is scheduled for {label}."

    return (
        f"You're having {meal['title']} "
        f"for dinner {label}."
    )


def read_list(conn, list_type):

    rows = conn.execute("""
        SELECT title
        FROM list_items
        WHERE list_type = ?
        AND completed = 0
        ORDER BY id
    """, (list_type,)).fetchall()

    if not rows:

        if list_type == "grocery":
            return "Your grocery list is all caught up!"

        return "You have no outstanding tasks!"

    label = (
        "grocery items"
        if list_type == "grocery"
        else "tasks"
    )

    titles = [
        row["title"] for row in rows[:50]
    ]

    answer = (
        f"You have {len(rows)} outstanding {label}:\n"
        + "\n".join(
            f"- {title}" for title in titles
        )
    )

    if len(rows) > 50:

        answer += (
            f"\nAnd {len(rows) - 50} more."
        )

    return answer


def read_calendar(conn, target):

    events = conn.execute("""
        SELECT title, time
        FROM events
        WHERE date = ?
        ORDER BY time, id
    """, (target.isoformat(),)).fetchall()

    label = (
        "today"
        if target == date.today()
        else "tomorrow"
    )

    if not events:

        return (
            f"You have no saved calendar events "
            f"for {label}."
        )

    lines = []

    for event in events[:50]:

        event_time = event["time"] or "All day"

        lines.append(
            f"- {event_time}: {event['title']}"
        )

    answer = (
        f"Your scheduled events for {label}:\n"
        + "\n".join(lines)
    )

    if len(events) > 50:

        answer += (
            f"\nAnd {len(events) - 50} more."
        )

    return answer


def respond(message, connection_factory):

    if not isinstance(message, str):
        raise ValueError("Invalid message")

    if not message.strip():
        raise ValueError("Message cannot be empty")

    if len(message) > 1000:
        raise ValueError("Message is too long")


    from atlas_actions import propose_action

    action = propose_action(message)

    if action is not None:

        return {
            "reply": action["description"],
            "source": "local",
            "intent": "action",
            "ai_requests": 0,
            "action": action
        }

    normalized = normalize_message(message)

    intent = None

    if re.fullmatch(
        r"(?:hey (?:eva|atlas)[, ]+)?"
        r"what(?:'s| is) for dinner"
        r"(?: today| tonight| tomorrow)?[?.!]?",
        normalized
    ):
        intent = "dinner"

    elif normalized in (
        "what's on my grocery list?",
        "what is on my grocery list?",
        "show my grocery list",
        "what groceries do we need?"
    ):
        intent = "grocery"

    elif normalized in (
        "what tasks do i have left?",
        "show my tasks",
        "show my to-do list"
    ):
        intent = "todo"

    elif re.fullmatch(
        r"what(?:'s| is) on my calendar"
        r"(?: today| tomorrow)?[?.!]?",
        normalized
    ):
        intent = "calendar"

    if intent is None:

        return {
            "reply": (
                "I'm still learning. Try asking "
                "about dinner, groceries, tasks, "
                "or your calendar."
            ),
            "source": "local",
            "intent": "unknown",
            "ai_requests": 0
        }

    with closing(connection_factory()) as conn:

        conn.execute("PRAGMA query_only = ON")

        target = requested_date(normalized)

        if intent == "dinner":
            answer = read_dinner(conn, target)

        elif intent == "grocery":
            answer = read_list(conn, "grocery")

        elif intent == "todo":
            answer = read_list(conn, "todo")

        else:
            answer = read_calendar(conn, target)

    return {
        "reply": answer,
        "source": "local",
        "intent": intent,
        "ai_requests": 0
    }
