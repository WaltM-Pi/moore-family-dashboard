from datetime import datetime, timezone

CATEGORIES = (
    "General",
    "Food",
    "Cooking",
    "Shopping",
    "Family",
    "Household",
    "Routine",
    "Communication"
)

MAX_MEMORIES = 200
MAX_MEMORY_LENGTH = 500


def initialize_memory(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS eva_memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            content TEXT NOT NULL,
            normalized TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)


def validate_memory(content, category):

    if not isinstance(content, str):
        raise ValueError("Invalid memory content")

    content = " ".join(content.split())

    if not content or len(content) > MAX_MEMORY_LENGTH:

        raise ValueError(
            "Memory must contain between 1 and 500 characters"
        )

    if category not in CATEGORIES:
        raise ValueError("Invalid memory category")

    return content, category


def list_memories(conn):

    initialize_memory(conn)

    return [
        dict(row)
        for row in conn.execute("""
            SELECT id, category, content,
                   created_at, updated_at
            FROM eva_memories
            ORDER BY updated_at DESC, id DESC
        """).fetchall()
    ]


def save_memory(conn, content, category="General"):

    initialize_memory(conn)

    content, category = validate_memory(
        content, category
    )

    normalized = content.casefold()

    existing = conn.execute("""
        SELECT id FROM eva_memories
        WHERE normalized = ?
    """, (normalized,)).fetchone()

    if existing:

        return dict(conn.execute("""
            SELECT * FROM eva_memories
            WHERE id = ?
        """, (existing["id"],)).fetchone())

    count = conn.execute("""
        SELECT COUNT(*) FROM eva_memories
    """).fetchone()[0]

    if count >= MAX_MEMORIES:
        raise ValueError("Household memory limit reached")

    now = datetime.now(timezone.utc).isoformat()

    cursor = conn.execute("""
        INSERT INTO eva_memories (
            category, content, normalized,
            created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        category,
        content,
        normalized,
        now,
        now
    ))

    return dict(conn.execute("""
        SELECT * FROM eva_memories
        WHERE id = ?
    """, (cursor.lastrowid,)).fetchone())


def update_memory(conn, memory_id, content, category):

    initialize_memory(conn)

    content, category = validate_memory(
        content, category
    )

    duplicate = conn.execute("""
        SELECT id FROM eva_memories
        WHERE normalized = ?
          AND id != ?
    """, (
        content.casefold(),
        memory_id
    )).fetchone()

    if duplicate:
        raise ValueError("This memory already exists")

    cursor = conn.execute("""
        UPDATE eva_memories
        SET content = ?,
            category = ?,
            normalized = ?,
            updated_at = ?
        WHERE id = ?
    """, (
        content,
        category,
        content.casefold(),
        datetime.now(timezone.utc).isoformat(),
        memory_id
    ))

    if cursor.rowcount != 1:
        raise LookupError("Memory not found")

    return dict(conn.execute("""
        SELECT * FROM eva_memories
        WHERE id = ?
    """, (memory_id,)).fetchone())


def delete_memory(conn, memory_id):

    initialize_memory(conn)

    cursor = conn.execute("""
        DELETE FROM eva_memories
        WHERE id = ?
    """, (memory_id,))

    if cursor.rowcount != 1:
        raise LookupError("Memory not found")


def memory_context(conn):

    exists = conn.execute("""
        SELECT 1 FROM sqlite_master
        WHERE type = 'table'
          AND name = 'eva_memories'
    """).fetchone()

    if not exists:
        return []

    return [
        dict(row)
        for row in conn.execute("""
            SELECT category, content
            FROM eva_memories
            ORDER BY updated_at DESC, id DESC
            LIMIT 40
        """).fetchall()
    ]
