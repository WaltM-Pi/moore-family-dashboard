import sqlite3
import tempfile
import unittest

from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch

from eva_context import household_context
from eva_household import household_reply


class EvaHouseholdTests(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.path = (
            Path(self.directory.name) / "test.db"
        )

        db = self.connect()

        db.executescript("""
            CREATE TABLE meals (
                meal_date TEXT,
                title TEXT
            );

            CREATE TABLE list_items (
                id INTEGER PRIMARY KEY,
                list_type TEXT,
                title TEXT,
                completed INTEGER
            );

            CREATE TABLE recipes (
                title TEXT,
                category TEXT,
                servings INTEGER,
                prep_time INTEGER,
                cook_time INTEGER,
                favorite INTEGER,
                updated_at TEXT
            );

            CREATE TABLE household_chore_templates (
                id INTEGER PRIMARY KEY,
                enabled INTEGER
            );

            CREATE TABLE household_chore_occurrences (
                id INTEGER PRIMARY KEY,
                template_id INTEGER,
                title TEXT,
                category TEXT,
                assigned_to TEXT,
                estimated_minutes INTEGER,
                reminder_time TEXT,
                due_date TEXT,
                rescheduled_date TEXT,
                status TEXT
            );

            INSERT INTO meals VALUES
                ('2027-01-04', 'Broccoli cheddar soup');

            INSERT INTO list_items VALUES
                (1, 'todo', 'Call landlord', 0),
                (2, 'todo', 'Finished task', 1),
                (3, 'grocery', 'Milk', 0),
                (4, 'grocery', 'Bread', 1);

            INSERT INTO recipes VALUES
                ('Lasagna', 'Dinner', 4, 20, 45, 1, '2027-01-04');

            INSERT INTO household_chore_templates
                VALUES (1, 1);

            INSERT INTO household_chore_occurrences
                VALUES (
                    1, 1, 'Vacuum bedrooms', 'Cleaning',
                    'Either', 15, NULL, '2027-01-04',
                    NULL, 'pending'
                );

            INSERT INTO household_chore_occurrences
                VALUES (
                    2, 1, 'Finished chore', 'Cleaning',
                    'Either', 10, NULL, '2027-01-04',
                    NULL, 'completed'
                );

            INSERT INTO household_chore_occurrences
                VALUES (
                    3, 1, 'Deferred chore', 'Cleaning',
                    'Either', 20, NULL, '2027-01-04',
                    '2027-01-06', 'pending'
                );
        """)

        db.commit()
        db.close()

        self.now = datetime(
            2027, 1, 4, 10, 0,
            tzinfo=ZoneInfo("America/New_York")
        )

        self.calendar = patch(
            "eva_context.expand_calendar",
            return_value=[
                {
                    "title": "Family dinner",
                    "date": "2027-01-04",
                    "time": "18:00",
                    "category": "Family",
                    "read_only": False
                }
            ]
        )

        self.calendar.start()

    def connect(self):

        db = sqlite3.connect(self.path)

        db.row_factory = sqlite3.Row

        return db

    def tearDown(self):

        self.calendar.stop()

        self.directory.cleanup()

    def context(self):

        return household_context(
            self.connect, self.now
        )

    def reply(self, message):

        context = self.context()

        with patch(
            "eva_household.household_context",
            return_value=context
        ):

            return household_reply(
                message, self.connect
            )

    def test_timezone_and_date(self):

        context = self.context()

        self.assertEqual(
            context["today"], "2027-01-04"
        )

        self.assertEqual(
            context["weekday"], "Monday"
        )

    def test_tonights_dinner(self):

        self.assertEqual(
            self.context()["tonight"],
            "Broccoli cheddar soup"
        )

    def test_completed_tasks_excluded(self):

        items = self.context()["outstanding_tasks"]

        self.assertEqual(
            items, [{"title": "Call landlord"}]
        )

    def test_purchased_groceries_excluded(self):

        self.assertEqual(
            self.context()["groceries"],
            [{"title": "Milk"}]
        )

    def test_completed_and_deferred_chores_excluded(self):

        context = self.context()

        self.assertEqual(
            len(context["chores"]), 1
        )

        self.assertEqual(
            context["estimated_chore_minutes"], 15
        )

    def test_saved_recipes_available(self):

        self.assertEqual(
            self.context()["saved_recipes"][0]["title"],
            "Lasagna"
        )

    def test_local_briefing(self):

        result = self.reply(
            "Hey EVA, give me a daily briefing"
        )

        self.assertEqual(
            result["source"], "local"
        )

        self.assertIn(
            "Broccoli cheddar soup",
            result["reply"]
        )

        self.assertIn(
            "15 minutes",
            result["reply"]
        )

    def test_unrecognized_message_falls_through(self):

        self.assertIsNone(
            self.reply("Tell me a joke")
        )


if __name__ == "__main__":
    unittest.main()
