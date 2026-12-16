import sqlite3
import unittest

from datetime import date

from household_chores import (
    initialize_chores,
    generate_occurrences,
    get_current_chores,
    scheduled_on
)

from household_chore_seed import seed_household_chores


class HouseholdChoreTests(unittest.TestCase):

    def setUp(self):

        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row

        self.conn.execute("PRAGMA foreign_keys = ON")

        initialize_chores(self.conn)

        self.monday = date(2027, 1, 4)

    def tearDown(self):

        self.conn.close()

    def add_chore(
        self,
        frequency="weekly",
        weekday=0,
        month_day=1,
        quarter_month=1
    ):

        cursor = self.conn.execute("""
            INSERT INTO household_chore_templates (
                title, category, frequency,
                weekday, month_day, quarter_month,
                start_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            "Test chore",
            "Cleaning",
            frequency,
            weekday,
            month_day,
            quarter_month,
            self.monday.isoformat()
        ))

        return cursor.lastrowid

    def test_starter_routine_count(self):

        count = seed_household_chores(
            self.conn, self.monday
        )

        self.assertEqual(count, 53)

    def test_seed_only_runs_once(self):

        seed_household_chores(self.conn, self.monday)

        self.assertEqual(
            seed_household_chores(
                self.conn, self.monday
            ), 0
        )

        count = self.conn.execute("""
            SELECT COUNT(*)
            FROM household_chore_templates
        """).fetchone()[0]

        self.assertEqual(count, 53)

    def test_trash_schedule(self):

        seed_household_chores(self.conn, self.monday)

        row = self.conn.execute("""
            SELECT weekday, reminder_time
            FROM household_chore_templates
            WHERE title = 'Take trash bins to the curb'
        """).fetchone()

        self.assertEqual(row["weekday"], 0)
        self.assertEqual(row["reminder_time"], "19:00")

    def test_recycling_schedule(self):

        seed_household_chores(self.conn, self.monday)

        row = self.conn.execute("""
            SELECT weekday, reminder_time
            FROM household_chore_templates
            WHERE title = 'Take recycling bin to the curb'
        """).fetchone()

        self.assertEqual(row["weekday"], 1)
        self.assertEqual(row["reminder_time"], "19:00")

    def test_no_duplicate_occurrences(self):

        self.add_chore()

        generate_occurrences(self.conn, self.monday)
        generate_occurrences(self.conn, self.monday)

        count = self.conn.execute("""
            SELECT COUNT(*)
            FROM household_chore_occurrences
        """).fetchone()[0]

        self.assertEqual(count, 1)

    def test_daily_chore_expires(self):

        self.add_chore(frequency="daily")

        generate_occurrences(self.conn, self.monday)
        generate_occurrences(
            self.conn, date(2027, 1, 5)
        )

        statuses = self.conn.execute("""
            SELECT status
            FROM household_chore_occurrences
            ORDER BY due_date
        """).fetchall()

        self.assertEqual(
            [row["status"] for row in statuses],
            ["missed", "pending"]
        )

    def test_weekly_chore_becomes_overdue(self):

        self.add_chore()

        generate_occurrences(self.conn, self.monday)

        items = get_current_chores(
            self.conn, date(2027, 1, 5)
        )

        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["overdue"])

    def test_weekly_chore_expires_next_week(self):

        self.add_chore()

        generate_occurrences(self.conn, self.monday)
        generate_occurrences(
            self.conn, date(2027, 1, 11)
        )

        statuses = self.conn.execute("""
            SELECT status
            FROM household_chore_occurrences
            ORDER BY due_date
        """).fetchall()

        self.assertEqual(
            [row["status"] for row in statuses],
            ["missed", "pending"]
        )

    def test_completed_chore_resets_next_week(self):

        self.add_chore()

        generate_occurrences(self.conn, self.monday)

        self.conn.execute("""
            UPDATE household_chore_occurrences
            SET status = 'completed'
        """)

        generate_occurrences(
            self.conn, date(2027, 1, 11)
        )

        statuses = self.conn.execute("""
            SELECT status
            FROM household_chore_occurrences
            ORDER BY due_date
        """).fetchall()

        self.assertEqual(
            [row["status"] for row in statuses],
            ["completed", "pending"]
        )

    def test_month_end_adjustment(self):

        template = {
            "start_date": "2027-01-01",
            "frequency": "monthly",
            "month_day": 31
        }

        self.assertTrue(
            scheduled_on(
                template, date(2027, 2, 28)
            )
        )

        self.assertFalse(
            scheduled_on(
                template, date(2027, 2, 27)
            )
        )

    def test_quarterly_schedule(self):

        template = {
            "start_date": "2027-01-01",
            "frequency": "quarterly",
            "month_day": 10,
            "quarter_month": 2
        }

        self.assertTrue(
            scheduled_on(
                template, date(2027, 2, 10)
            )
        )

        self.assertTrue(
            scheduled_on(
                template, date(2027, 5, 10)
            )
        )

        self.assertFalse(
            scheduled_on(
                template, date(2027, 3, 10)
            )
        )

    def test_no_chores_before_start_date(self):

        template = {
            "start_date": "2027-01-04",
            "frequency": "daily"
        }

        self.assertFalse(
            scheduled_on(
                template, date(2027, 1, 3)
            )
        )


if __name__ == "__main__":
    unittest.main()
