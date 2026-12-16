from datetime import timedelta
import re

from household_chores import (
    initialize_chores,
    household_today,
    generate_occurrences
)


FIELDS = (
    "title", "category", "frequency",
    "weekday", "month_day", "quarter_month",
    "assigned_to", "estimated_minutes",
    "reminder_time", "maintenance_check", "enabled"
)


def validate_template(data):

    if not isinstance(data, dict):
        raise ValueError("Invalid routine data")

    def string(key, maximum):

        value = data.get(key)

        if not isinstance(value, str):
            raise ValueError(f"Invalid {key}")

        value = value.strip()

        if not value or len(value) > maximum:
            raise ValueError(f"Invalid {key}")

        return value

    def integer(key, minimum, maximum, default):

        value = data.get(key, default)

        if (
            type(value) is not int
            or not minimum <= value <= maximum
        ):
            raise ValueError(f"Invalid {key}")

        return value

    def boolean(key, default):

        value = data.get(key, default)

        if type(value) is not bool:
            raise ValueError(f"Invalid {key}")

        return int(value)

    frequency = data.get("frequency")

    if frequency not in (
        "daily", "weekly", "monthly", "quarterly"
    ):
        raise ValueError("Invalid frequency")

    assigned = data.get("assigned_to", "Either")

    if assigned not in ("Walter", "Lily", "Either"):
        raise ValueError("Invalid household member")

    reminder = data.get("reminder_time")

    if reminder == "":
        reminder = None

    if reminder is not None:

        if (
            not isinstance(reminder, str)
            or not re.fullmatch(
                r"(?:[01]\d|2[0-3]):[0-5]\d",
                reminder
            )
        ):
            raise ValueError("Invalid reminder time")

    return {
        "title": string("title", 200),
        "category": string("category", 60),
        "frequency": frequency,
        "weekday": integer("weekday", 0, 6, 0)
            if frequency == "weekly" else 0,
        "month_day": integer("month_day", 1, 31, 1)
            if frequency in ("monthly", "quarterly") else 1,
        "quarter_month": integer("quarter_month", 1, 3, 1)
            if frequency == "quarterly" else 1,
        "assigned_to": assigned,
        "estimated_minutes": integer(
            "estimated_minutes", 1, 480, 10
        ),
        "reminder_time": reminder,
        "maintenance_check": boolean(
            "maintenance_check", False
        ),
        "enabled": boolean("enabled", True)
    }


def get_template(conn, template_id):

    row = conn.execute("""
        SELECT *
        FROM household_chore_templates
        WHERE id = ?
    """, (template_id,)).fetchone()

    if row is None:
        raise LookupError("Routine not found")

    return dict(row)


def create_template(conn, data, today=None):

    initialize_chores(conn)

    today = today or household_today()

    values = validate_template(data)

    columns = ", ".join(FIELDS)

    placeholders = ", ".join(
        "?" for _ in FIELDS
    )

    cursor = conn.execute(
        f"""
        INSERT INTO household_chore_templates (
            {columns}, start_date
        )
        VALUES ({placeholders}, ?)
        """,
        (
            *(values[key] for key in FIELDS),
            today.isoformat()
        )
    )

    generate_occurrences(conn, today)

    return get_template(conn, cursor.lastrowid)


def update_template(
    conn, template_id, data, today=None
):

    initialize_chores(conn)

    today = today or household_today()

    values = validate_template(data)

    generate_occurrences(conn, today)

    previous = get_template(conn, template_id)

    schedule_fields = (
        "frequency", "weekday",
        "month_day", "quarter_month"
    )

    schedule_changed = any(
        previous[key] != values[key]
        for key in schedule_fields
    )

    reenabled = (
        not previous["enabled"]
        and values["enabled"]
    )

    start_date = previous["start_date"]

    if schedule_changed or reenabled:

        start_date = (
            today + timedelta(days=1)
        ).isoformat()

    assignments = ", ".join(
        f"{key} = ?" for key in FIELDS
    )

    conn.execute(
        f"""
        UPDATE household_chore_templates
        SET {assignments}, start_date = ?
        WHERE id = ?
        """,
        (
            *(values[key] for key in FIELDS),
            start_date,
            template_id
        )
    )

    if not values["enabled"] or schedule_changed:

        conn.execute("""
            UPDATE household_chore_occurrences
            SET status = 'skipped'
            WHERE template_id = ?
              AND status = 'pending'
        """, (template_id,))

    else:

        conn.execute("""
            UPDATE household_chore_occurrences
            SET title = ?,
                category = ?,
                assigned_to = ?,
                estimated_minutes = ?,
                reminder_time = ?,
                maintenance_check = ?
            WHERE template_id = ?
              AND status = 'pending'
        """, (
            values["title"],
            values["category"],
            values["assigned_to"],
            values["estimated_minutes"],
            values["reminder_time"],
            values["maintenance_check"],
            template_id
        ))

    return get_template(conn, template_id)
