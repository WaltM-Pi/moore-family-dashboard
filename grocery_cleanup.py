from smart_grocery import init_smart_grocery


def init_purchase_history(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS grocery_purchase_history (
            meal_id INTEGER NOT NULL,
            ingredient_key TEXT NOT NULL,
            purchased_at TEXT NOT NULL
                DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (meal_id, ingredient_key)
        )
    """)


def clear_groceries(conn, mode):

    if mode not in ("completed", "all"):
        raise ValueError("Invalid cleanup mode")

    init_smart_grocery(conn)
    init_purchase_history(conn)

    condition = (
        "AND completed = 1"
        if mode == "completed"
        else ""
    )

    items = conn.execute(f"""
        SELECT id, completed
        FROM list_items
        WHERE list_type = 'grocery'
        {condition}
    """).fetchall()

    for item in items:

        if item["completed"] == 1:

            from shopping_history import archive_shopping_item

            archive_shopping_item(conn, item["id"])

            from grocery_ledger import archive_grocery_purchase

            archive_grocery_purchase(conn, item["id"])

            conn.execute("""
                INSERT OR IGNORE INTO
                    grocery_purchase_history (
                        meal_id, ingredient_key
                    )
                SELECT meal_id, ingredient_key
                FROM grocery_contributions
                WHERE grocery_id = ?
            """, (item["id"],))

        conn.execute("""
            DELETE FROM grocery_contributions
            WHERE grocery_id = ?
        """, (item["id"],))

        conn.execute("""
            DELETE FROM list_items
            WHERE id = ?
            AND list_type = 'grocery'
        """, (item["id"],))

    return len(items)
