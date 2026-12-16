import sqlite3
import unittest

from datetime import date, timedelta
from unittest.mock import patch

from eva_execution import (
    execute_batch,
    normalize_proposals
)


class EvaExecutionTests(unittest.TestCase):

    def setUp(self):

        self.db = sqlite3.connect(":memory:")

        self.db.row_factory = sqlite3.Row

        self.db.executescript("""
            CREATE TABLE list_items (
                id INTEGER PRIMARY KEY,
                list_type TEXT,
                title TEXT,
                completed INTEGER
            );

            CREATE TABLE events (
                id INTEGER PRIMARY KEY,
                date TEXT,
                title TEXT,
                time TEXT,
                category TEXT,
                recurrence TEXT,
                milestone_year INTEGER
            );
        """)

        self.execution_id = "test-execution-000001"

        self.db.execute("BEGIN IMMEDIATE")

    def tearDown(self):

        self.db.close()

    def task(self, title="Call landlord"):

        return {
            "kind": "todo",
            "payload": {"title": title}
        }

    def grocery(self):

        return {
            "kind": "grocery",
            "payload": {
                "title": "Ground turkey",
                "quantity": 2,
                "unit": "lb"
            }
        }

    def event(self):

        return {
            "kind": "event",
            "payload": {
                "title": "Friends over",
                "date": (
                    date.today()
                    + timedelta(days=1)
                ).isoformat(),
                "time": "18:00",
                "category": "Family"
            }
        }

    def execute(self, actions):

        return execute_batch(
            self.db,
            self.execution_id,
            actions
        )

    def test_task_saved(self):

        result = self.execute([self.task()])

        self.assertTrue(result["success"])

        self.assertEqual(
            result["saved_count"], 1
        )

        row = self.db.execute("""
            SELECT title FROM list_items
        """).fetchone()

        self.assertEqual(
            row["title"], "Call landlord"
        )

    def test_multiple_actions(self):

        result = self.execute([
            self.task(),
            self.event()
        ])

        self.assertEqual(
            result["saved_count"], 2
        )

    def test_event_time_preserved(self):

        self.execute([self.event()])

        row = self.db.execute("""
            SELECT time FROM events
        """).fetchone()

        self.assertEqual(
            row["time"], "18:00"
        )

    def test_duplicate_submission(self):

        actions = [self.task()]

        self.execute(actions)

        repeated = self.execute(actions)

        self.assertTrue(repeated["replayed"])

        count = self.db.execute("""
            SELECT COUNT(*) FROM list_items
        """).fetchone()[0]

        self.assertEqual(count, 1)

    def test_changed_batch_rejected(self):

        self.execute([self.task()])

        with self.assertRaises(ValueError):

            self.execute([
                self.task("Different task")
            ])

    def test_empty_batch_rejected(self):

        with self.assertRaises(ValueError):

            self.execute([])

    def test_unsupported_action_rejected(self):

        with self.assertRaises(ValueError):

            self.execute([{
                "kind": "delete",
                "payload": {
                    "title": "All groceries"
                }
            }])

    @patch("eva_execution.save_grocery_override")
    @patch(
        "eva_execution.merge_manual_grocery",
        return_value=None
    )
    def test_grocery_quantity_preserved(
        self, merge, save
    ):

        self.execute([self.grocery()])

        self.assertEqual(
            save.call_args.args[2],
            {
                "quantity": 2,
                "unit": "lb"
            }
        )

    @patch(
        "eva_execution.merge_manual_grocery",
        return_value=42
    )
    def test_existing_grocery_consolidated(
        self, merge
    ):

        result = self.execute([
            self.grocery()
        ])

        item = result["results"][0]

        self.assertEqual(item["id"], 42)

        self.assertTrue(item["merged"])

    @patch(
        "eva_execution.merge_manual_grocery",
        side_effect=ValueError("Test failure")
    )
    def test_failed_batch_rollback(
        self, merge
    ):

        with self.assertRaises(ValueError):

            try:

                self.execute([
                    self.task(),
                    self.grocery()
                ])

            except ValueError:

                self.db.rollback()

                raise

        count = self.db.execute("""
            SELECT COUNT(*) FROM list_items
        """).fetchone()[0]

        self.assertEqual(count, 0)

    def test_invalid_batch_validated_before_writes(self):

        with self.assertRaises(ValueError):

            self.execute([
                self.task(),
                {
                    "kind": "delete",
                    "payload": {
                        "title": "Everything"
                    }
                }
            ])

        count = self.db.execute("""
            SELECT COUNT(*) FROM list_items
        """).fetchone()[0]

        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
