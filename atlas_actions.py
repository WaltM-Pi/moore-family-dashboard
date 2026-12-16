import re

from datetime import date, timedelta


def propose_action(message):

    message = message.strip()

    message = re.sub(
        r"^(?:hey\s+)?(?:eva|atlas)[,\s]+",
        "",
        message,
        flags=re.IGNORECASE
    )

    patterns = [
        (
            "grocery",
            r"add (.+?) to (?:my |the |our )?grocery list[.!]?"
        ),
        (
            "todo",
            r"add a task(?: to| called)? (.+?)[.!]?"
        ),
        (
            "event",
            r"add an event (today|tomorrow) called (.+?)[.!]?"
        )
    ]

    for kind, pattern in patterns:

        match = re.fullmatch(
            pattern,
            message,
            re.IGNORECASE
        )

        if not match:
            continue

        title = match.group(
            2 if kind == "event" else 1
        ).strip()

        if not title or len(title) > 200:
            raise ValueError("Invalid action title")

        if kind == "grocery":

            return {
                "kind": "grocery",
                "description": f"Add {title} to your grocery list?",
                "payload": {
                    "title": title,
                    "quantity": 1,
                    "unit": "each"
                }
            }

        if kind == "todo":

            return {
                "kind": "todo",
                "description": f"Create task: {title}?",
                "payload": {"title": title}
            }

        target = date.today()

        if match.group(1).casefold() == "tomorrow":
            target += timedelta(days=1)

        return {
            "kind": "event",
            "description": (
                f"Add {title} to your calendar "
                f"on {target.isoformat()} as an all-day event?"
            ),
            "payload": {
                "title": title,
                "date": target.isoformat(),
                "time": "",
                "category": "Other",
                "recurrence": "none"
            }
        }

    return None
