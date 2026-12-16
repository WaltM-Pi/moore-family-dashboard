import sqlite3
import tempfile
import unittest

from pathlib import Path
from datetime import timedelta
from contextlib import closing
from unittest.mock import patch

from eva_actions import household_date, validate_action
from eva_execution import execute_batch
from eva_recipe_actions import (
    bind_recipe_proposals,
    execute_recipe_schedule
)


class EvaRecipeActionTests(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.path = Path(
            self.directory.name
        ) / "test.db"

        self.today = household_date()

        self.target = (
            self.today + timedelta(days=1)
        ).isoformat()

        self.recipe = {
            "id": 1,
            "title": "Turkey Tacos",
            "servings": 4,
            "ingredients": [
                {
                    "name": "Ground turkey",
                    "quantity": 1,
                    "unit": "lb"
                }
            ],
            "prep_time": 10,
            "cook_time": 20,
            "steps": ["Cook turkey and assemble tacos."],
            "notes": ""
        }

        with closing(self.connect()) as db:

            db.executescript("""
                CREATE TABLE recipes (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL
                );

                CREATE TABLE meals (
                    id INTEGER PRIMARY KEY,
                    meal_date TEXT UNIQUE,
                    title TEXT
                );

                CREATE TABLE meal_ingredients (
                    id INTEGER PRIMARY KEY,
                    meal_id INTEGER,
                    name TEXT,
                    quantity TEXT
                );

                CREATE TABLE list_items (
                    id INTEGER PRIMARY KEY,
                    list_type TEXT,
                    title TEXT,
                    completed INTEGER
                );

                INSERT INTO recipes VALUES (1, 'Turkey Tacos');
            """)

            db.commit()

        self.loader = patch(
            "eva_recipe_actions.load_recipe",
            side_effect=lambda conn, recipe_id: (
                self.recipe if recipe_id == 1 else None
            )
        )

        self.loader.start()
        self.addCleanup(self.loader.stop)

    def connect(self):

        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row

        return db

    def action(self, **changes):

        return validate_action({
            "kind": "recipe_schedule",
            "title": "Turkey Tacos",
            "date": self.target,
            "quantity": 6,
            "generate_groceries": False,
            **changes
        }, self.today)

    def bind(self, actions=None):

        return bind_recipe_proposals(
            [self.action()] if actions is None else actions,
            self.connect
        )

    def execute(self, action):

        with closing(self.connect()) as db:

            with db:

                db.execute("BEGIN IMMEDIATE")

                return execute_batch(
                    db,
                    "recipe-test-execution-001",
                    [action]
                )

    def test_valid_recipe_action(self):

        result = self.action()

        self.assertEqual(
            result["payload"]["servings"], 6
        )

    def test_invalid_servings(self):

        with self.assertRaises(ValueError):

            self.action(quantity=0)

    def test_past_date_rejected(self):

        with self.assertRaises(ValueError):

            self.action(
                date=(
                    self.today - timedelta(days=1)
                ).isoformat()
            )

    def test_recipe_resolved(self):

        result = self.bind()[0]["payload"]

        self.assertEqual(result["recipe_id"], 1)

        self.assertEqual(
            len(result["recipe_fingerprint"]), 64
        )

    def test_unknown_recipe_rejected(self):

        with self.assertRaises(LookupError):

            self.bind([
                self.action(title="Unknown dinner")
            ])

    def test_existing_dinner_protected(self):

        with closing(self.connect()) as db:

            db.execute(
                "INSERT INTO meals (meal_date, title) "
                "VALUES (?, ?)",
                (self.target, "Existing dinner")
            )

            db.commit()

        with self.assertRaises(ValueError):

            self.bind()

    def test_duplicate_dinner_date_rejected(self):

        with self.assertRaises(ValueError):

            self.bind([
                self.action(), self.action()
            ])

    def test_changed_recipe_rejected(self):

        action = self.bind()[0]

        self.recipe["servings"] = 8

        with self.assertRaises(ValueError):

            self.execute(action)

    def test_unresolved_recipe_rejected(self):

        with self.assertRaises(ValueError):

            self.execute(self.action())

    @patch("grocery_lifecycle.reconcile_meal_contributions")
    def test_scaled_recipe_execution(self, reconcile):

        action = self.bind()[0]

        result = self.execute(action)

        self.assertEqual(result["saved_count"], 1)

        with closing(self.connect()) as db:

            meal = db.execute("""
                SELECT title, meal_date FROM meals
            """).fetchone()

            ingredient = db.execute("""
                SELECT quantity FROM meal_ingredients
            """).fetchone()

        self.assertEqual(
            meal["title"], "Turkey Tacos"
        )

        self.assertEqual(
            meal["meal_date"], self.target
        )

        self.assertEqual(
            ingredient["quantity"], "3/2 lb"
        )

        reconcile.assert_called_once()

        repeated = self.execute(action)

        self.assertTrue(repeated["replayed"])


if __name__ == "__main__":
    unittest.main()
