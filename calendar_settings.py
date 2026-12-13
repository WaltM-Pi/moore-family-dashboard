def init_calendar_settings(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS calendar_settings (
            id INTEGER PRIMARY KEY CHECK(id = 1),
            show_federal INTEGER NOT NULL DEFAULT 1
                CHECK(show_federal IN (0, 1)),
            show_observances INTEGER NOT NULL DEFAULT 1
                CHECK(show_observances IN (0, 1))
        )
    """)

    conn.execute("""
        INSERT OR IGNORE INTO calendar_settings (id)
        VALUES (1)
    """)


def read_calendar_settings(conn):

    row = conn.execute("""
        SELECT show_federal, show_observances
        FROM calendar_settings
        WHERE id = 1
    """).fetchone()

    return {
        "show_federal": bool(row[0]),
        "show_observances": bool(row[1])
    }


def save_calendar_settings(conn, data):

    fields = (
        "show_federal",
        "show_observances"
    )

    if (
        not isinstance(data, dict)
        or set(data) != set(fields)
        or any(type(data[field]) is not bool for field in fields)
    ):
        raise ValueError("Invalid calendar settings")

    conn.execute("""
        UPDATE calendar_settings
        SET show_federal = ?,
            show_observances = ?
        WHERE id = 1
    """, (
        int(data["show_federal"]),
        int(data["show_observances"])
    ))

    return read_calendar_settings(conn)
