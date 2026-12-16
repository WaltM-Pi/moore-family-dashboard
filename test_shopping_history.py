import sqlite3
import unittest

from shopping_history import (
    archive_shopping_item,
    get_shopping_history
)


class ShoppingHistoryTests(unittest.TestCase):

    def setUp(self):

        self.conn = sqlite3.connect(":memory:")

        self.conn.execute("""
            CREATE TABLE list_items (
                id INTEGER PRIMARY KEY,
                list_type TEXT,
                title TEXT,
                completed INTEGER
            )
        """)

        self.conn.executemany("""
            INSERT INTO list_items VALUES (?, ?, ?, ?)
        """, [
            (1, "grocery", "Apples", 1),
            (2, "grocery", "Potatoes", 0),
            (3, "todo", "Wash dishes", 1)
        ])

    def tearDown(self):
        self.conn.close()

    def test_completed_grocery_archived(self):

        archive_shopping_item(self.conn, 1)

        history = get_shopping_history(self.conn)

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["title"], "Apples")

    def test_unpurchased_grocery_not_archived(self):

        archive_shopping_item(self.conn, 2)

        self.assertEqual(
            get_shopping_history(self.conn), []
        )

    def test_tasks_not_archived(self):

        archive_shopping_item(self.conn, 3)

        self.assertEqual(
            get_shopping_history(self.conn), []
        )

    def test_duplicate_archive_prevented(self):

        archive_shopping_item(self.conn, 1)
        archive_shopping_item(self.conn, 1)

        self.assertEqual(
            len(get_shopping_history(self.conn)), 1
        )

    def test_history_survives_item_deletion(self):

        archive_shopping_item(self.conn, 1)

        self.conn.execute(
            "DELETE FROM list_items WHERE id = 1"
        )

        self.assertEqual(
            get_shopping_history(self.conn)[0]["title"],
            "Apples"
        )

    def test_invalid_history_limit(self):

        for limit in (0, -1, 501, True, "100"):

            with self.subTest(limit=limit):

                with self.assertRaises(ValueError):

                    get_shopping_history(self.conn, limit)

    def test_archive_transaction_rollback(self):

        get_shopping_history(self.conn)
        self.conn.commit()

        archive_shopping_item(self.conn, 1)
        self.conn.rollback()

        self.assertEqual(
            get_shopping_history(self.conn), []
        )


if __name__ == "__main__":
    unittest.main()
