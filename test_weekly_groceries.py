import sqlite3
import tempfile

from pathlib import Path
from unittest.mock import patch

import app as dashboard


with tempfile.TemporaryDirectory() as directory:

    test_db = Path(directory) / "test.db"

    with sqlite3.connect("dashboard.db") as source:
        with sqlite3.connect(test_db) as target:
            source.backup(target)

    def connect():
        conn = sqlite3.connect(test_db)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    with connect() as conn:

        conn.execute("DELETE FROM grocery_contributions")
        conn.execute("DELETE FROM meal_ingredients")
        conn.execute("DELETE FROM meals")
        conn.execute("DELETE FROM list_items")

        test_meals = [
            ("2026-12-13", "Tacos", "1 lb"),
            ("2026-12-14", "Burgers", "2 lbs"),
            ("2026-12-20", "Outside Week", "5 lbs")
        ]

        for day, title, quantity in test_meals:

            cursor = conn.execute("""
                INSERT INTO meals (meal_date, title)
                VALUES (?, ?)
            """, (day, title))

            conn.execute("""
                INSERT INTO meal_ingredients
                (meal_id, name, quantity)
                VALUES (?, 'Ground beef', ?)
            """, (cursor.lastrowid, quantity))

    with patch.object(
        dashboard,
        "get_db_connection",
        connect
    ):

        client = dashboard.app.test_client()

        url = "/api/meals/weekly-groceries"

        response = client.post(
            url,
            json={"start": "2026-12-13"}
        )

        assert response.status_code == 200
        result = response.json

        assert result["meal_count"] == 2
        print("PASS 1: Correct week selected")

        assert result["added"] == 2
        print("PASS 2: Multiple meals transferred")

        assert result["merged"] == 1
        print("PASS 3: Matching ingredients consolidated")

        with connect() as conn:

            total = conn.execute("""
                SELECT SUM(amount)
                FROM grocery_contributions
            """).fetchone()[0]

            assert total == 48
            print("PASS 4: Correct combined quantity")

            count = conn.execute("""
                SELECT COUNT(*)
                FROM list_items
                WHERE list_type = 'grocery'
            """).fetchone()[0]

            assert count == 1
            print("PASS 5: Single consolidated grocery entry")

        response = client.post(
            url,
            json={"start": "2026-12-13"}
        )

        assert response.json["added"] == 0
        assert response.json["skipped"] == 2
        print("PASS 6: Duplicate prevention")

        response = client.post(
            url,
            json={"start": "2027-01-10"}
        )

        assert response.status_code == 200
        assert response.json["added"] == 0
        assert response.json["meal_count"] == 0
        print("PASS 7: Empty week handled")

        response = client.post(
            url,
            json={"start": "invalid"}
        )

        assert response.status_code == 400
        print("PASS 8: Invalid dates rejected")

        with connect() as conn:

            conn.execute("""
                UPDATE list_items
                SET completed = 1
                WHERE list_type = 'grocery'
            """)

        response = client.post(
            url,
            json={"start": "2026-12-13"}
        )

        assert response.status_code == 200
        assert response.json["added"] == 0

        with connect() as conn:

            row = conn.execute("""
                SELECT completed
                FROM list_items
                WHERE list_type = 'grocery'
            """).fetchone()

            assert row["completed"] == 1

            print("PASS 9: Purchased groceries protected")

            assert conn.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0] == "ok"

            assert not conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            print("PASS 10: Database integrity preserved")

print("\nALL 10 WEEKLY GROCERY TESTS PASSED")
print("Temporary database removed")
print("Original family database untouched")
