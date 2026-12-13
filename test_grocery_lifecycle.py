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

    with patch.object(
        dashboard, "get_db_connection", connect
    ):

        client = dashboard.app.test_client()

        def save(day, title, quantity):
            response = client.put(
                f"/api/meals/{day}",
                json={
                    "title": title,
                    "ingredients": [{
                        "name": "Ground Beef",
                        "quantity": quantity
                    }]
                }
            )

            assert response.status_code == 200, response.json
            return response.json["id"]

        def transfer(meal_id):
            with connect() as conn:
                ids = [
                    row["id"] for row in conn.execute(
                        "SELECT id FROM meal_ingredients "
                        "WHERE meal_id = ?",
                        (meal_id,)
                    )
                ]

            response = client.post(
                f"/api/meals/{meal_id}/groceries",
                json={"ingredient_ids": ids}
            )

            assert response.status_code == 200, response.json
            return response.json

        def total():
            with connect() as conn:
                return conn.execute("""
                    SELECT COALESCE(SUM(c.amount), 0)
                    FROM grocery_contributions c
                    JOIN list_items l
                        ON l.id = c.grocery_id
                    WHERE l.completed = 0
                """).fetchone()[0]

        def grocery_id():
            with connect() as conn:
                return conn.execute("""
                    SELECT grocery_id
                    FROM grocery_contributions
                    LIMIT 1
                """).fetchone()[0]

        a = save("2099-01-01", "Test Tacos", "1 lb")
        b = save("2099-01-02", "Test Lasagna", "2 lb")

        transfer(a)
        transfer(b)

        assert total() == 48
        print("PASS 1: Ingredient consolidation")

        transfer(a)
        assert total() == 48
        print("PASS 2: Duplicate prevention")

        save("2099-01-01", "Renamed Tacos", "1 lb")
        assert total() == 48
        print("PASS 3: Meal rename preserves quantities")

        save("2099-01-01", "Renamed Tacos", "3 lb")
        assert total() == 80
        print("PASS 4: Quantity change reconciled")

        response = client.delete(
            "/api/meals/2099-01-02"
        )

        assert response.status_code == 200
        assert total() == 48
        print("PASS 5: Meal deletion adjusts groceries")

        response = client.delete(
            f"/api/lists/grocery/{grocery_id()}"
        )

        assert response.status_code == 200
        assert total() == 0

        transfer(a)
        assert total() == 48
        print("PASS 6: Grocery deletion permits retransfer")

        purchased_id = grocery_id()

        response = client.patch(
            f"/api/lists/grocery/{purchased_id}",
            json={"completed": True}
        )

        assert response.status_code == 200

        with connect() as conn:
            before = conn.execute(
                "SELECT title FROM list_items WHERE id = ?",
                (purchased_id,)
            ).fetchone()["title"]

            conn.execute("""
                INSERT INTO list_items
                (list_type, title, completed)
                VALUES ('grocery', 'Manual test item', 0)
            """)

        response = client.delete(
            "/api/meals/2099-01-01"
        )

        assert response.status_code == 200

        with connect() as conn:
            purchased = conn.execute(
                "SELECT * FROM list_items WHERE id = ?",
                (purchased_id,)
            ).fetchone()

            assert purchased["completed"] == 1
            assert purchased["title"] == before

            print("PASS 7: Purchased groceries protected")

            manual = conn.execute("""
                SELECT id FROM list_items
                WHERE title = 'Manual test item'
            """).fetchone()

            assert manual
            print("PASS 8: Manual groceries protected")

        c = save("2099-01-03", "Test Chili", "1 lb")
        transfer(c)

        response = client.delete(
            "/api/meals/2099-01-03"
        )

        assert response.status_code == 200
        assert total() == 0

        with connect() as conn:
            remaining = conn.execute("""
                SELECT COUNT(*) FROM list_items
                WHERE completed = 0
                AND title != 'Manual test item'
            """).fetchone()[0]

            assert remaining == 0
            print("PASS 9: Empty grocery entries removed")

            assert conn.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0] == "ok"

            assert not conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            print("PASS 10: Database integrity preserved")

print("\nALL 10 LIFECYCLE TESTS PASSED")
print("Temporary test database removed")
print("Original family database untouched")
