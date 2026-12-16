from datetime import datetime, timedelta
from contextlib import closing
from zoneinfo import ZoneInfo

from calendar_engine import expand_calendar
from eva_memory import memory_context

TIMEZONE = ZoneInfo("America/New_York")


def household_context(connection_factory, now=None):

    now = now or datetime.now(TIMEZONE)
    now = now.astimezone(TIMEZONE)

    today = now.date()
    end = today + timedelta(days=13)

    with closing(connection_factory()) as db:

        # Protect this connection from accidental database writes.
        db.execute("PRAGMA query_only = ON")
        db.execute("BEGIN")

        tables = {
            row[0]
            for row in db.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
            """)
        }

        def rows(sql, parameters=()):

            return [
                dict(row)
                for row in db.execute(
                    sql, parameters
                ).fetchall()
            ]

        events = expand_calendar(db, today, end)

        events = [
            {
                "title": event.get("display_title")
                    or event["title"],
                "date": event["date"],
                "time": event.get("time"),
                "category": event.get("category")
            }
            for event in events
            if not event.get("read_only")
        ]

        events.sort(
            key=lambda event: (
                event["date"],
                event["time"] or ""
            )
        )

        meals = rows("""
            SELECT meal_date AS date, title
            FROM meals
            WHERE meal_date BETWEEN ? AND ?
            ORDER BY meal_date
        """, (
            today.isoformat(),
            end.isoformat()
        )) if "meals" in tables else []

        tasks = rows("""
            SELECT title
            FROM list_items
            WHERE list_type = 'todo'
              AND completed = 0
            ORDER BY id
            LIMIT 50
        """) if "list_items" in tables else []

        groceries = rows("""
            SELECT title
            FROM list_items
            WHERE list_type = 'grocery'
              AND completed = 0
            ORDER BY id
            LIMIT 100
        """) if "list_items" in tables else []

        chores = []

        if "household_chore_occurrences" in tables:

            chores = rows("""
                SELECT
                    o.title,
                    o.category,
                    o.assigned_to,
                    o.estimated_minutes,
                    o.reminder_time,
                    COALESCE(
                        o.rescheduled_date,
                        o.due_date
                    ) AS date
                FROM household_chore_occurrences o
                JOIN household_chore_templates t
                    ON t.id = o.template_id
                WHERE o.status = 'pending'
                  AND t.enabled = 1
                  AND COALESCE(
                      o.rescheduled_date,
                      o.due_date
                  ) <= ?
                ORDER BY date, o.id
                LIMIT 100
            """, (today.isoformat(),))

        for chore in chores:

            chore["overdue"] = (
                chore["date"] < today.isoformat()
            )

        recipes = rows("""
            SELECT
                title,
                category,
                servings,
                prep_time,
                cook_time,
                favorite
            FROM recipes
            ORDER BY favorite DESC, updated_at DESC
            LIMIT 30
        """) if "recipes" in tables else []

        preferences = rows("""
            SELECT preference, value
            FROM meal_preferences
            ORDER BY preference
            LIMIT 30
        """) if "meal_preferences" in tables else []

        memories = memory_context(db)

    tonight = next(
        (
            meal["title"]
            for meal in meals
            if meal["date"] == today.isoformat()
        ),
        None
    )

    return {
        "timezone": "America/New_York",
        "household_memories": memories,
        "today": today.isoformat(),
        "weekday": today.strftime("%A"),
        "local_time": now.strftime("%H:%M"),
        "planning_through": end.isoformat(),
        "calendar": events[:50],
        "meals": meals,
        "tonight": tonight,
        "outstanding_tasks": tasks,
        "groceries": groceries,
        "chores": chores,
        "estimated_chore_minutes": sum(
            item["estimated_minutes"]
            for item in chores
        ),
        "saved_recipes": recipes,
        "meal_preferences": preferences
    }
