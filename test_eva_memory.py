import sqlite3
import tempfile
import unittest

from pathlib import Path

from eva_memory import (
    initialize_memory,
    list_memories,
    save_memory,
    update_memory,
    delete_memory,
    memory_context,
    validate_memory
)


class EvaMemoryTests(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.path = (
            Path(self.directory.name) / "memory.db"
        )

        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row

        initialize_memory(self.db)

    def tearDown(self):

        self.db.close()
        self.directory.cleanup()

    def test_save_memory(self):

        result = save_memory(
            self.db,
            "We shop at Aldi",
            "Shopping"
        )

        self.assertEqual(
            result["content"], "We shop at Aldi"
        )

    def test_list_memories(self):

        save_memory(self.db, "Test memory")

        self.assertEqual(
            len(list_memories(self.db)), 1
        )

    def test_persistence(self):

        save_memory(self.db, "Persistent memory")

        self.db.commit()
        self.db.close()

        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row

        self.assertEqual(
            list_memories(self.db)[0]["content"],
            "Persistent memory"
        )

    def test_duplicate_prevention(self):

        first = save_memory(
            self.db, "We shop at Aldi"
        )

        second = save_memory(
            self.db, "  we shop at ALDI "
        )

        self.assertEqual(first["id"], second["id"])

        self.assertEqual(
            len(list_memories(self.db)), 1
        )

    def test_edit_memory(self):

        item = save_memory(
            self.db, "We shop at Aldi"
        )

        result = update_memory(
            self.db,
            item["id"],
            "We shop at Costco",
            "Shopping"
        )

        self.assertEqual(
            result["content"], "We shop at Costco"
        )

        self.assertEqual(
            result["category"], "Shopping"
        )

    def test_delete_memory(self):

        item = save_memory(
            self.db, "Temporary memory"
        )

        delete_memory(self.db, item["id"])

        self.assertEqual(
            list_memories(self.db), []
        )

    def test_invalid_category(self):

        with self.assertRaises(ValueError):

            validate_memory(
                "Example", "Invalid category"
            )

    def test_empty_memory(self):

        with self.assertRaises(ValueError):

            validate_memory("   ", "General")

    def test_memory_length_limit(self):

        with self.assertRaises(ValueError):

            validate_memory(
                "x" * 501, "General"
            )

    def test_duplicate_edit_rejected(self):

        first = save_memory(
            self.db, "Memory one"
        )

        save_memory(self.db, "Memory two")

        with self.assertRaises(ValueError):

            update_memory(
                self.db,
                first["id"],
                "Memory two",
                "General"
            )

    def test_missing_memory_rejected(self):

        with self.assertRaises(LookupError):

            delete_memory(self.db, 999)

    def test_read_only_memory_context(self):

        save_memory(
            self.db,
            "Prefer quick dinners",
            "Cooking"
        )

        self.db.commit()

        self.db.execute("PRAGMA query_only = ON")

        result = memory_context(self.db)

        self.assertEqual(result, [{
            "category": "Cooking",
            "content": "Prefer quick dinners"
        }])


if __name__ == "__main__":
    unittest.main()
