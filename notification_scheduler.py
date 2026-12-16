# ========================================
# MOORE FAMILY HUB - NOTIFICATION SCHEDULER
# ========================================

import argparse
import sqlite3

from pathlib import Path
from contextlib import closing
from datetime import datetime
from zoneinfo import ZoneInfo

from calendar_engine import expand_calendar

from datetime import timedelta

from household_chores import get_current_chores

from notification_briefings import (
    daily_summary,
    briefing_reminders
)

from notification_reminders import (
    calendar_reminders,
    chore_reminders
)

from notification_preferences import (
    get_preferences,
    notification_allowed
)

from notification_engine import (
    connect,
    init_notifications,
    send_notification
)


TIMEZONE = ZoneInfo("America/New_York")

CALENDAR_DB = (
    Path(__file__).resolve().parent / "dashboard.db"
)

REMINDER_HOUR = 8


def init_history():

    init_notifications()

    with closing(connect()) as db:
        with db:

            db.execute("""
                CREATE TABLE IF NOT EXISTS notification_history (
                    reminder_key TEXT NOT NULL,
                    device_id INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    attempted_at TEXT NOT NULL,
                    PRIMARY KEY (reminder_key, device_id)
                )
            """)


def get_reminders(now):

    now = now.astimezone(TIMEZONE)

    today = now.date()

    with closing(sqlite3.connect(
        CALENDAR_DB, timeout=10
    )) as db:

        db.row_factory = sqlite3.Row

        db.execute("PRAGMA foreign_keys = ON")

        db.execute("BEGIN IMMEDIATE")

        events = expand_calendar(
            db,
            today,
            today + timedelta(days=1)
        )

        chores = get_current_chores(db, today)

        db.commit()

    return (
        calendar_reminders(events, now)
        + chore_reminders(chores, now)
    )


def get_daily_summary(now):

    today = now.astimezone(TIMEZONE).date()

    with closing(sqlite3.connect(
        CALENDAR_DB, timeout=10
    )) as db:

        db.row_factory = sqlite3.Row

        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")

        events = expand_calendar(db, today, today)

        chores = get_current_chores(db, today)

        todos = db.execute("""
            SELECT completed
            FROM list_items
            WHERE list_type = 'todo'
        """).fetchall()

        meal = db.execute("""
            SELECT title
            FROM meals
            WHERE meal_date = ?
        """, (today.isoformat(),)).fetchone()

        result = daily_summary(
            events,
            chores,
            todos,
            meal["title"] if meal else None
        )

        db.commit()

    return result


def chore_still_eligible(reminder):

    occurrence_id = reminder.get("occurrence_id")

    if occurrence_id is None:
        return True

    with closing(sqlite3.connect(
        CALENDAR_DB.as_uri() + "?mode=ro",
        uri=True,
        timeout=10
    )) as db:

        db.row_factory = sqlite3.Row

        item = db.execute("""
            SELECT o.*, t.enabled
            FROM household_chore_occurrences o
            JOIN household_chore_templates t
                ON t.id = o.template_id
            WHERE o.id = ?
        """, (occurrence_id,)).fetchone()

    if item is None or not item["enabled"]:
        return False

    if item["status"] != "pending":
        return False

    effective_date = (
        item["rescheduled_date"] or item["due_date"]
    )

    return (
        effective_date == reminder["effective_date"]
        and item["reminder_time"] == reminder["reminder_time"]
        and effective_date ==
            datetime.now(TIMEZONE).date().isoformat()
    )


def get_devices():

    with closing(connect()) as db:

        return db.execute("""
            SELECT id, endpoint, device_name
            FROM subscriptions
            WHERE enabled = 1
        """).fetchall()


def claim_reminder(key, device_id, now):

    with closing(connect()) as db:
        with db:

            result = db.execute("""
                INSERT OR IGNORE INTO notification_history (
                    reminder_key,
                    device_id,
                    status,
                    attempted_at
                )
                VALUES (?, ?, 'pending', ?)
            """, (
                key,
                device_id,
                now.isoformat()
            ))

            return result.rowcount == 1


def finish_reminder(key, device_id, success):

    with closing(connect()) as db:
        with db:

            db.execute("""
                UPDATE notification_history
                SET status = ?
                WHERE reminder_key = ?
                AND device_id = ?
            """, (
                "sent" if success else "failed",
                key,
                device_id
            ))


def run(dry_run=True):

    now = datetime.now(TIMEZONE)

    init_history()

    reminders = get_reminders(now)

    devices = get_devices()

    print("Scheduler time:", now.isoformat())
    print("Eligible shared reminders:", len(reminders))
    print("Enabled devices:", len(devices))

    if dry_run:
        print("DRY RUN: No notifications will be sent.")

    summary = None

    for device in devices:

        device_id = device["id"]

        try:

            with closing(connect()) as db:

                with db:

                    preferences = get_preferences(
                        db, device_id
                    )

        except LookupError:

            continue

        personal = []

        if (
            preferences["daily_briefing"]
            or preferences["dinner"]
        ):

            if summary is None:
                summary = get_daily_summary(now)

            personal = briefing_reminders(
                summary, preferences, now
            )

        for reminder in reminders + personal:

            if not notification_allowed(
                reminder.get("category", "milestones"),
                preferences,
                datetime.now(TIMEZONE)
            ):
                continue

            if not chore_still_eligible(reminder):
                continue

            key = reminder["key"]

            if dry_run:

                print(
                    device["device_name"],
                    "|",
                    reminder["title"],
                    "-",
                    reminder["body"]
                )

                continue

            if not claim_reminder(
                key, device_id, now
            ):
                continue

            result = send_notification(
                endpoint=device["endpoint"],
                title=reminder["title"],
                body=reminder["body"],
                tag=key
            )

            success = bool(result.get("success"))

            finish_reminder(
                key, device_id, success
            )

            print(
                device["device_name"],
                ":", "SENT" if success else "FAILED"
            )

    print("Scheduler check complete.")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--send",
        action="store_true",
        help="Enable live notification delivery"
    )

    args = parser.parse_args()

    run(dry_run=not args.send)
