import copy
import sqlite3
import tempfile
import unittest

from pathlib import Path
from fractions import Fraction
from contextlib import closing

from flask import Flask

from recipe_database import initialize_recipe_database
from recipe_api import create_recipe_blueprint

from recipe_scaling import (
    scaling_multiplier,
    format_recipe_number,
    scale_ingredient,
    scale_recipe
)


class RecipeScalingTests(unittest.TestCase):

    def setUp(self):

        self.recipe = {
            "id": 1,
            "title": "Turkey Tacos",
            "servings": 4,
            "prep_time": 10,
            "cook_time": 15,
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

    def test_multiplier(self):

        self.assertEqual(
            scaling_multiplier(4, 6),
            Fraction(3, 2)
        )

    def test_double_recipe(self):

        result = scale_recipe(self.recipe, 8)

        self.assertEqual(
            result["ingredients"][0]["quantity"],
            2
        )

        self.assertEqual(
            result["ingredients"][1]["quantity"],
            16
        )

    def test_half_recipe(self):

        result = scale_recipe(self.recipe, 2)

        self.assertEqual(
            result["ingredients"][0]["quantity"],
            0.5
        )

    def test_same_servings(self):

        result = scale_recipe(self.recipe, 4)

        self.assertEqual(result["multiplier"], 1)

    def test_fractional_scaling(self):

        result = scale_recipe(self.recipe, 6)

        self.assertEqual(
            result["ingredients"][2]["quantity"],
            0.75
        )

        self.assertEqual(
            result["ingredients"][2]["display_quantity"],
            "¾ tsp"
        )

    def test_mixed_fraction(self):

        self.assertEqual(
            format_recipe_number(Fraction(9, 4)),
            "2¼"
        )

    def test_uncommon_fraction(self):

        self.assertEqual(
            format_recipe_number(Fraction(1, 6)),
            "1/6"
        )

    def test_exact_quantity(self):

        result = scale_ingredient(
            {
                "name": "Flour",
                "quantity": 1,
                "unit": "cup"
            },
            Fraction(1, 3)
        )

        self.assertEqual(
            result["exact_quantity"],
            "1/3"
        )

    def test_optional_quantity(self):

        result = scale_recipe(self.recipe, 10)

        salt = result["ingredients"][3]

        self.assertIsNone(salt["quantity"])

        self.assertEqual(
            salt["display_quantity"],
            "to taste"
        )

    def test_original_recipe_unchanged(self):

        before = copy.deepcopy(self.recipe)

        scale_recipe(self.recipe, 12)

        self.assertEqual(self.recipe, before)

    def test_cooking_time_unchanged(self):

        result = scale_recipe(self.recipe, 12)

        self.assertEqual(result["cook_time"], 15)

    def test_zero_servings_rejected(self):

        with self.assertRaises(ValueError):
            scale_recipe(self.recipe, 0)

    def test_negative_servings_rejected(self):

        with self.assertRaises(ValueError):
            scale_recipe(self.recipe, -2)

    def test_excessive_servings_rejected(self):

        with self.assertRaises(ValueError):
            scale_recipe(self.recipe, 101)

    def test_fractional_servings_rejected(self):

        with self.assertRaises(ValueError):
            scale_recipe(self.recipe, 2.5)

    def test_boolean_servings_rejected(self):

        with self.assertRaises(ValueError):
            scale_recipe(self.recipe, True)

    def test_unknown_unit_preserved(self):

        result = scale_ingredient(
            {
                "name": "Salt",
                "quantity": 1,
                "unit": "pinch"
            },
            Fraction(2)
        )

        self.assertEqual(result["quantity"], 2)

        self.assertEqual(result["unit"], "pinch")

        self.assertFalse(result["recognized_unit"])

    def test_recognized_unit(self):

        result = scale_recipe(self.recipe, 6)

        self.assertTrue(
            result["ingredients"][0]["recognized_unit"]
        )

    def test_very_small_quantity_not_zero(self):

        result = scale_ingredient(
            {
                "name": "Spice",
                "quantity": 0.000001,
                "unit": "tsp"
            },
            Fraction(1, 100)
        )

        self.assertGreater(result["quantity"], 0)

        self.assertNotEqual(
            result["display_quantity"],
            "0 tsp"
        )


class RecipeScalingAPITests(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.addCleanup(self.directory.cleanup)

        self.root = Path(self.directory.name)

        self.database = self.root / "test.db"

        with closing(self.connect()) as conn:

            with conn:

                initialize_recipe_database(conn)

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
                "title": "Turkey Tacos",
                "servings": 4,
                "ingredients": [
                    {
                        "name": "Ground turkey",
                        "quantity": 1,
                        "unit": "lb"
                    }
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

    def test_scale_endpoint(self):

        response = self.client.get(
            self.endpoint + "/scale?servings=6"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertEqual(data["servings"], 6)

        self.assertEqual(data["original_servings"], 4)

        self.assertEqual(
            data["ingredients"][0]["quantity"],
            1.5
        )

    def test_original_database_preserved(self):

        before = self.client.get(
            self.endpoint
        ).get_json()

        self.client.get(
            self.endpoint + "/scale?servings=10"
        )

        after = self.client.get(
            self.endpoint
        ).get_json()

        self.assertEqual(before, after)

    def test_invalid_servings(self):

        for value in [
            "0",
            "-1",
            "101",
            "abc",
            "2.5",
            ""
        ]:

            with self.subTest(value=value):

                response = self.client.get(
                    self.endpoint + "/scale?servings=" + value
                )

                self.assertEqual(response.status_code, 400)

    def test_missing_servings(self):

        response = self.client.get(
            self.endpoint + "/scale"
        )

        self.assertEqual(response.status_code, 400)

    def test_missing_recipe(self):

        response = self.client.get(
            "/api/recipes/999/scale?servings=4"
        )

        self.assertEqual(response.status_code, 404)

    def test_no_cache_header(self):

        response = self.client.get(
            self.endpoint + "/scale?servings=6"
        )

        self.assertIn(
            "no-store",
            response.headers["Cache-Control"]
        )


if __name__ == "__main__":
    unittest.main()
