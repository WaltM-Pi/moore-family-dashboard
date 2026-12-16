import sqlite3
import unittest

from datetime import datetime
from zoneinfo import ZoneInfo

from notification_preferences import (
    DEFAULTS,
    initialize_preferences,
    get_preferences,
    save_preferences,
    validate_preferences,
    in_quiet_hours,
    notification_allowed
)


class NotificationPreferenceTests(unittest.TestCase):

    def setUp(self):

        self.db = sqlite3.connect(":memory:")

        self.db.row_factory = sqlite3.Row

        self.db.execute("PRAGMA foreign_keys = ON")

        self.db.execute("""
            CREATE TABLE subscriptions (
                id INTEGER PRIMARY KEY,
                enabled INTEGER NOT NULL
            )
        """)

        self.db.executemany("""
            INSERT INTO subscriptions VALUES (?, ?)
        """, [
            (1, 1),
            (2, 1),
            (3, 0)
        ])

        initialize_preferences(self.db)

    def tearDown(self):

        self.db.close()

    def at(self, hour, minute=0):

        return datetime(
            2027, 1, 4, hour, minute,
            tzinfo=ZoneInfo("America/New_York")
        )

    def test_default_preferences(self):

        self.assertEqual(
            get_preferences(self.db, 1),
            DEFAULTS
        )

    def test_independent_devices(self):

        save_preferences(
            self.db, 1,
            {"chores": False}
        )

        self.assertFalse(
            get_preferences(self.db, 1)["chores"]
        )

        self.assertTrue(
            get_preferences(self.db, 2)["chores"]
        )

    def test_partial_update_preserved(self):

        save_preferences(
            self.db, 1,
            {"chores": False}
        )

        save_preferences(
            self.db, 1,
            {"dinner": True}
        )

        settings = get_preferences(
            self.db, 1
        )

        self.assertFalse(settings["chores"])
        self.assertTrue(settings["dinner"])

    def test_overnight_quiet_hours(self):

        for hour in (22, 23, 0, 1, 6):

            with self.subTest(hour=hour):

                self.assertTrue(
                    in_quiet_hours(
                        self.at(hour), DEFAULTS
                    )
                )

    def test_quiet_hour_end_boundary(self):

        self.assertTrue(
            in_quiet_hours(
                self.at(6, 59), DEFAULTS
            )
        )

        self.assertFalse(
            in_quiet_hours(
                self.at(7), DEFAULTS
            )
        )

    def test_daytime_quiet_hours(self):

        settings = {
            **DEFAULTS,
            "quiet_start": "12:00",
            "quiet_end": "14:00"
        }

        self.assertTrue(
            in_quiet_hours(
                self.at(13), settings
            )
        )

        self.assertFalse(
            in_quiet_hours(
                self.at(15), settings
            )
        )

    def test_disabled_quiet_hours(self):

        settings = {
            **DEFAULTS,
            "quiet_enabled": False
        }

        self.assertFalse(
            in_quiet_hours(
                self.at(23), settings
            )
        )

    def test_disabled_category(self):

        self.assertFalse(
            notification_allowed(
                "dinner",
                DEFAULTS,
                self.at(16)
            )
        )

    def test_enabled_category(self):

        self.assertTrue(
            notification_allowed(
                "waste",
                DEFAULTS,
                self.at(19)
            )
        )

    def test_quiet_hours_block_delivery(self):

        self.assertFalse(
            notification_allowed(
                "milestones",
                DEFAULTS,
                self.at(23)
            )
        )

    def test_invalid_preferences(self):

        invalid = [
            {"chores": 1},
            {"quiet_start": "25:00"},
            {"dinner_time": "4 PM"},
            {"unknown": True},
            {
                "quiet_start": "07:00",
                "quiet_end": "07:00"
            }
        ]

        for data in invalid:

            with self.subTest(data=data):

                with self.assertRaises(ValueError):

                    validate_preferences(data)

    def test_disabled_or_missing_device(self):

        for device in (3, 999):

            with self.assertRaises(LookupError):

                get_preferences(
                    self.db, device
                )


if __name__ == "__main__":
    unittest.main()
