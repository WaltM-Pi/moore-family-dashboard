import unittest

from unittest.mock import patch
from atlas_assistant import assistant_respond


class AtlasAssistantTests(unittest.TestCase):

    def forbidden_connection(self):
        raise AssertionError("Unexpected database access")

    @patch("atlas_assistant.cloud_respond")
    def test_local_action_skips_cloud(self, cloud):

        result = assistant_respond(
            "Add milk to my grocery list",
            self.forbidden_connection
        )

        cloud.assert_not_called()

        self.assertEqual(result["source"], "local")
        self.assertEqual(result["ai_requests"], 0)

    @patch("atlas_assistant.cloud_respond")
    def test_cloud_grocery_interpretation(self, cloud):

        cloud.return_value = {
            "reply": "",
            "command": "Add milk to my grocery list",
            "ai_requests": 1
        }

        result = assistant_respond(
            "Add milk",
            self.forbidden_connection
        )

        self.assertEqual(result["source"], "cloud")
        self.assertEqual(result["ai_requests"], 1)

        self.assertEqual(
            result["action"]["payload"]["title"],
            "milk"
        )

    @patch("atlas_assistant.cloud_respond")
    def test_cloud_conversation(self, cloud):

        cloud.return_value = {
            "reply": "Hello! How can I help?",
            "command": "",
            "ai_requests": 1
        }

        result = assistant_respond(
            "Hello Atlas",
            self.forbidden_connection
        )

        self.assertEqual(
            result["intent"],
            "conversation"
        )

        self.assertEqual(
            result["reply"],
            "Hello! How can I help?"
        )

    @patch("atlas_assistant.cloud_respond")
    def test_unsupported_command_blocked(self, cloud):

        cloud.return_value = {
            "reply": "Deleting everything.",
            "command": "Delete all groceries",
            "ai_requests": 1
        }

        result = assistant_respond(
            "Clear everything",
            self.forbidden_connection
        )

        self.assertEqual(
            result["intent"],
            "unsupported"
        )

        self.assertNotIn("action", result)

    @patch("atlas_assistant.cloud_respond")
    def test_empty_message_skips_cloud(self, cloud):

        with self.assertRaises(ValueError):

            assistant_respond(
                "",
                self.forbidden_connection
            )

        cloud.assert_not_called()


if __name__ == "__main__":
    unittest.main()
