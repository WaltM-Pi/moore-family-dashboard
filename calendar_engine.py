import calendar
from datetime import date, timedelta
from functools import lru_cache

import holidays
from dateutil.easter import easter


def migrate_calendar(conn):

    columns = {
        row[1] for row in conn.execute(
            "PRAGMA table_info(events)"
        )
    }

    if "recurrence" not in columns:
        conn.execute("""
            ALTER TABLE events
            ADD COLUMN recurrence TEXT
            NOT NULL DEFAULT 'none'
        """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS event_exceptions (
            event_id INTEGER NOT NULL,
            occurrence_date TEXT NOT NULL,
            PRIMARY KEY (event_id, occurrence_date),
            FOREIGN KEY (event_id)
                REFERENCES events(id) ON DELETE CASCADE
        )
    """)

    conn.commit()


def nth_weekday(year, month, weekday, occurrence):

    first = date(year, month, 1)

    offset = (weekday - first.weekday()) % 7

    return first + timedelta(
        days=offset + 7 * (occurrence - 1)
    )


@lru_cache(maxsize=32)
def holiday_events(year):

    results = []

    federal = holidays.US(
        years=[year - 1, year, year + 1],
        observed=True
    )

    for day, name in federal.items():

        if day.year != year:
            continue

        results.append({
            "id": f"holiday-{day}-{name}",
            "date": day.isoformat(),
            "title": name,
            "time": "",
            "category": "Federal",
            "recurrence": "automatic",
            "read_only": True
        })

    observances = [
        (date(year, 2, 14), "Valentine's Day"),
        (date(year, 3, 17), "St. Patrick's Day"),
        (date(year, 4, 1), "April Fools' Day"),
        (easter(year), "Easter"),
        (nth_weekday(year, 5, 6, 2), "Mother's Day"),
        (date(year, 6, 14), "Flag Day"),
        (nth_weekday(year, 6, 6, 3), "Father's Day"),
        (date(year, 9, 11), "Patriot Day"),
        (date(year, 10, 31), "Halloween"),
        (date(year, 12, 24), "Christmas Eve"),
        (date(year, 12, 31), "New Year's Eve")
    ]

    for day, name in observances:

        results.append({
            "id": f"observance-{day}-{name}",
            "date": day.isoformat(),
            "title": name,
            "time": "",
            "category": "Observance",
            "recurrence": "automatic",
            "read_only": True
        })

    return results


def event_occurs(event, day):

    original = date.fromisoformat(event["date"])

    if day < original:
        return False

    recurrence = event["recurrence"]

    if recurrence == "yearly":

        last_day = calendar.monthrange(
            day.year, original.month
        )[1]

        return (
            day.month == original.month
            and day.day == min(original.day, last_day)
        )

    if recurrence == "monthly":

        last_day = calendar.monthrange(
            day.year, day.month
        )[1]

        return day.day == min(original.day, last_day)

    if recurrence == "weekly":
        return (day - original).days % 7 == 0

    return day == original


def expand_calendar(conn, start, end):

    rows = conn.execute("""
        SELECT * FROM events
        WHERE date <= ?
    """, (end.isoformat(),)).fetchall()

    exceptions = {
        (row[0], row[1])
        for row in conn.execute("""
            SELECT event_id, occurrence_date
            FROM event_exceptions
        """)
    }

    results = []

    for row in rows:

        event = dict(row)
        day = start

        while day <= end:

            if event_occurs(event, day):

                if (event["id"], day.isoformat()) not in exceptions:

                    occurrence = dict(event)
                    occurrence["original_date"] = event["date"]
                    occurrence["date"] = day.isoformat()
                    occurrence["read_only"] = False

                    results.append(occurrence)

            day += timedelta(days=1)

    for year in range(start.year, end.year + 1):

        for holiday in holiday_events(year):

            if start.isoformat() <= holiday["date"] <= end.isoformat():
                results.append(holiday)

    return sorted(
        results,
        key=lambda event: (
            event["date"],
            event["time"] or "",
            event["title"]
        )
    )
