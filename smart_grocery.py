from ingredient_aliases import canonical_shopping_name
from grocery_format import format_grocery_title

from ingredients import (
    normalize_name,
    normalize_ingredient,
    shopping_quantity
)


def init_smart_grocery(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS grocery_contributions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            meal_id INTEGER NOT NULL,
            ingredient_key TEXT NOT NULL,
            grocery_id INTEGER,
            canonical_name TEXT NOT NULL,
            amount REAL NOT NULL,
            unit TEXT NOT NULL,
            original_quantity TEXT NOT NULL,
            UNIQUE(meal_id, ingredient_key),
            FOREIGN KEY(grocery_id)
                REFERENCES list_items(id)
                ON DELETE SET NULL
        )
    """)


def refresh_grocery_title(conn, grocery_id):
    rows = conn.execute("""
        SELECT canonical_name, amount, unit,
               original_quantity
        FROM grocery_contributions
        WHERE grocery_id = ?
    """, (grocery_id,)).fetchall()

    if not rows:
        return

    name = rows[0]["canonical_name"]
    unit = rows[0]["unit"]

    if unit == "review":
        quantities = [
            row["original_quantity"] or "unspecified"
            for row in rows
        ]

        title = (
            f"{name.title()} - "
            + " + ".join(quantities)
            + " (review quantity)"
        )

    else:
        total = sum(row["amount"] for row in rows)

        purchase = shopping_quantity(
            name, total, unit
        )

        title = format_grocery_title(
            name, total, unit, purchase
        )

    conn.execute("""
        UPDATE list_items
        SET title = ?
        WHERE id = ?
        AND completed = 0
    """, (title, grocery_id))


def transfer_smart_ingredients(conn, meal_id, selected):

    import math

    from ingredients import load_database_catalog
    from grocery_requirements import (
        calculate_requirements,
        base_key
    )
    from grocery_lifecycle import refresh_affected_groceries

    load_database_catalog()
    init_smart_grocery(conn)

    requirements = calculate_requirements(conn, meal_id)

    quantities = {
        row["id"]: row["quantity"]
        for row in conn.execute("""
            SELECT id, quantity
            FROM meal_ingredients
            WHERE meal_id = ?
        """, (meal_id,))
    }

    added = 0
    skipped = 0
    merged = 0

    for item in requirements:

        if item["id"] not in selected:
            continue

        key = item["ingredient_key"]
        name = item["canonical_name"]
        unit = item["unit"]
        amount = item["outstanding"]

        pending = [
            row for row in conn.execute("""
                SELECT c.*
                FROM grocery_contributions c
                JOIN list_items l ON l.id = c.grocery_id
                WHERE c.meal_id = ?
                AND l.completed = 0
                AND l.list_type = 'grocery'
            """, (meal_id,))
            if base_key(row["ingredient_key"]) == key
        ]

        if amount is None:
            amount = 0

        if (
            not item["covered"]
            and len(pending) == 1
            and pending[0]["canonical_name"] == name
            and pending[0]["unit"] == unit
            and math.isclose(
                pending[0]["amount"], amount,
                abs_tol=1e-9
            )
        ):
            skipped += 1
            continue

        affected = {
            row["grocery_id"] for row in pending
        }

        for row in pending:
            conn.execute("""
                DELETE FROM grocery_contributions
                WHERE id = ?
            """, (row["id"],))

        refresh_affected_groceries(conn, affected)

        if item["covered"]:
            skipped += 1
            continue

        storage_key = key
        counter = 1

        while conn.execute("""
            SELECT 1
            FROM grocery_contributions
            WHERE meal_id = ?
            AND ingredient_key = ?
        """, (meal_id, storage_key)).fetchone():

            storage_key = f"{key}|pending:{counter}"
            counter += 1

        existing = conn.execute("""
            SELECT DISTINCT l.id
            FROM list_items l
            JOIN grocery_contributions c
                ON c.grocery_id = l.id
            WHERE l.list_type = 'grocery'
            AND l.completed = 0
            AND c.canonical_name = ?
            AND c.unit = ?
            ORDER BY l.id
            LIMIT 1
        """, (name, unit)).fetchone()

        if existing:
            grocery_id = existing["id"]
            merged += 1
        else:
            grocery_id = conn.execute("""
                INSERT INTO list_items
                    (list_type, title, completed)
                VALUES ('grocery', ?, 0)
            """, (name.title(),)).lastrowid

        conn.execute("""
            INSERT INTO grocery_contributions (
                meal_id, ingredient_key, grocery_id,
                canonical_name, amount, unit,
                original_quantity
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            meal_id, storage_key, grocery_id,
            name, amount, unit,
            quantities[item["id"]]
        ))

        refresh_grocery_title(conn, grocery_id)
        added += 1

    return {
        "added": added,
        "skipped": skipped,
        "merged": merged
    }
