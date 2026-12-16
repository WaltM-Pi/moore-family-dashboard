import re


def initialize_grocery_revisions(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS grocery_revisions (
            grocery_id INTEGER PRIMARY KEY,
            revision INTEGER NOT NULL DEFAULT 1
        )
    """)

    conn.execute("""
        INSERT OR IGNORE INTO grocery_revisions (
            grocery_id, revision
        )
        SELECT id, 1
        FROM list_items
        WHERE list_type = 'grocery'
    """)

    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS gv_revision_insert
        AFTER INSERT ON list_items
        WHEN NEW.list_type = 'grocery'
        BEGIN
            INSERT INTO grocery_revisions (
                grocery_id, revision
            )
            VALUES (NEW.id, 1)
            ON CONFLICT(grocery_id)
            DO UPDATE SET revision = revision + 1;
        END
    """)

    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS gv_revision_update
        AFTER UPDATE ON list_items
        WHEN OLD.list_type = 'grocery'
          OR NEW.list_type = 'grocery'
        BEGIN
            UPDATE grocery_revisions
            SET revision = revision + 1
            WHERE grocery_id = NEW.id;
        END
    """)

    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS gv_revision_delete
        AFTER DELETE ON list_items
        WHEN OLD.list_type = 'grocery'
        BEGIN
            UPDATE grocery_revisions
            SET revision = revision + 1
            WHERE grocery_id = OLD.id;
        END
    """)

    for table in (
        "grocery_contributions",
        "grocery_overrides"
    ):

        exists = conn.execute("""
            SELECT 1
            FROM sqlite_master
            WHERE type = 'table'
              AND name = ?
        """, (table,)).fetchone()

        if not exists:
            continue

        for operation, reference in (
            ("INSERT", "NEW"),
            ("UPDATE", "NEW"),
            ("DELETE", "OLD")
        ):

            name = f"gv_revision_{table}_{operation.lower()}"

            conn.execute(f"""
                CREATE TRIGGER IF NOT EXISTS {name}
                AFTER {operation} ON {table}
                BEGIN
                    UPDATE grocery_revisions
                    SET revision = revision + 1
                    WHERE grocery_id = {reference}.grocery_id;
                END
            """)

        conn.execute(f"""
            CREATE TRIGGER IF NOT EXISTS
                gv_revision_{table}_move
            AFTER UPDATE ON {table}
            WHEN OLD.grocery_id != NEW.grocery_id
            BEGIN
                UPDATE grocery_revisions
                SET revision = revision + 1
                WHERE grocery_id = OLD.grocery_id;
            END
        """)


def grocery_revision(conn, grocery_id):

    row = conn.execute("""
        SELECT revision
        FROM grocery_revisions
        WHERE grocery_id = ?
    """, (grocery_id,)).fetchone()

    return row[0] if row else None


def validate_expected_revision(value):

    if (
        type(value) is not int
        or not 1 <= value <= 9007199254740991
    ):
        raise ValueError("Invalid grocery revision")

    return value


def revision_matches(conn, grocery_id, expected):

    validate_expected_revision(expected)

    return grocery_revision(
        conn, grocery_id
    ) == expected
