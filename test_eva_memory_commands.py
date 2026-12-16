import sqlite3
import tempfile
import unittest

from pathlib import Path
from contextlib import closing

from eva_memory import (
    initialize_memory,
    save_memory,
    list_memories
)

from eva_memory_commands import memory_reply
from eva_execution import execute_batch


class EvaMemoryCommandTests(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.path = (
            Path(self.directory.name) / "test.db"
        )

        with closing(self.connect()) as db:

            initialize_memory(db)
            db.commit()

    def tearDown(self):

        self.directory.cleanup()

    def connect(self):

        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row

        return db

    def remember(self):

        return memory_reply(
            "Hey EVA, remember that we shop at Aldi.",
            self.connect
        )

    def memories(self):

        with closing(self.connect()) as db:

            return list_memories(db)

    def seed(self):

        with closing(self.connect()) as db:

            item = save_memory(
                db, "we shop at Aldi"
            )

            db.commit()

            return item

    def execute(self, action, key="memory-test-000001"):

        with closing(self.connect()) as db:

            db.execute("BEGIN IMMEDIATE")

            result = execute_batch(
                db, key, [action]
            )

            db.commit()

            return result

    def test_remember_creates_proposal(self):

        result = self.remember()

        self.assertEqual(
            result["action"]["kind"],
            "memory_save"
        )

        self.assertEqual(result["ai_requests"], 0)

    def test_proposal_does_not_save_automatically(self):

        self.remember()

        self.assertEqual(self.memories(), [])

    def test_approved_memory_is_saved(self):

        result = self.execute(
            self.remember()["action"]
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            self.memories()[0]["content"],
            "we shop at Aldi"
        )

    def test_memory_execution_replay(self):

        action = self.remember()["action"]

        self.execute(action)

        result = self.execute(action)

        self.assertTrue(result["replayed"])

        self.assertEqual(len(self.memories()), 1)

    def test_forget_requires_approval(self):

        self.seed()

        result = memory_reply(
            "Forget that we shop at Aldi.",
            self.connect
        )

        self.assertEqual(
            result["action"]["kind"],
            "memory_forget"
        )

        self.assertEqual(len(self.memories()), 1)

        self.execute(result["action"])

        self.assertEqual(self.memories(), [])

    def test_unknown_memory_not_deleted(self):

        self.seed()

        result = memory_reply(
            "Forget that we shop at Costco.",
            self.connect
        )

        self.assertNotIn("action", result)

        self.assertEqual(len(self.memories()), 1)

    def test_changed_memory_not_deleted(self):

        item = self.seed()

        proposal = memory_reply(
            "Forget that we shop at Aldi.",
            self.connect
        )["action"]

        from eva_memory import update_memory

        with closing(self.connect()) as db:

            update_memory(
                db,
                item["id"],
                "We shop at Costco",
                "Shopping"
            )

            db.commit()

        with self.assertRaises(ValueError):

            self.execute(proposal)

        self.assertEqual(
            self.memories()[0]["content"],
            "We shop at Costco"
        )

    def test_memory_recall(self):

        self.seed()

        result = memory_reply(
            "What do you remember about us?",
            self.connect
        )

        self.assertIn(
            "we shop at Aldi",
            result["reply"]
        )

        self.assertEqual(result["ai_requests"], 0)


if __name__ == "__main__":
    unittest.main()
