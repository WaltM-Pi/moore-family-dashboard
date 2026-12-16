from datetime import date, timedelta

from household_chores import (
    household_today,
    generate_occurrences,
    scheduled_on
)


def reschedule_occurrence(
    conn, occurrence_id, target_date, today=None
):

    today = today or household_today()

    if not isinstance(target_date, str):
        raise ValueError("Select a valid date")

    try:
        target = date.fromisoformat(target_date)
    except ValueError:
        raise ValueError("Select a valid date") from None

    if target.isoformat() != target_date:
        raise ValueError("Use YYYY-MM-DD format")

    if not today <= target <= today + timedelta(days=366):
        raise ValueError(
            "Select a date between today and one year from today"
        )

    generate_occurrences(conn, today)

    row = conn.execute("""
        SELECT *
        FROM household_chore_occurrences
        WHERE id = ?
    """, (occurrence_id,)).fetchone()

    if row is None:
        raise LookupError("Chore not found")

    if row["status"] != "pending":
        raise ValueError(
            "Only pending chores can be rescheduled"
        )

    if row["frequency"] == "daily":
        raise ValueError(
            "Daily chores can be completed or skipped"
        )

    template = conn.execute("""
        SELECT *
        FROM household_chore_templates
        WHERE id = ?
    """, (row["template_id"],)).fetchone()

    if template is None or not template["enabled"]:
        raise ValueError("This routine is disabled")

    original = date.fromisoformat(row["due_date"])

    if target < original:
        raise ValueError(
            "Cannot move this chore before its original date"
        )

    # Do not overlap or pass the next recurring occurrence.

    day = original + timedelta(days=1)

    while day <= target:

        if scheduled_on(template, day):
            raise ValueError(
                "Choose a date before the next recurring chore"
            )

        day += timedelta(days=1)

    conn.execute("""
        UPDATE household_chore_occurrences
        SET rescheduled_date = ?
        WHERE id = ?
    """, (
        target_date if target != original else None,
        occurrence_id
    ))

    return dict(conn.execute("""
        SELECT *
        FROM household_chore_occurrences
        WHERE id = ?
    """, (occurrence_id,)).fetchone())


def get_rescheduled_chores(conn, today=None):

    today = today or household_today()

    generate_occurrences(conn, today)

    rows = conn.execute("""
        SELECT *
        FROM household_chore_occurrences
        WHERE status = 'pending'
          AND rescheduled_date > ?
        ORDER BY rescheduled_date, id
    """, (today.isoformat(),)).fetchall()

    return [dict(row) for row in rows]
