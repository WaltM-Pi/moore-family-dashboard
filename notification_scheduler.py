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

    if now.hour < REMINDER_HOUR:
        return []

    today = now.date()

    with closing(sqlite3.connect(
        CALENDAR_DB.as_uri() + "?mode=ro",
        uri=True
    )) as db:

        db.row_factory = sqlite3.Row

        events = expand_calendar(
            db, today, today
        )

    reminders = []

    for event in events:

        if event.get("read_only"):
            continue

        category = event.get("category")

        if category not in ("Birthday", "Anniversary"):
            continue

        title = (
            "Birthday reminder"
            if category == "Birthday"
            else "Anniversary reminder"
        )

        reminders.append({
            "category": "milestones",
            "key": (
                f'{category}:{event["id"]}:{today}'
            ),
            "title": title,
            "body": event.get(
                "display_title", event["title"]
            )
        })

    return reminders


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

    reminders = get_reminders(now)

    devices = get_devices()

    print("Scheduler time:", now.isoformat())
    print("Eligible reminders:", len(reminders))
    print("Enabled devices:", len(devices))

    if dry_run:

        print("DRY RUN: No notifications will be sent.")

        for reminder in reminders:

            print(
                reminder["title"],
                "-",
                reminder["body"]
            )

        return

    init_history()

    for reminder in reminders:

        for device in devices:

            key = reminder["key"]
            device_id = device["id"]

            try:

                with closing(connect()) as db:

                    with db:

                        preferences = get_preferences(
                            db, device_id
                        )

            except LookupError:

                continue

            if not notification_allowed(
                reminder.get("category", "milestones"),
                preferences,
                datetime.now(TIMEZONE)
            ):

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
