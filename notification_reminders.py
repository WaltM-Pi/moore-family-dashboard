from datetime import (
    datetime, date, time, timedelta, timezone
)

from zoneinfo import ZoneInfo

TIMEZONE = ZoneInfo("America/New_York")


def local_datetime(day, clock):

    return datetime.combine(
        day, time.fromisoformat(clock),
        tzinfo=TIMEZONE
    )


def subtract_minutes(moment, minutes):

    return (
        moment.astimezone(timezone.utc)
        - timedelta(minutes=minutes)
    ).astimezone(TIMEZONE)


def reminder_window(now, starts, expires):

    current = now.astimezone(timezone.utc)

    return (
        starts.astimezone(timezone.utc)
        <= current
        < expires.astimezone(timezone.utc)
    )


def calendar_reminders(events, now):

    now = now.astimezone(TIMEZONE)

    reminders = []

    for event in events:

        if event.get("read_only"):
            continue

        try:

            day = date.fromisoformat(event["date"])

        except (ValueError, KeyError, TypeError):

            continue

        category = event.get("category", "Other")

        name = (
            event.get("display_title")
            or event["title"]
        )

        end_of_day = local_datetime(
            day + timedelta(days=1), "00:00"
        )

        if category in ("Birthday", "Anniversary"):

            if reminder_window(
                now,
                local_datetime(day, "08:00"),
                end_of_day
            ):

                reminders.append({
                    "category": "milestones",
                    "key": (
                        f'{category}:{event["id"]}:{day}'
                    ),
                    "title": f"{category} reminder",
                    "body": name
                })

            continue

        clock = event.get("time")

        if not clock:

            if reminder_window(
                now,
                local_datetime(day, "08:00"),
                end_of_day
            ):

                reminders.append({
                    "category": "calendar",
                    "key": (
                        f'calendar:{event["id"]}:{day}:all-day'
                    ),
                    "title": "Today's calendar",
                    "body": name
                })

            continue

        try:

            starts = local_datetime(day, clock)

        except (ValueError, TypeError):

            continue

        offsets = (
            (1440, 30)
            if category == "Appointment"
            else (30,)
        )

        for offset in offsets:

            scheduled = subtract_minutes(
                starts, offset
            )

            expires = (
                subtract_minutes(starts, 30)
                if offset == 1440
                else starts
            )

            if not reminder_window(
                now, scheduled, expires
            ):
                continue

            formatted = starts.strftime(
                "%I:%M %p"
            ).lstrip("0")

            if offset == 1440:

                body = (
                    f"{name} — scheduled for "
                    f"{day:%b %d} at {formatted}."
                )

            else:

                body = (
                    f"{name} begins at {formatted}."
                )

            reminders.append({
                "category": "calendar",
                "key": (
                    f'calendar:{event["id"]}:{day}:'
                    f'{clock}:{offset}'
                ),
                "title": f"{category} reminder",
                "body": body
            })

    return reminders


def chore_reminders(chores, now):

    now = now.astimezone(TIMEZONE)

    today = now.date()

    reminders = []

    for chore in chores:

        if chore["status"] != "pending":
            continue

        clock = chore.get("reminder_time")

        if not clock:
            continue

        effective_date = (
            chore.get("rescheduled_date")
            or chore["due_date"]
        )

        if effective_date != today.isoformat():
            continue

        try:

            scheduled = local_datetime(
                today, clock
            )

        except (ValueError, TypeError):

            continue

        expires = local_datetime(
            today + timedelta(days=1),
            "00:00"
        )

        if not reminder_window(
            now, scheduled, expires
        ):
            continue

        is_waste = chore["category"] == "Waste"

        body = chore["title"]

        if chore["assigned_to"] != "Either":

            body += (
                f' — assigned to {chore["assigned_to"]}.'
            )

        reminders.append({
            "category": (
                "waste" if is_waste else "chores"
            ),
            "key": (
                f'chore:{chore["id"]}:{effective_date}'
            ),
            "title": (
                "Trash & recycling reminder"
                if is_waste
                else "Household chore reminder"
            ),
            "body": body,
            "occurrence_id": chore["id"],
            "effective_date": effective_date,
            "reminder_time": clock
        })

    return reminders
