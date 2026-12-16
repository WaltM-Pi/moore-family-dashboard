import sqlite3
import unittest

from datetime import date, timedelta

from household_chores import (
    initialize_chores,
    generate_occurrences,
    get_current_chores,
    household_today,
    update_occurrence
)

from household_chore_management import create_template

from household_chore_rescheduling import (
    reschedule_occurrence,
    get_rescheduled_chores
)


class ChoreReschedulingTests(unittest.TestCase):

    def setUp(self):

        self.conn = sqlite3.connect(":memory:")

        self.conn.row_factory = sqlite3.Row

        self.conn.execute("PRAGMA foreign_keys = ON")

        initialize_chores(self.conn)

        self.today = household_today()

        self.tomorrow = self.today + timedelta(days=1)

        self.template = create_template(
            self.conn,
            {
                "title": "Test weekly chore",
                "category": "Cleaning",
                "frequency": "weekly",
                "weekday": self.today.weekday()
            },
            self.today
        )

        self.item = get_current_chores(
            self.conn, self.today
        )[0]

    def tearDown(self):

        self.conn.close()

    def move(self, target=None):

        return reschedule_occurrence(
            self.conn,
            self.item["id"],
            (target or self.tomorrow).isoformat(),
            self.today
        )

    def test_original_date_preserved(self):

        moved = self.move()

        self.assertEqual(
            moved["due_date"],
            self.today.isoformat()
        )

        self.assertEqual(
            moved["rescheduled_date"],
            self.tomorrow.isoformat()
        )

    def test_deferred_chore_hidden_today(self):

        self.move()

        self.assertEqual(
            get_current_chores(self.conn, self.today),
            []
        )

    def test_deferred_chore_appears_tomorrow(self):

        self.move()

        items = get_current_chores(
            self.conn, self.tomorrow
        )

        self.assertEqual(len(items), 1)

        self.assertEqual(
            items[0]["id"], self.item["id"]
        )

        self.assertFalse(items[0]["overdue"])

    def test_deferred_chore_becomes_overdue(self):

        self.move()

        items = get_current_chores(
            self.conn,
            self.tomorrow + timedelta(days=1)
        )

        self.assertTrue(items[0]["overdue"])

    def test_next_week_schedule_preserved(self):

        self.move()

        next_week = self.today + timedelta(days=7)

        items = get_current_chores(
            self.conn, next_week
        )

        self.assertEqual(len(items), 1)

        self.assertNotEqual(
            items[0]["id"], self.item["id"]
        )

        self.assertEqual(
            items[0]["due_date"],
            next_week.isoformat()
        )

        self.assertIsNone(
            items[0]["rescheduled_date"]
        )

    def test_overlap_rejected(self):

        with self.assertRaises(ValueError):

            self.move(
                self.today + timedelta(days=7)
            )

    def test_past_date_rejected(self):

        with self.assertRaises(ValueError):

            self.move(
                self.today - timedelta(days=1)
            )

    def test_upcoming_rescheduled_list(self):

        self.move()

        items = get_rescheduled_chores(
            self.conn, self.today
        )

        self.assertEqual(len(items), 1)

        self.assertEqual(
            items[0]["id"], self.item["id"]
        )

    def test_move_back_to_today(self):

        self.move()

        moved = self.move(self.today)

        self.assertIsNone(
            moved["rescheduled_date"]
        )

        self.assertEqual(
            len(get_current_chores(
                self.conn, self.today
            )),
            1
        )

    def test_cannot_complete_before_new_date(self):

        self.move()

        with self.assertRaises(ValueError):

            update_occurrence(
                self.conn,
                self.item["id"],
                "completed",
                "Walter"
            )


if __name__ == "__main__":
    unittest.main()
