import unittest

from datetime import datetime
from zoneinfo import ZoneInfo

from notification_preferences import DEFAULTS

from notification_briefings import (
    daily_summary,
    briefing_reminders
)


class NotificationBriefingTests(unittest.TestCase):

    def setUp(self):

        self.summary = {
            "event_count": 2,
            "chore_count": 5,
            "task_count": 1,
            "estimated_minutes": 45,
            "meal": "Broccoli cheddar soup"
        }

    def at(self, hour, minute=0):

        return datetime(
            2027, 1, 4, hour, minute,
            tzinfo=ZoneInfo("America/New_York")
        )

    def test_defaults_disabled(self):

        self.assertEqual(
            briefing_reminders(
                self.summary, DEFAULTS, self.at(8)
            ), []
        )

    def test_morning_briefing(self):

        settings = {
            **DEFAULTS,
            "daily_briefing": True
        }

        result = briefing_reminders(
            self.summary, settings, self.at(8)
        )

        self.assertEqual(len(result), 1)

        self.assertIn(
            "Broccoli cheddar soup",
            result[0]["body"]
        )

        self.assertEqual(
            result[0]["key"],
            "briefing:2027-01-04"
        )

    def test_before_briefing_time(self):

        settings = {
            **DEFAULTS,
            "daily_briefing": True
        }

        self.assertEqual(
            briefing_reminders(
                self.summary,
                settings,
                self.at(7, 59)
            ), []
        )

    def test_expired_briefing(self):

        settings = {
            **DEFAULTS,
            "daily_briefing": True
        }

        self.assertEqual(
            briefing_reminders(
                self.summary, settings, self.at(12)
            ), []
        )

    def test_custom_briefing_time(self):

        settings = {
            **DEFAULTS,
            "daily_briefing": True,
            "briefing_time": "09:30"
        }

        self.assertEqual(
            briefing_reminders(
                self.summary,
                settings,
                self.at(9, 29)
            ), []
        )

        self.assertEqual(
            len(briefing_reminders(
                self.summary,
                settings,
                self.at(9, 30)
            )), 1
        )

    def test_dinner_reminder(self):

        settings = {
            **DEFAULTS,
            "dinner": True
        }

        result = briefing_reminders(
            self.summary, settings, self.at(16)
        )

        self.assertEqual(len(result), 1)

        self.assertEqual(
            result[0]["body"],
            self.summary["meal"]
        )

    def test_no_meal_no_reminder(self):

        self.assertEqual(
            briefing_reminders(
                {**self.summary, "meal": None},
                {**DEFAULTS, "dinner": True},
                self.at(16)
            ), []
        )

    def test_expired_dinner_reminder(self):

        self.assertEqual(
            briefing_reminders(
                self.summary,
                {**DEFAULTS, "dinner": True},
                self.at(19)
            ), []
        )

    def test_summary_excludes_completed_chores(self):

        result = daily_summary(
            [],
            [
                {
                    "status": "pending",
                    "estimated_minutes": 15
                },
                {
                    "status": "completed",
                    "estimated_minutes": 20
                },
                {
                    "status": "skipped",
                    "estimated_minutes": 10
                }
            ],
            [],
            None
        )

        self.assertEqual(result["chore_count"], 1)

        self.assertEqual(
            result["estimated_minutes"], 15
        )

    def test_summary_counts_outstanding_tasks(self):

        result = daily_summary(
            [
                {"read_only": False},
                {"read_only": True}
            ],
            [],
            [
                {"completed": 0},
                {"completed": 1}
            ],
            "Soup"
        )

        self.assertEqual(result["event_count"], 1)
        self.assertEqual(result["task_count"], 1)
        self.assertEqual(result["meal"], "Soup")


if __name__ == "__main__":
    unittest.main()
