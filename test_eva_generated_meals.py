import sqlite3
import tempfile
import unittest

from contextlib import closing
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from eva_actions import household_date
from eva_generated_meals import (
    validate_generated_recipe,
    validate_generated_action,
    prepare_generated_meals
)

from eva_execution import execute_batch


class EvaGeneratedMealTests(unittest.TestCase):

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
            "title": "Turkey Rice Bowls",
            "servings": 3,
            "prep_time": 10,
            "cook_time": 20,
            "ingredients": [
                {
                    "name": "Ground turkey",
                    "quantity": "1 lb"
                },
                {
                    "name": "Rice",
                    "quantity": "1 cup"
                }
            ],
            "steps": [
                "Cook rice.",
                "Cook turkey to 165 F.",
                "Combine and serve."
            ],
            "notes": "Refrigerate leftovers."
        }

        with closing(self.connect()) as db:

            db.executescript("""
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
            """)

            db.commit()

    def connect(self):

        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row

        return db

    def action(self, **changes):

        return validate_generated_action({
            "title": "Turkey Rice Bowls",
            "date": self.target,
            "quantity": 3,
            "generate_groceries": False,
            **changes
        }, self.today)

    def execute(self, action, key="generated-test-000001"):

        with closing(self.connect()) as db:

            with db:

                db.execute("BEGIN IMMEDIATE")

                return execute_batch(
                    db, key, [action]
                )

    def test_valid_generated_recipe(self):

        recipe = validate_generated_recipe(
            self.recipe, 3
        )

        self.assertEqual(
            len(recipe["ingredients"]), 2
        )

    def test_missing_ingredients_rejected(self):

        with self.assertRaises(ValueError):

            validate_generated_recipe({
                **self.recipe,
                "ingredients": []
            }, 3)

    def test_missing_steps_rejected(self):

        with self.assertRaises(ValueError):

            validate_generated_recipe({
                **self.recipe,
                "steps": []
            }, 3)

    def test_incorrect_servings_rejected(self):

        with self.assertRaises(ValueError):

            validate_generated_recipe(
                self.recipe, 4
            )

    def test_serving_limit(self):

        with self.assertRaises(ValueError):

            self.action(quantity=13)

    def test_invalid_grocery_option(self):

        with self.assertRaises(ValueError):

            self.action(
                generate_groceries="yes"
            )

    @patch("meal_ai.generate_recipe_data")
    def test_prepare_recipe_without_saving(self, generate):

        generate.return_value = self.recipe

        result = prepare_generated_meals(
            [self.action()],
            self.connect
        )

        self.assertIn(
            "recipe", result[0]["payload"]
        )

        with closing(self.connect()) as db:

            count = db.execute(
                "SELECT COUNT(*) FROM meals"
            ).fetchone()[0]

        self.assertEqual(count, 0)

    @patch("meal_ai.generate_recipe_data")
    def test_occupied_date_prevents_generation(self, generate):

        with closing(self.connect()) as db:

            db.execute("""
                INSERT INTO meals (meal_date, title)
                VALUES (?, 'Existing dinner')
            """, (self.target,))

            db.commit()

        with self.assertRaises(ValueError):

            prepare_generated_meals(
                [self.action()],
                self.connect
            )

        generate.assert_not_called()

    @patch("meal_ai.generate_recipe_data")
    def test_weekly_generation_limit(self, generate):

        with self.assertRaises(ValueError):

            prepare_generated_meals(
                [self.action()] * 8,
                self.connect
            )

        generate.assert_not_called()

    def test_incomplete_proposal_rejected(self):

        with self.assertRaises(ValueError):

            self.execute(self.action())

    @patch("grocery_lifecycle.reconcile_meal_contributions")
    def test_save_and_replay(self, reconcile):

        action = self.action(recipe=self.recipe)

        result = self.execute(action)

        self.assertEqual(
            result["saved_count"], 1
        )

        repeated = self.execute(action)

        self.assertTrue(repeated["replayed"])

        with closing(self.connect()) as db:

            count = db.execute(
                "SELECT COUNT(*) FROM meals"
            ).fetchone()[0]

            ingredients = db.execute(
                "SELECT COUNT(*) FROM meal_ingredients"
            ).fetchone()[0]

        self.assertEqual(count, 1)
        self.assertEqual(ingredients, 2)

    @patch("smart_grocery.transfer_smart_ingredients")
    @patch("grocery_lifecycle.reconcile_meal_contributions")
    def test_grocery_transfer(self, reconcile, transfer):

        transfer.return_value = {
            "added": 2,
            "merged": 0,
            "skipped": 0
        }

        result = self.execute(
            self.action(
                recipe=self.recipe,
                generate_groceries=True
            )
        )

        self.assertTrue(
            result["results"][0]["groceries_generated"]
        )

        transfer.assert_called_once()


if __name__ == "__main__":
    unittest.main()
