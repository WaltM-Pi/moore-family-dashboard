import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from eva_proposals import (
    sign_proposals,
    verify_proposals
)


class EvaProposalTests(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.key_patch = patch(
            "eva_proposals.KEY_PATH",
            Path(self.directory.name) / "key"
        )

        self.key_patch.start()

        self.actions = [
            {
                "kind": "grocery",
                "payload": {
                    "title": "Apples",
                    "quantity": 3,
                    "unit": "each"
                }
            },
            {
                "kind": "todo",
                "payload": {
                    "title": "Call landlord"
                }
            }
        ]

    def tearDown(self):

        self.key_patch.stop()
        self.directory.cleanup()

    def test_valid_proposal(self):

        token = sign_proposals(self.actions)

        proposal_id = verify_proposals(
            token, self.actions
        )

        self.assertEqual(len(proposal_id), 32)

    def test_partial_approval(self):

        token = sign_proposals(self.actions)

        self.assertTrue(
            verify_proposals(
                token, self.actions[:1]
            )
        )

    def test_quantity_tampering_rejected(self):

        token = sign_proposals(self.actions)

        changed = {
            "kind": "grocery",
            "payload": {
                "title": "Apples",
                "quantity": 100,
                "unit": "each"
            }
        }

        with self.assertRaises(ValueError):

            verify_proposals(token, [changed])

    def test_new_action_rejected(self):

        token = sign_proposals(self.actions)

        with self.assertRaises(ValueError):

            verify_proposals(token, [{
                "kind": "todo",
                "payload": {"title": "Unapproved task"}
            }])

    def test_duplicate_selection_rejected(self):

        token = sign_proposals(self.actions)

        with self.assertRaises(ValueError):

            verify_proposals(
                token, [self.actions[0]] * 2
            )

    def test_invalid_token_rejected(self):

        with self.assertRaises(ValueError):

            verify_proposals(
                "invalid-token",
                self.actions
            )

    def test_missing_token_rejected(self):

        with self.assertRaises(ValueError):

            verify_proposals(None, self.actions)

    def test_stable_execution_identity(self):

        token = sign_proposals(self.actions)

        first = verify_proposals(
            token, self.actions
        )

        second = verify_proposals(
            token, self.actions
        )

        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
