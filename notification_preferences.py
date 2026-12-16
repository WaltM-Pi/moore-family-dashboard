import re
from zoneinfo import ZoneInfo

TIMEZONE = ZoneInfo("America/New_York")

DEFAULTS = {
    "milestones": True,
    "calendar": True,
    "waste": True,
    "chores": True,
    "daily_briefing": False,
    "dinner": False,
    "quiet_enabled": True,
    "quiet_start": "22:00",
    "quiet_end": "07:00",
    "briefing_time": "08:00",
    "dinner_time": "16:00"
}

BOOLEAN_FIELDS = (
    "milestones",
    "calendar",
    "waste",
    "chores",
    "daily_briefing",
    "dinner",
    "quiet_enabled"
)

TIME_FIELDS = (
    "quiet_start",
    "quiet_end",
    "briefing_time",
    "dinner_time"
)

FIELDS = BOOLEAN_FIELDS + TIME_FIELDS


def initialize_preferences(db):

    db.execute("""
        CREATE TABLE IF NOT EXISTS notification_preferences (
            device_id INTEGER PRIMARY KEY,
            milestones INTEGER NOT NULL DEFAULT 1,
            calendar INTEGER NOT NULL DEFAULT 1,
            waste INTEGER NOT NULL DEFAULT 1,
            chores INTEGER NOT NULL DEFAULT 1,
            daily_briefing INTEGER NOT NULL DEFAULT 0,
            dinner INTEGER NOT NULL DEFAULT 0,
            quiet_enabled INTEGER NOT NULL DEFAULT 1,
            quiet_start TEXT NOT NULL DEFAULT '22:00',
            quiet_end TEXT NOT NULL DEFAULT '07:00',
            briefing_time TEXT NOT NULL DEFAULT '08:00',
            dinner_time TEXT NOT NULL DEFAULT '16:00',
            FOREIGN KEY(device_id)
                REFERENCES subscriptions(id)
                ON DELETE CASCADE
        )
    """)

    # Remove preferences belonging to expired subscriptions.

    db.execute("""
        DELETE FROM notification_preferences
        WHERE device_id NOT IN (
            SELECT id FROM subscriptions
        )
    """)


def validate_preferences(data):

    if not isinstance(data, dict):
        raise ValueError("Invalid notification preferences")

    unknown = set(data) - set(FIELDS)

    if unknown:
        raise ValueError("Unknown notification preference")

    values = {**DEFAULTS, **data}

    for key in BOOLEAN_FIELDS:

        if type(values[key]) is not bool:
            raise ValueError(f"Invalid preference: {key}")

    for key in TIME_FIELDS:

        value = values[key]

        if (
            not isinstance(value, str)
            or not re.fullmatch(
                r"(?:[01]\d|2[0-3]):[0-5]\d",
                value
            )
        ):
            raise ValueError(f"Invalid time: {key}")

    if (
        values["quiet_enabled"]
        and values["quiet_start"] == values["quiet_end"]
    ):
        raise ValueError(
            "Quiet hours must have different start and end times"
        )

    return values


def get_preferences(db, device_id):

    initialize_preferences(db)

    device = db.execute("""
        SELECT id
        FROM subscriptions
        WHERE id = ?
          AND enabled = 1
    """, (device_id,)).fetchone()

    if device is None:
        raise LookupError("Device not registered")

    row = db.execute("""
        SELECT *
        FROM notification_preferences
        WHERE device_id = ?
    """, (device_id,)).fetchone()

    if row is None:
        return dict(DEFAULTS)

    values = dict(row)

    return {
        key: (
            bool(values[key])
            if key in BOOLEAN_FIELDS
            else values[key]
        )
        for key in FIELDS
    }


def save_preferences(db, device_id, data):

    current = get_preferences(db, device_id)

    if not isinstance(data, dict):
        raise ValueError("Invalid notification preferences")

    values = validate_preferences({
        **current,
        **data
    })

    columns = ", ".join(FIELDS)

    placeholders = ", ".join(
        "?" for _ in FIELDS
    )

    updates = ", ".join(
        f"{key} = excluded.{key}"
        for key in FIELDS
    )

    db.execute(f"""
        INSERT INTO notification_preferences (
            device_id, {columns}
        )
        VALUES (?, {placeholders})
        ON CONFLICT(device_id)
        DO UPDATE SET {updates}
    """, (
        device_id,
        *(values[key] for key in FIELDS)
    ))

    return values


def in_quiet_hours(now, preferences):

    if not preferences["quiet_enabled"]:
        return False

    now = now.astimezone(TIMEZONE)

    current = now.strftime("%H:%M")

    start = preferences["quiet_start"]
    end = preferences["quiet_end"]

    if start == end:
        return False

    if start < end:
        return start <= current < end

    # Overnight quiet hours, such as 22:00 to 07:00.

    return current >= start or current < end


def notification_allowed(
    category, preferences, now
):

    if category not in (
        "milestones",
        "calendar",
        "waste",
        "chores",
        "daily_briefing",
        "dinner"
    ):
        return False

    if not preferences.get(category, False):
        return False

    return not in_quiet_hours(
        now, preferences
    )
