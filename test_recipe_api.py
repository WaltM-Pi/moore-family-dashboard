import sqlite3
import tempfile
import unittest

from pathlib import Path
from contextlib import closing

from flask import Flask

from recipe_database import initialize_recipe_database
from recipe_api import create_recipe_blueprint


class RecipeAPITests(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.addCleanup(self.directory.cleanup)

        self.database = (
            Path(self.directory.name) / "recipes.db"
        )

        with closing(self.connect()) as conn:

            with conn:
                initialize_recipe_database(conn)

        app = Flask(__name__)
        app.config["TESTING"] = True

        app.register_blueprint(
            create_recipe_blueprint(self.connect)
        )

        self.client = app.test_client()

        self.recipe = {
            "title": "Turkey Tacos",
            "category": "Dinner",
            "servings": 4,
            "prep_time": 10,
            "cook_time": 15,
            "notes": "Family favorite",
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
                "Cook the ground turkey.",
                "Warm the tortillas."
            ]
        }

    def connect(self):

        conn = sqlite3.connect(self.database)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")

        return conn

    def create(self):

        response = self.client.post(
            "/api/recipes",
            json=self.recipe
        )

        self.assertEqual(response.status_code, 201)

        return response.get_json()

    def test_empty_recipe_book(self):

        result = self.client.get("/api/recipes")

        self.assertEqual(result.get_json(), [])

    def test_create_recipe(self):

        recipe = self.create()

        self.assertEqual(recipe["title"], "Turkey Tacos")
        self.assertEqual(recipe["servings"], 4)

    def test_ingredient_persistence(self):

        recipe = self.create()

        self.assertEqual(len(recipe["ingredients"]), 2)
        self.assertEqual(recipe["ingredients"][0]["unit"], "lb")

    def test_instruction_order(self):

        recipe = self.create()

        self.assertEqual(
            recipe["steps"],
            self.recipe["steps"]
        )

    def test_list_recipes(self):

        self.create()

        rows = self.client.get("/api/recipes").get_json()

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ingredient_count"], 2)

    def test_get_recipe(self):

        recipe = self.create()

        response = self.client.get(
            f"/api/recipes/{recipe['id']}"
        )

        self.assertEqual(response.status_code, 200)

    def test_update_recipe(self):

        recipe = self.create()

        self.recipe["title"] = "Family Taco Night"
        self.recipe["servings"] = 6
        self.recipe["ingredients"] = [
            {
                "name": "Ground turkey",
                "quantity": 2,
                "unit": "lb"
            }
        ]

        response = self.client.put(
            f"/api/recipes/{recipe['id']}",
            json=self.recipe
        )

        self.assertEqual(response.status_code, 200)

        result = response.get_json()

        self.assertEqual(result["servings"], 6)
        self.assertEqual(len(result["ingredients"]), 1)

    def test_favorite_recipe(self):

        recipe = self.create()

        response = self.client.patch(
            f"/api/recipes/{recipe['id']}/favorite",
            json={"favorite": True}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["favorite"], 1)

    def test_remove_favorite(self):

        recipe = self.create()

        endpoint = f"/api/recipes/{recipe['id']}/favorite"

        self.client.patch(endpoint, json={"favorite": True})

        result = self.client.patch(
            endpoint,
            json={"favorite": False}
        )

        self.assertEqual(result.get_json()["favorite"], 0)

    def test_delete_recipe_and_children(self):

        recipe = self.create()

        response = self.client.delete(
            f"/api/recipes/{recipe['id']}"
        )

        self.assertEqual(response.status_code, 200)

        with closing(self.connect()) as conn:

            for table in [
                "recipes",
                "recipe_ingredients",
                "recipe_steps"
            ]:

                count = conn.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]

                self.assertEqual(count, 0)

    def test_missing_recipe(self):

        response = self.client.get("/api/recipes/999")

        self.assertEqual(response.status_code, 404)

    def test_invalid_title(self):

        self.recipe["title"] = ""

        response = self.client.post(
            "/api/recipes", json=self.recipe
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_servings(self):

        self.recipe["servings"] = 0

        response = self.client.post(
            "/api/recipes", json=self.recipe
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_quantity(self):

        self.recipe["ingredients"][0]["quantity"] = -1

        response = self.client.post(
            "/api/recipes", json=self.recipe
        )

        self.assertEqual(response.status_code, 400)

    def test_optional_quantity(self):

        self.recipe["ingredients"].append({
            "name": "Salt",
            "quantity": None,
            "unit": "to taste"
        })

        recipe = self.create()

        self.assertIsNone(
            recipe["ingredients"][-1]["quantity"]
        )

    def test_invalid_update_preserves_recipe(self):

        recipe = self.create()

        self.recipe["ingredients"][0]["quantity"] = -5

        result = self.client.put(
            f"/api/recipes/{recipe['id']}",
            json=self.recipe
        )

        self.assertEqual(result.status_code, 400)

        saved = self.client.get(
            f"/api/recipes/{recipe['id']}"
        ).get_json()

        self.assertEqual(
            saved["ingredients"][0]["quantity"], 1
        )

    def test_database_initialization_is_repeatable(self):

        self.create()

        with closing(self.connect()) as conn:

            with conn:
                initialize_recipe_database(conn)

        recipes = self.client.get("/api/recipes").get_json()

        self.assertEqual(len(recipes), 1)


if __name__ == "__main__":
    unittest.main()
