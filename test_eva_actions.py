import unittest

from datetime import date
from unittest.mock import patch

from eva_actions import (
    validate_action,
    validate_actions,
    requires_cloud
)

from atlas_assistant import assistant_respond


class EvaActionTests(unittest.TestCase):

    def setUp(self):

        self.today = date(2027, 1, 4)

    def grocery(self, **changes):

        return {
            "kind": "grocery",
            "title": "Ground turkey",
            "quantity": 2,
            "unit": "lb",
            **changes
        }

    def event(self, **changes):

        return {
            "kind": "event",
            "title": "Friends over",
            "date": "2027-01-09",
            "time": "18:00",
            "category": "Family",
            **changes
        }

    def forbidden_connection(self):

        raise AssertionError(
            "Unexpected database access"
        )

    def test_grocery_quantity(self):

        result = validate_action(
            self.grocery(), self.today
        )

        self.assertEqual(
            result["payload"]["quantity"], 2
        )

        self.assertEqual(
            result["payload"]["unit"], "lb"
        )

    def test_invalid_quantity(self):

        for quantity in (0, -1, True, float("inf")):

            with self.subTest(quantity=quantity):

                with self.assertRaises(ValueError):

                    validate_action(
                        self.grocery(quantity=quantity),
                        self.today
                    )

    def test_unsupported_unit_rejected(self):

        with self.assertRaises(ValueError):

            validate_action(
                self.grocery(unit="unknown"),
                self.today
            )

    def test_timed_event(self):

        result = validate_action(
            self.event(), self.today
        )

        self.assertEqual(
            result["payload"]["date"],
            "2027-01-09"
        )

        self.assertEqual(
            result["payload"]["time"],
            "18:00"
        )

    def test_invalid_event_time(self):

        with self.assertRaises(ValueError):

            validate_action(
                self.event(time="25:30"),
                self.today
            )

    def test_past_event_rejected(self):

        with self.assertRaises(ValueError):

            validate_action(
                self.event(date="2027-01-01"),
                self.today
            )

    def test_invalid_event_category(self):

        with self.assertRaises(ValueError):

            validate_action(
                self.event(category="Invalid"),
                self.today
            )

    def test_multiple_action_types(self):

        result = validate_actions(
            [
                self.grocery(),
                self.event(),
                {
                    "kind": "todo",
                    "title": "Call landlord"
                }
            ],
            self.today
        )

        self.assertEqual(
            [item["kind"] for item in result],
            ["grocery", "event", "todo"]
        )

    def test_batch_limit(self):

        with self.assertRaises(ValueError):

            validate_actions(
                [self.grocery()] * 21,
                self.today
            )

    def test_deletion_rejected(self):

        with self.assertRaises(ValueError):

            validate_action({
                "kind": "delete",
                "title": "All groceries"
            }, self.today)

    def test_multiple_groceries_use_cloud(self):

        self.assertTrue(
            requires_cloud(
                "Add milk and eggs to my grocery list"
            )
        )

    def test_quantity_request_uses_cloud(self):

        self.assertTrue(
            requires_cloud(
                "Add two pounds of turkey to my grocery list"
            )
        )

    def test_simple_grocery_stays_local(self):

        self.assertFalse(
            requires_cloud(
                "Add milk to my grocery list"
            )
        )

    @patch("atlas_assistant.cloud_respond")
    def test_batch_proposals_not_executed(self, cloud):

        cloud.return_value = {
            "reply": "I have two groceries ready.",
            "command": "",
            "actions": [
                self.grocery(),
                self.grocery(
                    title="Milk",
                    quantity=1,
                    unit="each"
                )
            ],
            "ai_requests": 1
        }

        result = assistant_respond(
            "Add turkey and milk to my grocery list",
            self.forbidden_connection
        )

        cloud.assert_called_once()

        self.assertEqual(
            result["intent"], "batch_action"
        )

        self.assertEqual(
            len(result["actions"]), 2
        )

        self.assertNotIn("action", result)

    @patch("atlas_assistant.cloud_respond")
    def test_single_structured_action_compatibility(
        self, cloud
    ):

        cloud.return_value = {
            "reply": "Ready to add your turkey.",
            "command": "",
            "actions": [self.grocery()],
            "ai_requests": 1
        }

        result = assistant_respond(
            "Add two pounds of turkey",
            self.forbidden_connection
        )

        self.assertEqual(
            result["intent"], "action"
        )

        self.assertEqual(
            result["action"]["payload"]["quantity"],
            2
        )


if __name__ == "__main__":
    unittest.main()
