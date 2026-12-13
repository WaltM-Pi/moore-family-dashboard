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



    def replacement_request(
        self,
        token=None,
        servings=8,
        generate=True
    ):

        return self.client.post(
            self.endpoint + "/schedule",
            json={
                "meal_date": "2030-01-01",
                "servings": servings,
                "generate_groceries": generate,
                "replacement_token": token
            }
        )

    def prepare_replacement(self):

        first = self.replacement_request(servings=4)

        self.assertEqual(first.status_code, 201)

        conflict = self.replacement_request()

        self.assertEqual(conflict.status_code, 409)

        return (
            first.get_json()["id"],
            conflict.get_json()["replacement_token"]
        )

    def test_replacement_requires_confirmation(self):

        self.replacement_request(servings=4)

        response = self.replacement_request()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.count("meals"), 1)

    def test_replacement_token_returned(self):

        meal_id, token = self.prepare_replacement()

        self.assertEqual(len(token), 64)

    def test_replacement_preserves_meal_id(self):

        meal_id, token = self.prepare_replacement()

        response = self.replacement_request(token)

        self.assertEqual(response.status_code, 200)

        self.assertTrue(response.get_json()["replaced"])

        self.assertEqual(
            response.get_json()["id"], meal_id
        )

        self.assertEqual(self.count("meals"), 1)

    def test_replacement_updates_quantities(self):

        meal_id, token = self.prepare_replacement()

        response = self.replacement_request(token)

        self.assertEqual(response.status_code, 200)

        with closing(self.connect()) as conn:

            turkey = conn.execute("""
                SELECT quantity
                FROM meal_ingredients
                WHERE meal_id = ?
                AND name = 'Ground turkey'
            """, (meal_id,)).fetchone()

        self.assertEqual(turkey["quantity"], "2 lb")

    def test_replacement_invalid_token(self):

        self.prepare_replacement()

        response = self.replacement_request("invalid")

        self.assertEqual(response.status_code, 400)

    def test_replacement_stale_title(self):

        meal_id, token = self.prepare_replacement()

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("""
                    UPDATE meals
                    SET title = 'Changed by another device'
                    WHERE id = ?
                """, (meal_id,))

        response = self.replacement_request(token)

        self.assertEqual(response.status_code, 409)

        self.assertEqual(
            response.get_json()["code"], "stale_meal"
        )

    def test_replacement_stale_ingredients(self):

        meal_id, token = self.prepare_replacement()

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("""
                    UPDATE meal_ingredients
                    SET quantity = '5 lb'
                    WHERE meal_id = ?
                    AND name = 'Ground turkey'
                """, (meal_id,))

        response = self.replacement_request(token)

        self.assertEqual(response.status_code, 409)

        self.assertEqual(
            response.get_json()["code"], "stale_meal"
        )

    def test_replacement_replayed_token_rejected(self):

        meal_id, token = self.prepare_replacement()

        first = self.replacement_request(token)

        self.assertEqual(first.status_code, 200)

        replay = self.replacement_request(token)

        self.assertEqual(replay.status_code, 409)

    def test_replacement_pending_quantities_reconciled(self):

        meal_id, token = self.prepare_replacement()

        response = self.replacement_request(token)

        self.assertEqual(response.status_code, 200)

        with closing(self.connect()) as conn:

            turkey = conn.execute("""
                SELECT SUM(amount) AS total
                FROM grocery_contributions
                WHERE meal_id = ?
                AND canonical_name = 'ground turkey'
            """, (meal_id,)).fetchone()

        self.assertAlmostEqual(turkey["total"], 32)

        self.assertEqual(
            self.count("grocery_contributions"), 2
        )

    def test_replacement_preserves_purchase_credit(self):

        meal_id, token = self.prepare_replacement()

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("""
                    UPDATE list_items
                    SET completed = 1
                    WHERE id IN (
                        SELECT grocery_id
                        FROM grocery_contributions
                        WHERE meal_id = ?
                        AND canonical_name = 'ground turkey'
                    )
                """, (meal_id,))

        response = self.replacement_request(token)

        self.assertEqual(response.status_code, 200)

        with closing(self.connect()) as conn:

            rows = conn.execute("""
                SELECT l.completed, SUM(c.amount) AS total
                FROM grocery_contributions c
                JOIN list_items l
                    ON l.id = c.grocery_id
                WHERE c.meal_id = ?
                AND c.canonical_name = 'ground turkey'
                GROUP BY l.completed
            """, (meal_id,)).fetchall()

        totals = {
            row["completed"]: row["total"]
            for row in rows
        }

        self.assertAlmostEqual(totals[1], 16)
        self.assertAlmostEqual(totals[0], 16)

    def test_replacement_transaction_rollback(self):

        meal_id, token = self.prepare_replacement()

        with closing(self.connect()) as conn:

            before = [
                tuple(row)
                for row in conn.execute("""
                    SELECT id, name, quantity
                    FROM meal_ingredients
                    WHERE meal_id = ?
                    ORDER BY id
                """, (meal_id,))
            ]

        with patch(
            "grocery_lifecycle.reconcile_meal_contributions",
            side_effect=RuntimeError("Simulated failure")
        ):

            with self.assertRaises(RuntimeError):

                self.replacement_request(token)

        with closing(self.connect()) as conn:

            after = [
                tuple(row)
                for row in conn.execute("""
                    SELECT id, name, quantity
                    FROM meal_ingredients
                    WHERE meal_id = ?
                    ORDER BY id
                """, (meal_id,))
            ]

        self.assertEqual(before, after)

    def test_replacement_preserves_original_recipe(self):

        meal_id, token = self.prepare_replacement()

        before = self.client.get(
            self.endpoint
        ).get_json()

        response = self.replacement_request(token)

        self.assertEqual(response.status_code, 200)

        after = self.client.get(
            self.endpoint
        ).get_json()

        self.assertEqual(before, after)



    def create_replacement_recipe(self):

        response = self.client.post(
            "/api/recipes",
            json={
                "title": "Turkey Chili",
                "category": "Dinner",
                "servings": 4,
                "ingredients": [
                    {
                        "name": "Ground turkey",
                        "quantity": 2,
                        "unit": "lb"
                    },
                    {
                        "name": "Kidney beans",
                        "quantity": 2,
                        "unit": "can"
                    }
                ],
                "steps": ["Cook the chili."]
            }
        )

        self.assertEqual(response.status_code, 201)

        return response.get_json()["id"]

    def replace_with_chili(self, token, generate=True):

        recipe_id = self.create_replacement_recipe()

        return self.client.post(
            f"/api/recipes/{recipe_id}/schedule",
            json={
                "meal_date": "2030-01-01",
                "servings": 4,
                "generate_groceries": generate,
                "replacement_token": token
            }
        )

    def pending_amount(self, meal_id, name):

        with closing(self.connect()) as conn:

            return conn.execute("""
                SELECT COALESCE(SUM(c.amount), 0)
                FROM grocery_contributions c
                JOIN list_items l
                    ON l.id = c.grocery_id
                WHERE c.meal_id = ?
                AND c.canonical_name = ?
                AND l.completed = 0
            """, (meal_id, name)).fetchone()[0]

    def test_replacement_different_recipe(self):

        meal_id, token = self.prepare_replacement()

        response = self.replace_with_chili(token)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["id"], meal_id)
        self.assertEqual(
            response.get_json()["title"], "Turkey Chili"
        )

        self.assertEqual(
            self.pending_amount(meal_id, "tortillas"), 0
        )

        self.assertAlmostEqual(
            self.pending_amount(meal_id, "ground turkey"),
            32
        )

        with closing(self.connect()) as conn:

            names = {
                row["name"]
                for row in conn.execute("""
                    SELECT name FROM meal_ingredients
                    WHERE meal_id = ?
                """, (meal_id,))
            }

        self.assertEqual(
            names, {"Ground turkey", "Kidney beans"}
        )

    def test_replacement_preserves_other_meals(self):

        meal_id, token = self.prepare_replacement()

        second = self.schedule_with_groceries(
            meal_date="2030-01-02",
            servings=4
        )

        self.assertEqual(second.status_code, 201)

        second_id = second.get_json()["id"]

        response = self.replace_with_chili(token)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            self.pending_amount(second_id, "tortillas"),
            8
        )

        self.assertEqual(
            self.pending_amount(second_id, "ground turkey"),
            16
        )

        self.assertEqual(self.count("meals"), 2)

    def test_replacement_archived_purchase(self):

        meal_id, token = self.prepare_replacement()

        with closing(self.connect()) as conn:

            with conn:

                contribution = conn.execute("""
                    SELECT *
                    FROM grocery_contributions
                    WHERE meal_id = ?
                    AND canonical_name = 'ground turkey'
                """, (meal_id,)).fetchone()

                conn.execute("""
                    INSERT INTO grocery_purchase_ledger (
                        contribution_id,
                        grocery_id,
                        meal_id,
                        ingredient_key,
                        canonical_name,
                        amount,
                        unit,
                        original_quantity,
                        archived
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                """, (
                    contribution["id"],
                    contribution["grocery_id"],
                    meal_id,
                    contribution["ingredient_key"],
                    contribution["canonical_name"],
                    contribution["amount"],
                    contribution["unit"],
                    contribution["original_quantity"]
                ))

                conn.execute("""
                    DELETE FROM grocery_contributions
                    WHERE id = ?
                """, (contribution["id"],))

                conn.execute("""
                    DELETE FROM list_items
                    WHERE id = ?
                """, (contribution["grocery_id"],))

        response = self.replace_with_chili(token)

        self.assertEqual(response.status_code, 200)

        self.assertAlmostEqual(
            self.pending_amount(meal_id, "ground turkey"),
            16
        )

        self.assertEqual(
            self.count("grocery_purchase_ledger"), 1
        )

    def test_replacement_without_auto_generation(self):

        meal_id, token = self.prepare_replacement()

        response = self.replace_with_chili(
            token, generate=False
        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            response.get_json()["groceries_generated"]
        )

        self.assertAlmostEqual(
            self.pending_amount(meal_id, "ground turkey"),
            32
        )

        self.assertEqual(
            self.pending_amount(meal_id, "tortillas"), 0
        )

        with closing(self.connect()) as conn:

            rows = conn.execute("""
                SELECT canonical_name
                FROM grocery_contributions
                WHERE meal_id = ?
            """, (meal_id,)).fetchall()

        self.assertEqual(
            {row["canonical_name"] for row in rows},
            {"ground turkey"}
        )

    def test_replacement_deleted_meal_rejected(self):

        meal_id, token = self.prepare_replacement()

        with closing(self.connect()) as conn:

            with conn:

                from grocery_lifecycle import (
                    remove_meal_contributions
                )

                remove_meal_contributions(conn, meal_id)

                conn.execute("""
                    DELETE FROM meals WHERE id = ?
                """, (meal_id,))

        response = self.replacement_request(token)

        self.assertEqual(response.status_code, 409)

        self.assertEqual(
            response.get_json()["code"], "stale_meal"
        )

        self.assertEqual(self.count("meals"), 0)

    def test_replacement_manual_grocery_preserved(self):

        meal_id, token = self.prepare_replacement()

        with closing(self.connect()) as conn:

            with conn:

                manual_id = conn.execute("""
                    INSERT INTO list_items (
                        list_type, title, completed
                    )
                    VALUES ('grocery', 'Paper towels', 0)
                """).lastrowid

        response = self.replace_with_chili(token)

        self.assertEqual(response.status_code, 200)

        with closing(self.connect()) as conn:

            item = conn.execute("""
                SELECT title, completed
                FROM list_items
                WHERE id = ?
            """, (manual_id,)).fetchone()

        self.assertIsNotNone(item)
        self.assertEqual(item["title"], "Paper towels")
        self.assertEqual(item["completed"], 0)


if __name__ == "__main__":
    unittest.main()
