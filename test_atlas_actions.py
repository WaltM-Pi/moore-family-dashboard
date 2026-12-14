import unittest

from datetime import date, timedelta
from atlas_actions import propose_action
from atlas_engine import respond


class AtlasActionTests(unittest.TestCase):

    def test_grocery(self):

        result = propose_action(
            "Add milk to the grocery list"
        )

        self.assertEqual(result["kind"], "grocery")
        self.assertEqual(result["payload"]["title"], "milk")
        self.assertEqual(result["payload"]["quantity"], 1)
        self.assertEqual(result["payload"]["unit"], "each")

    def test_task(self):

        result = propose_action(
            "Add a task to take out the trash"
        )

        self.assertEqual(result["kind"], "todo")

        self.assertEqual(
            result["payload"]["title"],
            "take out the trash"
        )

    def test_event_today(self):

        result = propose_action(
            "Add an event today called Family Dinner"
        )

        self.assertEqual(result["kind"], "event")

        self.assertEqual(
            result["payload"]["date"],
            date.today().isoformat()
        )

    def test_event_tomorrow(self):

        result = propose_action(
            "Add an event tomorrow called Appointment"
        )

        self.assertEqual(
            result["payload"]["date"],
            (date.today() + timedelta(days=1)).isoformat()
        )

    def test_wake_phrase(self):

        result = propose_action(
            "Hey Atlas, add milk to my grocery list"
        )

        self.assertEqual(result["kind"], "grocery")

    def test_unsupported_delete(self):

        self.assertIsNone(
            propose_action("Delete all groceries")
        )

    def test_unsupported_sql(self):

        self.assertIsNone(
            propose_action("DROP TABLE events")
        )

    def test_oversized_title(self):

        with self.assertRaises(ValueError):

            propose_action(
                "Add " + "x" * 201 + " to my grocery list"
            )

    def test_read_command(self):

        self.assertIsNone(
            propose_action("What's for dinner tonight?")
        )

    def test_proposal_never_opens_database(self):

        def forbidden_connection():
            raise AssertionError("Unexpected database access")

        result = respond(
            "Add milk to my grocery list",
            forbidden_connection
        )

        self.assertEqual(result["intent"], "action")
        self.assertEqual(result["ai_requests"], 0)


if __name__ == "__main__":
    unittest.main()
