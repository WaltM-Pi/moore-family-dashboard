import sqlite3
import unittest

from grocery_revisions import (
    initialize_grocery_revisions,
    grocery_revision,
    revision_matches,
    validate_expected_revision
)


class GroceryRevisionTests(unittest.TestCase):

    def setUp(self):

        self.conn = sqlite3.connect(":memory:")

        self.conn.execute("""
            CREATE TABLE list_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                list_type TEXT,
                title TEXT,
                completed INTEGER DEFAULT 0
            )
        """)

        self.conn.execute("""
            CREATE TABLE grocery_overrides (
                grocery_id INTEGER PRIMARY KEY,
                quantity REAL,
                unit TEXT
            )
        """)

        self.conn.execute("""
            CREATE TABLE grocery_contributions (
                id INTEGER PRIMARY KEY,
                grocery_id INTEGER,
                amount REAL
            )
        """)

        self.conn.execute("""
            INSERT INTO list_items (
                id, list_type, title
            )
            VALUES (1, 'grocery', 'Apples')
        """)

        initialize_grocery_revisions(self.conn)

        self.conn.commit()

    def tearDown(self):

        self.conn.close()

    def revision(self):

        return grocery_revision(self.conn, 1)

    def test_initial_revision(self):

        self.assertEqual(self.revision(), 1)

    def test_purchase_changes_revision(self):

        previous = self.revision()

        self.conn.execute("""
            UPDATE list_items
            SET completed = 1
            WHERE id = 1
        """)

        self.assertGreater(self.revision(), previous)

    def test_stale_revision_rejected(self):

        previous = self.revision()

        self.conn.execute("""
            UPDATE list_items
            SET title = 'Six apples'
            WHERE id = 1
        """)

        self.assertFalse(
            revision_matches(self.conn, 1, previous)
        )

    def test_change_and_reverse_still_detected(self):

        previous = self.revision()

        for completed in (1, 0):

            self.conn.execute("""
                UPDATE list_items
                SET completed = ?
                WHERE id = 1
            """, (completed,))

        self.assertFalse(
            revision_matches(self.conn, 1, previous)
        )

    def test_quantity_override_changes_revision(self):

        previous = self.revision()

        self.conn.execute("""
            INSERT INTO grocery_overrides
            VALUES (1, 6, 'each')
        """)

        self.assertGreater(self.revision(), previous)

    def test_recipe_contribution_changes_revision(self):

        previous = self.revision()

        self.conn.execute("""
            INSERT INTO grocery_contributions
            VALUES (1, 1, 3)
        """)

        self.assertGreater(self.revision(), previous)

    def test_deleted_item_changes_revision(self):

        previous = self.revision()

        self.conn.execute("""
            DELETE FROM list_items WHERE id = 1
        """)

        self.assertGreater(self.revision(), previous)

    def test_invalid_revision_rejected(self):

        for invalid in (
            None, True, False, 0, -1, "1", 1.5
        ):

            with self.subTest(invalid=invalid):

                with self.assertRaises(ValueError):

                    validate_expected_revision(invalid)


if __name__ == "__main__":
    unittest.main()
