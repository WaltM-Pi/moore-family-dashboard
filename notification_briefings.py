from datetime import timedelta

from notification_reminders import (
    local_datetime,
    reminder_window,
    TIMEZONE
)


def daily_summary(events, chores, todos, meal):

    pending_chores = [
        item for item in chores
        if item["status"] == "pending"
    ]

    pending_todos = [
        item for item in todos
        if not item["completed"]
    ]

    minutes = sum(
        item["estimated_minutes"]
        for item in pending_chores
    )

    event_count = sum(
        not event.get("read_only")
        for event in events
    )

    return {
        "event_count": event_count,
        "chore_count": len(pending_chores),
        "task_count": len(pending_todos),
        "estimated_minutes": minutes,
        "meal": meal
    }


def briefing_reminders(summary, preferences, now):

    now = now.astimezone(TIMEZONE)

    today = now.date()

    expires = local_datetime(
        today + timedelta(days=1),
        "00:00"
    )

    reminders = []

    if preferences["daily_briefing"]:

        scheduled = local_datetime(
            today,
            preferences["briefing_time"]
        )

        # A morning briefing should not arrive late at night.

        briefing_expiry = min(
            scheduled + timedelta(hours=4),
            expires
        )

        if reminder_window(
            now, scheduled, briefing_expiry
        ):

            meal = (
                summary["meal"]
                or "No dinner planned yet"
            )

            body = (
                f'{summary["event_count"]} calendar event(s), '
                f'{summary["chore_count"]} household chore(s), '
                f'{summary["task_count"]} outstanding task(s). '
                f'Estimated chores: '
                f'{summary["estimated_minutes"]} min. '
                f'Dinner: {meal}.'
            )

            reminders.append({
                "category": "daily_briefing",
                "key": f"briefing:{today}",
                "title": "Your daily household briefing",
                "body": body
            })

    if preferences["dinner"] and summary["meal"]:

        scheduled = local_datetime(
            today,
            preferences["dinner_time"]
        )

        dinner_expiry = min(
            scheduled + timedelta(hours=3),
            expires
        )

        if reminder_window(
            now, scheduled, dinner_expiry
        ):

            reminders.append({
                "category": "dinner",
                "key": f"dinner:{today}",
                "title": "Tonight's dinner",
                "body": summary["meal"]
            })

    return reminders
