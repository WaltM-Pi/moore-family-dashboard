import sqlite3
import tempfile

from pathlib import Path
from contextlib import closing

import app as dashboard

from calendar_engine import migrate_calendar


with tempfile.TemporaryDirectory() as directory:

    database = Path(directory) / "test.db"

    def connect():

        conn = sqlite3.connect(database)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")

        return conn

    dashboard.get_db_connection = connect

    # Simulate an older database without milestone_year.

    with closing(connect()) as conn:

        conn.execute("""
            CREATE TABLE events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                title TEXT NOT NULL,
                time TEXT,
                category TEXT NOT NULL,
                recurrence TEXT NOT NULL DEFAULT 'none'
            )
        """)

        legacy_id = conn.execute("""
            INSERT INTO events
                (date, title, category, recurrence)
            VALUES (
                '2027-06-15',
                'Existing Birthday',
                'Birthday',
                'yearly'
            )
        """).lastrowid

        conn.commit()

        migrate_calendar(conn)
        migrate_calendar(conn)

        assert conn.execute("""
            SELECT milestone_year
            FROM events WHERE id = ?
        """, (legacy_id,)).fetchone()[0] is None

    print("PASS 1: Existing database migrated safely")

    client = dashboard.app.test_client()

    def create(title, category, year=None,
               day="2027-06-15", **extra):

        data = {
            "date": day,
            "title": title,
            "category": category,
            "milestone_year": year
        }

        data.update(extra)

        return client.post("/api/events", json=data)

    def occurrence(event_id, day):

        response = client.get(
            f"/api/events?start={day}&end={day}"
        )

        assert response.status_code == 200

        return next(
            item for item in response.get_json()
            if item["id"] == event_id
        )

    response = create(
        "Test Birthday", "Birthday", 2000
    )

    assert response.status_code == 201

    birthday_id = response.get_json()["id"]

    item = occurrence(birthday_id, "2027-06-15")

    assert item["milestone_age"] == 27
    assert item["display_title"] == (
        "Test Birthday (27 years old)"
    )

    print("PASS 2: Birthday age calculated")

    assert occurrence(
        birthday_id, "2028-06-15"
    )["milestone_age"] == 28

    print("PASS 3: Age increases each year")

    response = create(
        "Test Anniversary", "Anniversary", 2022
    )

    assert response.status_code == 201

    anniversary_id = response.get_json()["id"]

    assert occurrence(
        anniversary_id, "2027-06-15"
    )["display_title"] == "Test Anniversary (5 years)"

    print("PASS 4: Anniversary milestone calculated")

    assert occurrence(
        anniversary_id, "2028-06-15"
    )["milestone_age"] == 6

    print("PASS 5: Anniversary increases each year")

    item = occurrence(legacy_id, "2028-06-15")

    assert item["display_title"] == "Existing Birthday"
    assert item["milestone_age"] is None

    print("PASS 6: Birthdays without birth years still work")

    response = create("Optional Birthday", "Birthday")

    assert response.status_code == 201

    print("PASS 7: Starting year remains optional")

    for invalid in [2028, -1, 0, True, "2000", 2000.5]:

        assert create(
            "Invalid Birthday", "Birthday", invalid
        ).status_code == 400

    print("PASS 8: Invalid starting years rejected")

    assert create(
        "Work Event", "Work", 2000
    ).status_code == 400

    assert create(
        "Weekly Birthday", "Birthday", 2000,
        recurrence="weekly"
    ).status_code == 400

    print("PASS 9: Unrelated event types protected")

    response = create(
        "Leap Birthday", "Birthday", 2000,
        day="2028-02-29"
    )

    assert response.status_code == 201

    leap_id = response.get_json()["id"]

    assert occurrence(
        leap_id, "2029-02-28"
    )["milestone_age"] == 29

    print("PASS 10: Leap-year recurrence works")

    response = client.delete(
        f"/api/events/{birthday_id}"
        "?occurrence=2028-06-15"
    )

    assert response.status_code == 200

    items = client.get(
        "/api/events?start=2028-06-15&end=2028-06-15"
    ).get_json()

    assert not any(
        item["id"] == birthday_id for item in items
    )

    assert occurrence(
        birthday_id, "2029-06-15"
    )["milestone_age"] == 29

    print("PASS 11: Single-occurrence deletion preserved")

    with closing(connect()) as conn:

        title = conn.execute("""
            SELECT title FROM events WHERE id = ?
        """, (birthday_id,)).fetchone()[0]

        assert title == "Test Birthday"

        assert conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] == "ok"

        assert not conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    print("PASS 12: Original titles and database integrity")

    print("\nALL 12 CALENDAR MILESTONE TESTS PASSED")
    print("ORIGINAL DATABASE UNCHANGED")
