import sqlite3
import unittest

from datetime import date, timedelta

from household_chores import (
    initialize_chores,
    generate_occurrences,
    update_occurrence,
    household_today
)

from household_chore_management import (
    create_template,
    update_template,
    validate_template
)


class ChoreManagementTests(unittest.TestCase):

    def setUp(self):

        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")

        initialize_chores(self.conn)

        self.today = household_today()

        self.data = {
            "title": "Test household chore",
            "category": "Cleaning",
            "frequency": "daily",
            "weekday": 0,
            "month_day": 1,
            "quarter_month": 1,
            "assigned_to": "Either",
            "estimated_minutes": 10,
            "reminder_time": None,
            "maintenance_check": False,
            "enabled": True
        }

    def tearDown(self):

        self.conn.close()

    def create(self):

        return create_template(
            self.conn, self.data, self.today
        )

    def occurrence(self):

        return dict(self.conn.execute("""
            SELECT *
            FROM household_chore_occurrences
            ORDER BY id DESC
            LIMIT 1
        """).fetchone())

    def test_create_recurring_chore(self):

        template = self.create()

        occurrence = self.occurrence()

        self.assertEqual(
            occurrence["template_id"],
            template["id"]
        )

        self.assertEqual(
            occurrence["status"], "pending"
        )

    def test_invalid_inputs(self):

        for key, value in (
            ("title", ""),
            ("frequency", "hourly"),
            ("estimated_minutes", 0),
            ("assigned_to", "Unknown"),
            ("reminder_time", "25:00"),
            ("enabled", "true"),
            ("maintenance_check", 1)
        ):

            with self.subTest(key=key):

                with self.assertRaises(ValueError):

                    validate_template({
                        **self.data,
                        key: value
                    })

    def test_assignment_updates_pending_chore(self):

        template = self.create()

        update_template(
            self.conn,
            template["id"],
            {
                **self.data,
                "assigned_to": "Lily",
                "estimated_minutes": 15
            },
            self.today
        )

        occurrence = self.occurrence()

        self.assertEqual(
            occurrence["assigned_to"], "Lily"
        )

        self.assertEqual(
            occurrence["estimated_minutes"], 15
        )

    def test_completed_history_preserved(self):

        template = self.create()

        occurrence = self.occurrence()

        update_occurrence(
            self.conn,
            occurrence["id"],
            "completed",
            "Walter"
        )

        update_template(
            self.conn,
            template["id"],
            {
                **self.data,
                "title": "Updated chore",
                "assigned_to": "Lily"
            },
            self.today
        )

        history = self.occurrence()

        self.assertEqual(
            history["title"], self.data["title"]
        )

        self.assertEqual(
            history["completed_by"], "Walter"
        )

        self.assertEqual(
            history["status"], "completed"
        )

    def test_disable_stops_future_occurrences(self):

        template = self.create()

        update_template(
            self.conn,
            template["id"],
            {**self.data, "enabled": False},
            self.today
        )

        generate_occurrences(
            self.conn,
            self.today + timedelta(days=1)
        )

        count = self.conn.execute("""
            SELECT COUNT(*)
            FROM household_chore_occurrences
        """).fetchone()[0]

        self.assertEqual(count, 1)

        self.assertEqual(
            self.occurrence()["status"], "skipped"
        )

    def test_disabled_chore_cannot_reopen(self):

        template = self.create()

        update_template(
            self.conn,
            template["id"],
            {**self.data, "enabled": False},
            self.today
        )

        with self.assertRaises(ValueError):

            update_occurrence(
                self.conn,
                self.occurrence()["id"],
                "pending"
            )

    def test_schedule_change_effective_tomorrow(self):

        template = self.create()

        tomorrow = self.today + timedelta(days=1)

        updated = update_template(
            self.conn,
            template["id"],
            {
                **self.data,
                "frequency": "weekly",
                "weekday": tomorrow.weekday()
            },
            self.today
        )

        self.assertEqual(
            updated["start_date"],
            tomorrow.isoformat()
        )

        self.assertEqual(
            self.occurrence()["status"], "skipped"
        )

        generate_occurrences(self.conn, tomorrow)

        self.assertEqual(
            self.occurrence()["due_date"],
            tomorrow.isoformat()
        )

        self.assertEqual(
            self.occurrence()["status"], "pending"
        )

    def test_reenable_does_not_duplicate_today(self):

        template = self.create()

        update_template(
            self.conn,
            template["id"],
            {**self.data, "enabled": False},
            self.today
        )

        update_template(
            self.conn,
            template["id"],
            self.data,
            self.today
        )

        generate_occurrences(self.conn, self.today)

        count = self.conn.execute("""
            SELECT COUNT(*)
            FROM household_chore_occurrences
        """).fetchone()[0]

        self.assertEqual(count, 1)

        generate_occurrences(
            self.conn,
            self.today + timedelta(days=1)
        )

        self.assertEqual(
            self.occurrence()["status"], "pending"
        )


if __name__ == "__main__":
    unittest.main()
