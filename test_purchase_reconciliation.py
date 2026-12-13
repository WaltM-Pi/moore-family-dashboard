import sqlite3
import tempfile

from pathlib import Path
from contextlib import closing

import app as dashboard

from grocery_cleanup import clear_groceries
from grocery_ledger import init_purchase_ledger
from smart_grocery import transfer_smart_ingredients


with tempfile.TemporaryDirectory() as directory:

    database = Path(directory) / "test.db"

    def connect():
        conn = sqlite3.connect(database)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    with closing(sqlite3.connect(
        "file:dashboard.db?mode=ro", uri=True
    )) as source:
        with closing(connect()) as target:
            source.backup(target)

    dashboard.get_db_connection = connect

    with closing(connect()) as conn:

        clear_groceries(conn, "all")
        init_purchase_ledger(conn)

        for table in [
            "grocery_purchase_ledger",
            "grocery_purchase_history",
            "grocery_contributions",
            "meal_ingredients",
            "meals"
        ]:
            conn.execute(f"DELETE FROM {table}")

        conn.commit()

    client = dashboard.app.test_client()

    def request(method, url, data=None):

        response = client.open(
            url, method=method, json=data
        )

        assert response.status_code < 300, (
            response.status_code,
            response.get_data(as_text=True)
        )

        return response.get_json()

    def save_meal(day, quantity, garlic=False):

        ingredients = [
            {
                "name": "Ground Beef",
                "quantity": quantity
            }
        ]

        if garlic:
            ingredients.append({
                "name": "Garlic",
                "quantity": "2 cloves"
            })

        return request(
            "PUT",
            f"/api/meals/{day}",
            {
                "title": "Reconciliation Test",
                "ingredients": ingredients
            }
        )["id"]

    def outstanding():

        with closing(connect()) as conn:

            return conn.execute("""
                SELECT COALESCE(SUM(c.amount), 0)
                FROM grocery_contributions c
                JOIN list_items l
                    ON l.id = c.grocery_id
                WHERE l.completed = 0
                AND c.canonical_name = 'ground beef'
            """).fetchone()[0]

    def purchased():

        with closing(connect()) as conn:

            return conn.execute("""
                SELECT COALESCE(SUM(amount), 0)
                FROM grocery_purchase_ledger
            """).fetchone()[0]

    def transfer_beef(meal_id):

        with closing(connect()) as conn:

            ingredient = conn.execute("""
                SELECT id FROM meal_ingredients
                WHERE meal_id = ?
                AND name = 'Ground Beef'
            """, (meal_id,)).fetchone()[0]

            transfer_smart_ingredients(
                conn, meal_id, [ingredient]
            )

            conn.commit()

    def grocery_items():

        return request("GET", "/api/lists/grocery")

    def check_item(item_id, completed):

        request(
            "PATCH",
            f"/api/lists/grocery/{item_id}",
            {"completed": completed}
        )

    a = save_meal("2032-01-01", "3 lbs", True)
    b = save_meal("2032-01-02", "1 lb")

    assert not grocery_items()

    print("PASS 1: New meals do not auto-transfer")

    transfer_beef(a)
    transfer_beef(b)

    assert outstanding() == 64

    items = grocery_items()
    assert len(items) == 1

    original_id = items[0]["id"]

    print("PASS 2: Four pounds consolidated")

    check_item(original_id, True)

    assert purchased() == 64
    assert outstanding() == 0

    print("PASS 3: Actual checkbox records purchase")

    save_meal("2032-01-01", "5 lbs", True)

    assert outstanding() == 32, outstanding()
    assert purchased() == 64

    print("PASS 4: Recipe increase adds only 2 lbs")

    assert not any(
        "garlic" in item["title"].casefold()
        for item in grocery_items()
    )

    print("PASS 5: Unselected garlic stays unselected")

    save_meal("2032-01-01", "5 lbs", True)

    assert outstanding() == 32

    print("PASS 6: Repeated save cannot duplicate")

    save_meal("2032-01-01", "2 lbs", True)

    assert outstanding() == 0
    assert purchased() == 64

    print("PASS 7: Decrease removes unnecessary groceries")

    save_meal("2032-01-01", "5 lbs", True)

    assert outstanding() == 32

    check_item(original_id, False)

    assert purchased() == 0
    assert outstanding() == 96, outstanding()

    print("PASS 8: Reversal restores current 6 lb requirement")

    for item in grocery_items():

        if not item["completed"]:
            check_item(item["id"], True)

    assert purchased() == 96
    assert outstanding() == 0

    request(
        "POST",
        "/api/groceries/clear",
        {"mode": "completed"}
    )

    assert purchased() == 96
    assert not grocery_items()

    print("PASS 9: Cleanup preserves all purchases")

    save_meal("2032-01-01", "6 lbs", True)

    assert outstanding() == 16

    print("PASS 10: Archived credit remains available")

    request("DELETE", "/api/meals/2032-01-01")

    assert purchased() == 96
    assert outstanding() == 0

    print("PASS 11: Meal deletion preserves purchases")

    with closing(connect()) as conn:

        assert conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] == "ok"

        assert not conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    print("PASS 12: Database integrity")

    print("\nALL 12 RECONCILIATION TESTS PASSED")
    print("ORIGINAL DATABASE UNCHANGED")
