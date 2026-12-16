import sqlite3
import tempfile
import unittest

from pathlib import Path
from datetime import datetime
from contextlib import closing
from unittest.mock import patch

import notification_scheduler as scheduler
import notification_engine as engine


class NotificationSchedulerTests(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.directory = Path(self.temp.name)
        self.calendar_db = self.directory / "calendar.db"
        self.notification_db = self.directory / "notifications.db"

        patches = [
            patch.object(
                scheduler, "CALENDAR_DB", self.calendar_db
            ),
            patch.object(
                engine, "CONFIG_DIR", self.directory
            ),
            patch.object(
                engine, "DB_PATH", self.notification_db
            )
        ]

        for item in patches:
            item.start()
            self.addCleanup(item.stop)

        with closing(sqlite3.connect(self.calendar_db)) as db:
            db.executescript("""
                CREATE TABLE events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    title TEXT NOT NULL,
                    time TEXT,
                    category TEXT NOT NULL,
                    recurrence TEXT NOT NULL DEFAULT 'none',
                    milestone_year INTEGER
                );

                CREATE TABLE event_exceptions (
                    event_id INTEGER,
                    occurrence_date TEXT,
                    PRIMARY KEY(event_id, occurrence_date)
                );

                CREATE TABLE calendar_settings (
                    id INTEGER PRIMARY KEY,
                    show_federal INTEGER DEFAULT 1,
                    show_observances INTEGER DEFAULT 1
                );

                INSERT INTO calendar_settings
                VALUES (1, 1, 1);
            """)

            db.commit()

        scheduler.init_history()

    def now(self, hour=8, minute=0):

        return datetime(
            2026, 12, 15, hour, minute,
            tzinfo=scheduler.TIMEZONE
        )

    def add_event(
        self,
        category="Birthday",
        title="Test birthday",
        day="2000-12-15",
        recurrence="yearly",
        milestone=2000
    ):

        with closing(sqlite3.connect(self.calendar_db)) as db:
            with db:

                cursor = db.execute("""
                    INSERT INTO events (
                        date, title, time, category,
                        recurrence, milestone_year
                    )
                    VALUES (?, ?, '', ?, ?, ?)
                """, (
                    day, title, category,
                    recurrence, milestone
                ))

                return cursor.lastrowid

    def test_birthday_reminder(self):

        self.add_event()

        reminders = scheduler.get_reminders(self.now())

        self.assertEqual(len(reminders), 1)
        self.assertEqual(
            reminders[0]["title"], "Birthday reminder"
        )
        self.assertIn("26 years old", reminders[0]["body"])

    def test_anniversary_reminder(self):

        self.add_event(
            category="Anniversary",
            title="Test anniversary",
            day="2020-12-15",
            milestone=2020
        )

        reminders = scheduler.get_reminders(self.now())

        self.assertEqual(len(reminders), 1)
        self.assertEqual(
            reminders[0]["title"], "Anniversary reminder"
        )
        self.assertIn("6 years", reminders[0]["body"])

    def test_before_reminder_time(self):

        self.add_event()

        self.assertEqual(
            scheduler.get_reminders(self.now(7, 59)),
            []
        )

    def test_late_start_recovery(self):

        self.add_event()

        self.assertEqual(
            len(scheduler.get_reminders(self.now(18))),
            1
        )

    def test_wrong_date(self):

        self.add_event(day="2000-12-16")

        self.assertEqual(
            scheduler.get_reminders(self.now()),
            []
        )

    def test_deleted_occurrence(self):

        event_id = self.add_event()

        with closing(sqlite3.connect(self.calendar_db)) as db:
            with db:

                db.execute("""
                    INSERT INTO event_exceptions
                    VALUES (?, ?)
                """, (event_id, "2026-12-15"))

        self.assertEqual(
            scheduler.get_reminders(self.now()),
            []
        )

    def test_duplicate_prevention(self):

        key = "Birthday:1:2026-12-15"

        self.assertTrue(
            scheduler.claim_reminder(key, 1, self.now())
        )

        self.assertFalse(
            scheduler.claim_reminder(key, 1, self.now())
        )

    def test_independent_devices(self):

        key = "Birthday:1:2026-12-15"

        self.assertTrue(
            scheduler.claim_reminder(key, 1, self.now())
        )

        self.assertTrue(
            scheduler.claim_reminder(key, 2, self.now())
        )

    def test_next_year_reminder(self):

        self.assertTrue(scheduler.claim_reminder(
            "Birthday:1:2026-12-15", 1, self.now()
        ))

        self.assertTrue(scheduler.claim_reminder(
            "Birthday:1:2027-12-15", 1, self.now()
        ))

    def test_successful_delivery_history(self):

        key = "Birthday:1:2026-12-15"

        scheduler.claim_reminder(key, 1, self.now())
        scheduler.finish_reminder(key, 1, True)

        with closing(engine.connect()) as db:

            row = db.execute("""
                SELECT status FROM notification_history
                WHERE reminder_key = ? AND device_id = 1
            """, (key,)).fetchone()

            self.assertEqual(row["status"], "sent")

    def test_failed_delivery_history(self):

        key = "Birthday:1:2026-12-15"

        scheduler.claim_reminder(key, 1, self.now())
        scheduler.finish_reminder(key, 1, False)

        with closing(engine.connect()) as db:

            row = db.execute("""
                SELECT status FROM notification_history
                WHERE reminder_key = ? AND device_id = 1
            """, (key,)).fetchone()

            self.assertEqual(row["status"], "failed")

    def test_all_day_appointment_reminder(self):

        self.add_event(category="Appointment")

        reminders = scheduler.get_reminders(
            self.now()
        )

        self.assertEqual(len(reminders), 1)

        reminder = reminders[0]

        self.assertEqual(
            reminder["category"], "calendar"
        )

        self.assertEqual(
            reminder["title"], "Today's calendar"
        )

        self.assertTrue(
            reminder["key"].endswith(":all-day")
        )

        self.assertEqual(
            reminder["body"], "Test birthday"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
