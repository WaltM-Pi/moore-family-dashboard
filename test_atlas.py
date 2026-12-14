import sqlite3
import tempfile
import unittest

from pathlib import Path
from datetime import date, timedelta
from contextlib import closing

from flask import Flask
from atlas_engine import respond
from atlas_api import create_atlas_blueprint


class AtlasTests(unittest.TestCase):

    def setUp(self):

        directory = tempfile.TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.database = Path(directory.name) / "atlas.db"

        with closing(self.connect()) as conn:

            with conn:

                conn.executescript("""
                    CREATE TABLE meals (
                        id INTEGER PRIMARY KEY,
                        meal_date TEXT UNIQUE,
                        title TEXT
                    );

                    CREATE TABLE events (
                        id INTEGER PRIMARY KEY,
                        date TEXT,
                        title TEXT,
                        time TEXT
                    );

                    CREATE TABLE list_items (
                        id INTEGER PRIMARY KEY,
                        list_type TEXT,
                        title TEXT,
                        completed INTEGER
                    );
                """)

                today = date.today()

                tomorrow = today + timedelta(days=1)

                conn.executemany(
                    "INSERT INTO meals VALUES (?, ?, ?)",
                    [
                        (1, today.isoformat(), "Tacos"),
                        (2, tomorrow.isoformat(), "Soup")
                    ]
                )

                conn.executemany(
                    "INSERT INTO list_items VALUES (?, ?, ?, ?)",
                    [
                        (1, "grocery", "Milk", 0),
                        (2, "grocery", "Eggs", 1),
                        (3, "todo", "Laundry", 0)
                    ]
                )

                conn.execute(
                    "INSERT INTO events VALUES (?, ?, ?, ?)",
                    (1, today.isoformat(), "Appointment", "10:00")
                )

        app = Flask(__name__)

        app.config["TESTING"] = True

        app.register_blueprint(
            create_atlas_blueprint(self.connect)
        )

        self.client = app.test_client()

    def connect(self):

        conn = sqlite3.connect(self.database)

        conn.row_factory = sqlite3.Row

        return conn

    def ask(self, message):

        return respond(message, self.connect)

    def test_dinner_tonight(self):

        self.assertIn(
            "Tacos",
            self.ask("What's for dinner tonight?")["reply"]
        )

    def test_dinner_tomorrow(self):

        self.assertIn(
            "Soup",
            self.ask("What's for dinner tomorrow?")["reply"]
        )

    def test_grocery_list(self):

        reply = self.ask(
            "What's on my grocery list?"
        )["reply"]

        self.assertIn("Milk", reply)

        self.assertNotIn("Eggs", reply)

    def test_tasks(self):

        self.assertIn(
            "Laundry",
            self.ask("Show my tasks")["reply"]
        )

    def test_calendar_today(self):

        self.assertIn(
            "Appointment",
            self.ask("What's on my calendar today?")["reply"]
        )

    def test_empty_calendar(self):

        self.assertIn(
            "no saved calendar events",
            self.ask("What's on my calendar tomorrow?")["reply"]
        )

    def test_unknown_command(self):

        self.assertEqual(
            self.ask("Tell me a joke")["intent"],
            "unknown"
        )

    def test_zero_ai_requests(self):

        self.assertEqual(
            self.ask("Show my grocery list")["ai_requests"],
            0
        )

    def test_empty_message(self):

        with self.assertRaises(ValueError):

            self.ask("")

    def test_invalid_message(self):

        with self.assertRaises(ValueError):

            self.ask(123)

    def test_message_too_long(self):

        with self.assertRaises(ValueError):

            self.ask("x" * 1001)

    def test_api_success(self):

        response = self.client.post(
            "/api/atlas/chat",
            json={"message": "Show my tasks"}
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "Laundry",
            response.get_json()["reply"]
        )

    def test_api_invalid_request(self):

        response = self.client.post(
            "/api/atlas/chat",
            json=[]
        )

        self.assertEqual(response.status_code, 400)

    def test_api_empty_message(self):

        response = self.client.post(
            "/api/atlas/chat",
            json={"message": ""}
        )

        self.assertEqual(response.status_code, 400)

    def test_api_no_cache(self):

        response = self.client.post(
            "/api/atlas/chat",
            json={"message": "Show my tasks"}
        )

        self.assertEqual(
            response.headers["Cache-Control"],
            "no-store"
        )


if __name__ == "__main__":

    unittest.main()
