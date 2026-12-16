def initialize_shopping_history(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS shopping_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            grocery_id INTEGER NOT NULL UNIQUE,
            title TEXT NOT NULL,
            archived_at TEXT NOT NULL
                DEFAULT CURRENT_TIMESTAMP
        )
    """)


def archive_shopping_item(conn, grocery_id):

    initialize_shopping_history(conn)

    conn.execute("""
        INSERT OR IGNORE INTO shopping_history (
            grocery_id, title
        )
        SELECT id, title
        FROM list_items
        WHERE id = ?
          AND list_type = 'grocery'
          AND completed = 1
    """, (grocery_id,))


def get_shopping_history(conn, limit=100):

    if type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("Invalid history limit")

    initialize_shopping_history(conn)

    rows = conn.execute("""
        SELECT id, title, archived_at
        FROM shopping_history
        ORDER BY archived_at DESC, id DESC
        LIMIT ?
    """, (limit,)).fetchall()

    return [
        {
            "id": row[0],
            "title": row[1],
            "archived_at": row[2]
        }
        for row in rows
    ]
