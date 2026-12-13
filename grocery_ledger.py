def init_purchase_ledger(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS grocery_purchase_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribution_id INTEGER NOT NULL UNIQUE,
            grocery_id INTEGER NOT NULL,
            meal_id INTEGER NOT NULL,
            ingredient_key TEXT NOT NULL,
            canonical_name TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount >= 0),
            unit TEXT NOT NULL,
            original_quantity TEXT NOT NULL,
            archived INTEGER NOT NULL DEFAULT 0
                CHECK(archived IN (0, 1)),
            purchased_at TEXT NOT NULL
                DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_ledger_meal
        ON grocery_purchase_ledger (
            meal_id, canonical_name, unit
        )
    """)


def record_grocery_purchase(conn, grocery_id):

    init_purchase_ledger(conn)

    cursor = conn.execute("""
        INSERT OR IGNORE INTO grocery_purchase_ledger (
            contribution_id, grocery_id, meal_id,
            ingredient_key, canonical_name, amount,
            unit, original_quantity
        )
        SELECT
            c.id, c.grocery_id, c.meal_id,
            c.ingredient_key, c.canonical_name,
            c.amount, c.unit, c.original_quantity
        FROM grocery_contributions c
        JOIN list_items l ON l.id = c.grocery_id
        WHERE l.id = ?
        AND l.list_type = 'grocery'
        AND l.completed = 1
    """, (grocery_id,))

    return cursor.rowcount


def reverse_grocery_purchase(conn, grocery_id):

    init_purchase_ledger(conn)

    cursor = conn.execute("""
        DELETE FROM grocery_purchase_ledger
        WHERE grocery_id = ?
        AND archived = 0
        AND EXISTS (
            SELECT 1 FROM list_items
            WHERE id = ?
            AND list_type = 'grocery'
            AND completed = 0
        )
    """, (grocery_id, grocery_id))

    return cursor.rowcount


def archive_grocery_purchase(conn, grocery_id):

    from grocery_cleanup import init_purchase_history

    record_grocery_purchase(conn, grocery_id)
    init_purchase_history(conn)

    conn.execute("""
        INSERT OR IGNORE INTO grocery_purchase_history (
            meal_id, ingredient_key
        )
        SELECT c.meal_id, c.ingredient_key
        FROM grocery_contributions c
        JOIN list_items l ON l.id = c.grocery_id
        WHERE l.id = ?
        AND l.list_type = 'grocery'
        AND l.completed = 1
    """, (grocery_id,))

    conn.execute("""
        UPDATE grocery_purchase_ledger
        SET archived = 1
        WHERE grocery_id = ?
        AND EXISTS (
            SELECT 1 FROM list_items
            WHERE id = ?
            AND list_type = 'grocery'
            AND completed = 1
        )
    """, (grocery_id, grocery_id))


def get_purchased_amount(
    conn, meal_id, canonical_name, unit
):

    init_purchase_ledger(conn)

    return conn.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM grocery_purchase_ledger
        WHERE meal_id = ?
        AND canonical_name = ?
        AND unit = ?
    """, (
        meal_id, canonical_name, unit
    )).fetchone()[0]
