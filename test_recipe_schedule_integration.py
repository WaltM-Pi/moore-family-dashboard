# ========================================
# MOORE FAMILY HUB - SCHEDULING INTEGRATION
# ========================================

import sqlite3
import tempfile
import unittest

from pathlib import Path
from contextlib import closing
from unittest.mock import patch

from flask import Flask

from recipe_api import create_recipe_blueprint
from recipe_database import initialize_recipe_database

from smart_grocery import transfer_smart_ingredients


class RecipeScheduleIntegrationTests(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.addCleanup(self.directory.cleanup)

        self.root = Path(self.directory.name)

        self.database = self.root / "test.db"

        live_database = Path("dashboard.db").resolve()

        # Read schema only. Never copy family records.

        with closing(sqlite3.connect(
            live_database.as_uri() + "?mode=ro",
            uri=True
        )) as source:

            tables = source.execute("""
                SELECT sql
                FROM sqlite_master
                WHERE type = 'table'
                AND name NOT LIKE 'sqlite_%'
                AND sql IS NOT NULL
            """).fetchall()

        with closing(self.connect()) as conn:

            with conn:

                for table in tables:

                    conn.execute(table[0])

                initialize_recipe_database(conn)

        # Keep catalog loading isolated from the live database.

        catalog_patch = patch(
            "ingredients.load_database_catalog",
            return_value=0
        )

        catalog_patch.start()

        self.addCleanup(catalog_patch.stop)

        catalog_data = patch(
            "ingredients.INGREDIENT_CATALOG",
            {
                "ground turkey": {
                    "aliases": [],
                    "package_oz": 16,
                    "package_type": "package"
                }
            }
        )

        catalog_data.start()

        self.addCleanup(catalog_data.stop)

        app = Flask(__name__)

        app.config["TESTING"] = True

        app.register_blueprint(
            create_recipe_blueprint(
                self.connect,
                self.root / "images"
            )
        )

        self.client = app.test_client()

        response = self.client.post(
            "/api/recipes",
            json={
                "title": "Integration Test Tacos",
                "category": "Dinner",
                "servings": 4,
                "ingredients": [
                    {
                        "name": "Ground turkey",
                        "quantity": 1,
                        "unit": "lb"
                    },
                    {
                        "name": "Tortillas",
                        "quantity": 8,
                        "unit": "each"
                    }
                ],
                "steps": [
                    "Cook the turkey."
                ]
            }
        )

        self.assertEqual(response.status_code, 201)

        self.recipe_id = response.get_json()["id"]

        self.endpoint = (
            f"/api/recipes/{self.recipe_id}"
        )

    def connect(self):

        conn = sqlite3.connect(self.database)

        conn.row_factory = sqlite3.Row

        conn.execute("PRAGMA foreign_keys = ON")

        return conn

    def schedule(
        self,
        meal_date="2030-01-01",
        servings=6
    ):

        return self.client.post(
            self.endpoint + "/schedule",
            json={
                "meal_date": meal_date,
                "servings": servings
            }
        )

    def count(self, table):

        with closing(self.connect()) as conn:

            return conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

    def test_schedule_api_success(self):

        response = self.schedule()

        self.assertEqual(response.status_code, 201)

        self.assertEqual(self.count("meals"), 1)

        self.assertEqual(
            self.count("meal_ingredients"), 2
        )

    def test_scaled_quantities_saved(self):

        self.schedule()

        with closing(self.connect()) as conn:

            rows = conn.execute("""
                SELECT quantity
                FROM meal_ingredients
                ORDER BY id
            """).fetchall()

        self.assertEqual(
            [row["quantity"] for row in rows],
            ["3/2 lb", "12 each"]
        )

    def test_original_recipe_preserved(self):

        before = self.client.get(
            self.endpoint
        ).get_json()

        self.schedule(servings=12)

        after = self.client.get(
            self.endpoint
        ).get_json()

        self.assertEqual(before, after)

    def test_conflict_response(self):

        self.schedule()

        response = self.schedule(servings=10)

        self.assertEqual(response.status_code, 409)

        self.assertEqual(
            response.get_json()["code"],
            "meal_conflict"
        )

        self.assertEqual(self.count("meals"), 1)

    def test_invalid_date(self):

        response = self.schedule(
            meal_date="2030-02-30"
        )

        self.assertEqual(response.status_code, 400)

        self.assertEqual(self.count("meals"), 0)

    def test_invalid_servings(self):

        response = self.schedule(servings=0)

        self.assertEqual(response.status_code, 400)

    def test_missing_recipe(self):

        response = self.client.post(
            "/api/recipes/999/schedule",
            json={
                "meal_date": "2030-01-01",
                "servings": 4
            }
        )

        self.assertEqual(response.status_code, 404)

    def test_no_automatic_grocery_generation(self):

        response = self.schedule()

        self.assertEqual(response.status_code, 201)

        self.assertEqual(
            self.count("grocery_contributions"), 0
        )

        self.assertEqual(self.count("list_items"), 0)

    def test_existing_grocery_engine_compatible(self):

        response = self.schedule()

        self.assertEqual(response.status_code, 201)

        meal_id = response.get_json()["id"]

        with closing(self.connect()) as conn:

            with conn:

                selected = [
                    row["id"]
                    for row in conn.execute("""
                        SELECT id
                        FROM meal_ingredients
                        WHERE meal_id = ?
                    """, (meal_id,))
                ]

                result = transfer_smart_ingredients(
                    conn,
                    meal_id,
                    selected
                )

                self.assertEqual(result["added"], 2)

                turkey = conn.execute("""
                    SELECT amount, unit
                    FROM grocery_contributions
                    WHERE meal_id = ?
                    AND canonical_name = 'ground turkey'
                """, (meal_id,)).fetchone()

                self.assertIsNotNone(turkey)

                self.assertAlmostEqual(
                    turkey["amount"], 24
                )

                self.assertEqual(turkey["unit"], "oz")

    def test_duplicate_grocery_transfer_prevented(self):

        response = self.schedule()

        meal_id = response.get_json()["id"]

        with closing(self.connect()) as conn:

            with conn:

                selected = [
                    row["id"]
                    for row in conn.execute("""
                        SELECT id
                        FROM meal_ingredients
                        WHERE meal_id = ?
                    """, (meal_id,))
                ]

                transfer_smart_ingredients(
                    conn,
                    meal_id,
                    selected
                )

                result = transfer_smart_ingredients(
                    conn,
                    meal_id,
                    selected
                )

                self.assertEqual(result["added"], 0)

                self.assertEqual(result["skipped"], 2)

        self.assertEqual(
            self.count("grocery_contributions"), 2
        )

    def test_independent_scheduled_meals(self):

        first = self.schedule(
            "2030-01-01", 4
        )

        second = self.schedule(
            "2030-01-02", 8
        )

        self.assertEqual(first.status_code, 201)

        self.assertEqual(second.status_code, 201)

        self.assertEqual(self.count("meals"), 2)

        with closing(self.connect()) as conn:

            rows = conn.execute("""
                SELECT quantity
                FROM meal_ingredients
                WHERE name = 'Ground turkey'
                ORDER BY meal_id
            """).fetchall()

        self.assertEqual(
            [row["quantity"] for row in rows],
            ["1 lb", "2 lb"]
        )

    def test_api_transaction_rollback(self):

        with patch(
            "grocery_lifecycle.reconcile_meal_contributions",
            side_effect=RuntimeError(
                "Simulated integration failure"
            )
        ):

            with self.assertRaises(RuntimeError):

                self.schedule()

        self.assertEqual(self.count("meals"), 0)

        self.assertEqual(
            self.count("meal_ingredients"), 0
        )

        self.assertEqual(
            self.count("grocery_contributions"), 0
        )



    def schedule_with_groceries(
        self,
        meal_date="2030-01-01",
        servings=6,
        generate=True
    ):

        return self.client.post(
            self.endpoint + "/schedule",
            json={
                "meal_date": meal_date,
                "servings": servings,
                "generate_groceries": generate
            }
        )

    def test_automatic_grocery_generation(self):

        response = self.schedule_with_groceries()

        self.assertEqual(response.status_code, 201)

        data = response.get_json()

        self.assertTrue(data["groceries_generated"])

        self.assertEqual(
            data["grocery_result"]["added"], 2
        )

        self.assertEqual(
            self.count("grocery_contributions"), 2
        )

    def test_automatic_scaled_quantities(self):

        response = self.schedule_with_groceries(
            servings=8
        )

        self.assertEqual(response.status_code, 201)

        with closing(self.connect()) as conn:

            turkey = conn.execute("""
                SELECT amount, unit
                FROM grocery_contributions
                WHERE canonical_name = 'ground turkey'
            """).fetchone()

        self.assertAlmostEqual(turkey["amount"], 32)

        self.assertEqual(turkey["unit"], "oz")

    def test_automatic_groceries_disabled(self):

        response = self.schedule_with_groceries(
            generate=False
        )

        self.assertEqual(response.status_code, 201)

        self.assertFalse(
            response.get_json()["groceries_generated"]
        )

        self.assertEqual(
            self.count("grocery_contributions"), 0
        )

    def test_invalid_grocery_option(self):

        for value in ["yes", 1, None, []]:

            with self.subTest(value=value):

                response = self.schedule_with_groceries(
                    generate=value
                )

                self.assertEqual(
                    response.status_code, 400
                )

        self.assertEqual(self.count("meals"), 0)

    def test_automatic_duplicate_scheduling(self):

        first = self.schedule_with_groceries()

        second = self.schedule_with_groceries()

        self.assertEqual(first.status_code, 201)

        self.assertEqual(second.status_code, 409)

        self.assertEqual(self.count("meals"), 1)

        self.assertEqual(
            self.count("grocery_contributions"), 2
        )

    def test_automatic_grocery_consolidation(self):

        first = self.schedule_with_groceries(
            meal_date="2030-01-01",
            servings=4
        )

        second = self.schedule_with_groceries(
            meal_date="2030-01-02",
            servings=8
        )

        self.assertEqual(first.status_code, 201)

        self.assertEqual(second.status_code, 201)

        with closing(self.connect()) as conn:

            turkey = conn.execute("""
                SELECT SUM(amount) AS total,
                       COUNT(DISTINCT grocery_id) AS items
                FROM grocery_contributions
                WHERE canonical_name = 'ground turkey'
            """).fetchone()

        self.assertAlmostEqual(turkey["total"], 48)

        self.assertEqual(turkey["items"], 1)

    def test_manual_transfer_after_automatic(self):

        response = self.schedule_with_groceries()

        self.assertEqual(response.status_code, 201)

        meal_id = response.get_json()["id"]

        with closing(self.connect()) as conn:

            with conn:

                selected = [
                    row["id"]
                    for row in conn.execute("""
                        SELECT id
                        FROM meal_ingredients
                        WHERE meal_id = ?
                    """, (meal_id,))
                ]

                result = transfer_smart_ingredients(
                    conn,
                    meal_id,
                    selected
                )

        self.assertEqual(result["added"], 0)

        self.assertEqual(result["skipped"], 2)

        self.assertEqual(
            self.count("grocery_contributions"), 2
        )

    def test_automatic_generation_rollback(self):

        original_transfer = transfer_smart_ingredients

        def fail_after_transfer(conn, meal_id, selected):

            original_transfer(
                conn,
                meal_id,
                selected
            )

            raise RuntimeError(
                "Simulated failure after grocery generation"
            )

        with patch(
            "smart_grocery.transfer_smart_ingredients",
            side_effect=fail_after_transfer
        ):

            with self.assertRaises(RuntimeError):

                self.schedule_with_groceries()

        for table in [
            "meals",
            "meal_ingredients",
            "list_items",
            "grocery_contributions"
        ]:

            self.assertEqual(self.count(table), 0)

    def test_automatic_original_recipe_preserved(self):

        before = self.client.get(
            self.endpoint
        ).get_json()

        response = self.schedule_with_groceries(
            servings=12
        )

        self.assertEqual(response.status_code, 201)

        after = self.client.get(
            self.endpoint
        ).get_json()

        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
