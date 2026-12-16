import calendar
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

TIMEZONE = ZoneInfo("America/New_York")


def household_today():
    return datetime.now(TIMEZONE).date()


def initialize_chores(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS household_chore_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seed_key TEXT UNIQUE,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            frequency TEXT NOT NULL
                CHECK(frequency IN (
                    'daily', 'weekly', 'monthly', 'quarterly'
                )),
            weekday INTEGER NOT NULL DEFAULT 0
                CHECK(weekday BETWEEN 0 AND 6),
            month_day INTEGER NOT NULL DEFAULT 1
                CHECK(month_day BETWEEN 1 AND 31),
            quarter_month INTEGER NOT NULL DEFAULT 1
                CHECK(quarter_month BETWEEN 1 AND 3),
            assigned_to TEXT NOT NULL DEFAULT 'Either'
                CHECK(assigned_to IN (
                    'Walter', 'Lily', 'Either'
                )),
            estimated_minutes INTEGER NOT NULL DEFAULT 10
                CHECK(estimated_minutes BETWEEN 1 AND 480),
            reminder_time TEXT,
            maintenance_check INTEGER NOT NULL DEFAULT 0,
            enabled INTEGER NOT NULL DEFAULT 1,
            start_date TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS household_chore_occurrences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            template_id INTEGER NOT NULL,
            due_date TEXT NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            frequency TEXT NOT NULL,
            assigned_to TEXT NOT NULL,
            estimated_minutes INTEGER NOT NULL,
            reminder_time TEXT,
            maintenance_check INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK(status IN (
                    'pending', 'completed', 'skipped', 'missed'
                )),
            completed_at TEXT,
            completed_by TEXT,
            UNIQUE(template_id, due_date),
            FOREIGN KEY(template_id)
                REFERENCES household_chore_templates(id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS household_chore_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    columns = {
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(household_chore_occurrences)"
        )
    }

    if "rescheduled_date" not in columns:

        conn.execute("""
            ALTER TABLE household_chore_occurrences
            ADD COLUMN rescheduled_date TEXT
        """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_chore_occurrence_date
        ON household_chore_occurrences(due_date, status)
    """)


def scheduled_on(template, day):

    if day < date.fromisoformat(template["start_date"]):
        return False

    frequency = template["frequency"]

    if frequency == "daily":
        return True

    if frequency == "weekly":
        return day.weekday() == template["weekday"]

    last_day = calendar.monthrange(
        day.year, day.month
    )[1]

    target_day = min(
        template["month_day"],
        last_day
    )

    if day.day != target_day:
        return False

    if frequency == "monthly":
        return True

    if frequency == "quarterly":
        return (
            (day.month - 1) % 3 + 1
            == template["quarter_month"]
        )

    return False


def generate_occurrences(conn, today=None):

    initialize_chores(conn)

    today = today or household_today()

    templates = conn.execute("""
        SELECT *
        FROM household_chore_templates
        WHERE enabled = 1
        ORDER BY id
    """).fetchall()

    previous = conn.execute("""
        SELECT value
        FROM household_chore_settings
        WHERE key = 'last_generated'
    """).fetchone()

    start = today

    if previous:
        start = min(
            today,
            date.fromisoformat(previous["value"])
        )

    # Keep catch-up generation bounded after extended downtime.

    start = max(
        start,
        today - timedelta(days=366)
    )

    day = start

    while day <= today:

        for template in templates:

            if not scheduled_on(template, day):
                continue

            due = day.isoformat()

            existing = conn.execute("""
                SELECT id
                FROM household_chore_occurrences
                WHERE template_id = ?
                  AND due_date = ?
            """, (template["id"], due)).fetchone()

            if existing:
                continue

            # Expire the previous unfinished occurrence
            # before creating its replacement.

            conn.execute("""
                UPDATE household_chore_occurrences
                SET status = 'missed'
                WHERE template_id = ?
                  AND due_date < ?
                  AND status = 'pending'
            """, (template["id"], due))

            conn.execute("""
                INSERT INTO household_chore_occurrences (
                    template_id,
                    due_date,
                    title,
                    category,
                    frequency,
                    assigned_to,
                    estimated_minutes,
                    reminder_time,
                    maintenance_check
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                template["id"],
                due,
                template["title"],
                template["category"],
                template["frequency"],
                template["assigned_to"],
                template["estimated_minutes"],
                template["reminder_time"],
                template["maintenance_check"]
            ))

        day += timedelta(days=1)

    conn.execute("""
        UPDATE household_chore_occurrences
        SET status = 'missed'
        WHERE frequency = 'daily'
          AND due_date < ?
          AND status = 'pending'
    """, (today.isoformat(),))

    conn.execute("""
        INSERT INTO household_chore_settings(key, value)
        VALUES ('last_generated', ?)
        ON CONFLICT(key)
        DO UPDATE SET value = excluded.value
    """, (today.isoformat(),))


def get_current_chores(conn, today=None):

    today = today or household_today()

    generate_occurrences(conn, today)

    rows = conn.execute("""
        SELECT *
        FROM household_chore_occurrences
        WHERE COALESCE(rescheduled_date, due_date) <= ?
          AND (
              status = 'pending'
              OR COALESCE(rescheduled_date, due_date) = ?
          )
        ORDER BY
            CASE WHEN status = 'pending'
                THEN 0 ELSE 1 END,
            COALESCE(rescheduled_date, due_date),
            id
    """, (
        today.isoformat(),
        today.isoformat()
    )).fetchall()

    result = []

    for row in rows:

        item = dict(row)

        item["effective_date"] = (
            item["rescheduled_date"] or item["due_date"]
        )

        item["overdue"] = (
            item["status"] == "pending"
            and item["effective_date"] < today.isoformat()
        )

        result.append(item)

    return result


def update_occurrence(
    conn, occurrence_id, status, completed_by=None
):

    if status not in (
        "pending", "completed", "skipped"
    ):
        raise ValueError("Invalid chore status")

    if completed_by not in (
        None, "Walter", "Lily"
    ):
        raise ValueError("Invalid household member")

    generate_occurrences(conn)

    row = conn.execute("""
        SELECT *
        FROM household_chore_occurrences
        WHERE id = ?
    """, (occurrence_id,)).fetchone()

    if row is None:
        raise LookupError("Chore not found")

    effective_date = (
        row["rescheduled_date"] or row["due_date"]
    )

    if effective_date > household_today().isoformat():

        raise ValueError(
            "This chore is scheduled for a future date."
        )

    if row["status"] == "missed":
        raise ValueError(
            "This chore has expired."
        )

    # An older occurrence must not be reopened after
    # the next occurrence of that chore already exists.

    if status == "pending":

        template = conn.execute("""
            SELECT enabled, start_date
            FROM household_chore_templates
            WHERE id = ?
        """, (row["template_id"],)).fetchone()

        if (
            template is None
            or not template["enabled"]
            or row["due_date"] < template["start_date"]
        ):

            raise ValueError(
                "This routine was disabled or rescheduled."
            )

        newer = conn.execute("""
            SELECT 1
            FROM household_chore_occurrences
            WHERE template_id = ?
              AND due_date > ?
        """, (
            row["template_id"],
            row["due_date"]
        )).fetchone()

        if newer:
            raise ValueError(
                "A newer occurrence already exists."
            )

    timestamp = (
        datetime.now(TIMEZONE).isoformat(
            timespec="seconds"
        )
        if status == "completed"
        else None
    )

    if status != row["status"]:

        conn.execute("""
            UPDATE household_chore_occurrences
            SET status = ?,
                completed_at = ?,
                completed_by = ?
            WHERE id = ?
        """, (
            status,
            timestamp,
            completed_by if status == "completed"
                else None,
            occurrence_id
        ))

    return dict(conn.execute("""
        SELECT *
        FROM household_chore_occurrences
        WHERE id = ?
    """, (occurrence_id,)).fetchone())


def get_chore_history(conn, limit=100):

    if type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("Invalid history limit")

    generate_occurrences(conn)

    rows = conn.execute("""
        SELECT *
        FROM household_chore_occurrences
        WHERE status != 'pending'
        ORDER BY due_date DESC, id DESC
        LIMIT ?
    """, (limit,)).fetchall()

    return [dict(row) for row in rows]
