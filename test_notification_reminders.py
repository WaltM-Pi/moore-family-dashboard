import unittest

from datetime import datetime

from zoneinfo import ZoneInfo

from notification_reminders import (
    calendar_reminders,
    chore_reminders
)


class NotificationReminderTests(unittest.TestCase):

    def at(self, hour, minute=0, day=4):

        return datetime(
            2027, 1, day, hour, minute,
            tzinfo=ZoneInfo("America/New_York")
        )

    def event(self, **changes):

        return {
            "id": 10,
            "title": "Family appointment",
            "date": "2027-01-04",
            "time": "15:00",
            "category": "Appointment",
            "read_only": False,
            **changes
        }

    def chore(self, **changes):

        return {
            "id": 20,
            "title": "Take trash bins to the curb",
            "category": "Waste",
            "status": "pending",
            "due_date": "2027-01-04",
            "rescheduled_date": None,
            "reminder_time": "19:00",
            "assigned_to": "Either",
            **changes
        }

    def test_appointment_day_before(self):

        event = self.event(
            date="2027-01-05"
        )

        results = calendar_reminders(
            [event], self.at(15)
        )

        self.assertEqual(len(results), 1)

        self.assertTrue(
            results[0]["key"].endswith(":1440")
        )

    def test_appointment_thirty_minutes_before(self):

        results = calendar_reminders(
            [self.event()], self.at(14, 30)
        )

        self.assertEqual(len(results), 1)

        self.assertTrue(
            results[0]["key"].endswith(":30")
        )

    def test_appointment_expired(self):

        self.assertEqual(
            calendar_reminders(
                [self.event()], self.at(15)
            ),
            []
        )

    def test_family_event_thirty_minutes(self):

        results = calendar_reminders(
            [self.event(category="Family")],
            self.at(14, 30)
        )

        self.assertEqual(len(results), 1)

    def test_all_day_event(self):

        results = calendar_reminders(
            [self.event(time="", category="Family")],
            self.at(8)
        )

        self.assertEqual(len(results), 1)

    def test_birthday_history_key_preserved(self):

        results = calendar_reminders(
            [self.event(category="Birthday", time="")],
            self.at(8)
        )

        self.assertEqual(
            results[0]["key"],
            "Birthday:10:2027-01-04"
        )

    def test_birthday_not_before_eight(self):

        self.assertEqual(
            calendar_reminders(
                [self.event(category="Birthday")],
                self.at(7, 59)
            ),
            []
        )

    def test_holiday_excluded(self):

        self.assertEqual(
            calendar_reminders(
                [self.event(read_only=True)],
                self.at(14, 30)
            ),
            []
        )

    def test_waste_reminder(self):

        results = chore_reminders(
            [self.chore()], self.at(19)
        )

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["category"], "waste"
        )

    def test_chore_before_reminder_time(self):

        self.assertEqual(
            chore_reminders(
                [self.chore()], self.at(18, 59)
            ),
            []
        )

    def test_completed_chore_suppressed(self):

        self.assertEqual(
            chore_reminders(
                [self.chore(status="completed")],
                self.at(19)
            ),
            []
        )

    def test_skipped_chore_suppressed(self):

        self.assertEqual(
            chore_reminders(
                [self.chore(status="skipped")],
                self.at(19)
            ),
            []
        )

    def test_chore_without_reminder(self):

        self.assertEqual(
            chore_reminders(
                [self.chore(reminder_time=None)],
                self.at(19)
            ),
            []
        )

    def test_rescheduled_chore_original_day(self):

        self.assertEqual(
            chore_reminders(
                [self.chore(
                    rescheduled_date="2027-01-05"
                )],
                self.at(19)
            ),
            []
        )

    def test_rescheduled_chore_new_day(self):

        results = chore_reminders(
            [self.chore(
                rescheduled_date="2027-01-05"
            )],
            self.at(19, day=5)
        )

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["key"],
            "chore:20:2027-01-05"
        )

    def test_overdue_chore_not_repeated_next_day(self):

        self.assertEqual(
            chore_reminders(
                [self.chore()],
                self.at(19, day=5)
            ),
            []
        )


if __name__ == "__main__":
    unittest.main()
