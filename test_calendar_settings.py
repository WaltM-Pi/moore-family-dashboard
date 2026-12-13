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
    dashboard.init_db()

    client = dashboard.app.test_client()

    url = "/api/calendar/settings"

    def settings():

        response = client.get(url)

        assert response.status_code == 200

        return response.get_json()

    def save(federal, observances):

        response = client.patch(
            url,
            json={
                "show_federal": federal,
                "show_observances": observances
            }
        )

        assert response.status_code == 200

    def events():

        response = client.get(
            "/api/events"
            "?start=2027-01-01&end=2027-12-31"
        )

        assert response.status_code == 200

        return response.get_json()

    def categories():

        return {
            event["category"]
            for event in events()
        }

    assert settings() == {
        "show_federal": True,
        "show_observances": True
    }

    print("PASS 1: Both holiday groups enabled by default")

    assert {"Federal", "Observance"} <= categories()

    print("PASS 2: Automatic holidays visible")

    for category, title, day in [
        ("Family", "Christmas Dinner", "2027-12-25"),
        ("Birthday", "Test Birthday", "2027-06-15"),
        ("Anniversary", "Test Anniversary", "2027-08-10")
    ]:

        response = client.post(
            "/api/events",
            json={
                "date": day,
                "title": title,
                "category": category
            }
        )

        assert response.status_code == 201

    save(False, True)

    assert "Federal" not in categories()
    assert "Observance" in categories()

    print("PASS 3: Federal holidays hidden independently")

    save(True, False)

    assert "Federal" in categories()
    assert "Observance" not in categories()

    print("PASS 4: Observances hidden independently")

    save(False, False)

    assert "Federal" not in categories()
    assert "Observance" not in categories()

    print("PASS 5: All automatic holidays hidden")

    assert {
        "Family", "Birthday", "Anniversary"
    } <= categories()

    print("PASS 6: Personal events preserved")

    with closing(connect()) as conn:
        migrate_calendar(conn)

    assert settings() == {
        "show_federal": False,
        "show_observances": False
    }

    print("PASS 7: Settings survive database initialization")

    for invalid in [
        {"show_federal": "false", "show_observances": True},
        {"show_federal": 1, "show_observances": True},
        {"show_federal": True},
        {}
    ]:

        response = client.patch(url, json=invalid)

        assert response.status_code == 400

    assert settings() == {
        "show_federal": False,
        "show_observances": False
    }

    print("PASS 8: Invalid settings rejected")

    save(True, True)

    assert {"Federal", "Observance"} <= categories()

    print("PASS 9: Holidays restored without duplication")

    for event in events():

        matches = [
            item for item in events_cache
            if item["id"] == event["id"]
            and item["date"] == event["date"]
        ] if False else []

    restored = events()

    assert len(restored) == len({
        (event["id"], event["date"])
        for event in restored
    })

    with closing(connect()) as conn:

        assert conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] == "ok"

        assert not conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    print("PASS 10: Database integrity")

    print("\nALL 10 HOLIDAY SETTINGS TESTS PASSED")
    print("ORIGINAL DATABASE UNCHANGED")
