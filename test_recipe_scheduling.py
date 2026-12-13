import copy
import sqlite3
import unittest

from recipe_scheduling import (
    schedule_recipe,
    validate_meal_date,
    format_meal_quantity,
    MealConflictError
)

from quantity_engine import parse_quantity


class RecipeSchedulingTests(unittest.TestCase):

    def setUp(self):

        self.conn = sqlite3.connect(":memory:")

        self.addCleanup(self.conn.close)

        self.conn.row_factory = sqlite3.Row

        self.conn.execute(
            "PRAGMA foreign_keys = ON"
        )

        self.conn.executescript("""
            CREATE TABLE meals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal_date TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL
            );

            CREATE TABLE meal_ingredients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                quantity TEXT NOT NULL DEFAULT '',
                FOREIGN KEY(meal_id)
                    REFERENCES meals(id)
                    ON DELETE CASCADE
            );
        """)

        self.recipe = {
            "id": 1,
            "title": "Ground Turkey Tacos",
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
                },
                {
                    "name": "Seasoning",
                    "quantity": 0.5,
                    "unit": "tsp"
                },
                {
                    "name": "Salt",
                    "quantity": None,
                    "unit": "to taste"
                }
            ]
        }

        self.reconciled = []

    def reconcile(self, conn, meal_id):

        self.reconciled.append(meal_id)

    def schedule(
        self,
        meal_date="2026-12-16",
        servings=6
    ):

        with self.conn:

            return schedule_recipe(
                self.conn,
                self.recipe,
                meal_date,
                servings,
                self.reconcile
            )

    def test_schedule_recipe(self):

        result = self.schedule()

        self.assertEqual(
            result["title"],
            "Ground Turkey Tacos"
        )

        self.assertEqual(
            result["ingredient_count"], 4
        )

    def test_meal_persisted(self):

        result = self.schedule()

        meal = self.conn.execute("""
            SELECT * FROM meals
            WHERE id = ?
        """, (result["id"],)).fetchone()

        self.assertEqual(
            meal["meal_date"],
            "2026-12-16"
        )

    def test_scaled_ingredients_persisted(self):

        self.schedule()

        ingredients = self.conn.execute("""
            SELECT name, quantity
            FROM meal_ingredients
            ORDER BY id
        """).fetchall()

        self.assertEqual(
            ingredients[0]["quantity"],
            "3/2 lb"
        )

        self.assertEqual(
            ingredients[1]["quantity"],
            "12 each"
        )

        self.assertEqual(
            ingredients[2]["quantity"],
            "3/4 tsp"
        )

    def test_optional_quantity_preserved(self):

        result = self.schedule()

        self.assertEqual(
            result["ingredients"][3]["quantity"],
            "to taste"
        )

    def test_original_recipe_unchanged(self):

        before = copy.deepcopy(self.recipe)

        self.schedule(servings=12)

        self.assertEqual(
            self.recipe,
            before
        )

    def test_conflicting_meal_rejected(self):

        self.schedule()

        with self.assertRaises(MealConflictError):

            self.schedule()

    def test_existing_meal_preserved(self):

        self.schedule()

        self.recipe["title"] = "Different Dinner"

        with self.assertRaises(MealConflictError):

            self.schedule()

        saved = self.conn.execute("""
            SELECT title FROM meals
        """).fetchone()["title"]

        self.assertEqual(
            saved,
            "Ground Turkey Tacos"
        )

    def test_multiple_dates(self):

        self.schedule("2026-12-16")

        self.schedule("2026-12-17")

        count = self.conn.execute("""
            SELECT COUNT(*) FROM meals
        """).fetchone()[0]

        self.assertEqual(count, 2)

    def test_reconciliation_called(self):

        result = self.schedule()

        self.assertEqual(
            self.reconciled,
            [result["id"]]
        )

    def test_invalid_date(self):

        with self.assertRaises(ValueError):

            self.schedule("2026-02-30")

    def test_invalid_date_format(self):

        with self.assertRaises(ValueError):

            validate_meal_date("12/16/2026")

    def test_invalid_servings(self):

        with self.assertRaises(ValueError):

            self.schedule(servings=0)

    def test_grocery_parser_compatibility(self):

        result = self.schedule()

        amount, unit = parse_quantity(
            result["ingredients"][0]["quantity"]
        )

        self.assertEqual(amount, 24)

        self.assertEqual(unit, "oz")

    def test_exact_fraction_preserved(self):

        value = format_meal_quantity({
            "exact_quantity": "1/3",
            "unit": "cup"
        })

        self.assertEqual(value, "1/3 cup")

    def test_unknown_unit_preserved(self):

        value = format_meal_quantity({
            "exact_quantity": "3/2",
            "unit": "pinch"
        })

        self.assertEqual(value, "3/2 pinch")

    def test_blank_unit_preserved(self):

        value = format_meal_quantity({
            "exact_quantity": "6",
            "unit": ""
        })

        self.assertEqual(value, "6")

    def test_transaction_rollback(self):

        def fail_reconciliation(conn, meal_id):

            raise RuntimeError(
                "Simulated reconciliation failure"
            )

        with self.assertRaises(RuntimeError):

            with self.conn:

                schedule_recipe(
                    self.conn,
                    self.recipe,
                    "2026-12-16",
                    6,
                    fail_reconciliation
                )

        for table in [
            "meals",
            "meal_ingredients"
        ]:

            count = self.conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            self.assertEqual(count, 0)

    def test_duplicate_submission_no_duplicate_meals(self):

        self.schedule()

        with self.assertRaises(MealConflictError):

            self.schedule()

        count = self.conn.execute("""
            SELECT COUNT(*) FROM meals
        """).fetchone()[0]

        self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
