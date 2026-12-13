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
    from ingredients import load_database_catalog

    load_database_catalog()
    init_smart_grocery(conn)

    ingredients = conn.execute("""
        SELECT *
        FROM meal_ingredients
        WHERE meal_id = ?
        ORDER BY id
    """, (meal_id,)).fetchall()

    added = 0
    skipped = 0
    merged = 0

    occurrences = {}

    for ingredient in ingredients:
        name = ingredient["name"]
        quantity = ingredient["quantity"]

        canonical = normalize_name(name)

        signature = (
            canonical + "|" +
            quantity.strip().casefold()
        )

        occurrences[signature] = (
            occurrences.get(signature, 0) + 1
        )

        ingredient_key = (
            signature + "|" +
            str(occurrences[signature])
        )

        if ingredient["id"] not in selected:
            continue

        previous = conn.execute("""
            SELECT id
            FROM grocery_contributions
            WHERE meal_id = ?
            AND ingredient_key = ?
        """, (meal_id, ingredient_key)).fetchone()

        from grocery_cleanup import init_purchase_history

        init_purchase_history(conn)

        purchased = conn.execute("""
            SELECT 1
            FROM grocery_purchase_history
            WHERE meal_id = ?
            AND ingredient_key = ?
        """, (meal_id, ingredient_key)).fetchone()

        if previous or purchased:
            skipped += 1
            continue

        shopping_name = canonical_shopping_name(
            canonical
        )

        normalized = normalize_ingredient(
            shopping_name, quantity
        )

        if normalized:
            canonical, amount, unit = normalized
        else:
            canonical = shopping_name
            amount = 0
            unit = "review"

        canonical = canonical_shopping_name(canonical)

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
        """, (canonical, unit)).fetchone()

        if existing:
            grocery_id = existing["id"]
            merged += 1

        else:
            cursor = conn.execute("""
                INSERT INTO list_items
                (list_type, title, completed)
                VALUES ('grocery', ?, 0)
            """, (canonical.title(),))

            grocery_id = cursor.lastrowid

        conn.execute("""
            INSERT INTO grocery_contributions (
                meal_id,
                ingredient_key,
                grocery_id,
                canonical_name,
                amount,
                unit,
                original_quantity
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            meal_id,
            ingredient_key,
            grocery_id,
            canonical,
            amount,
            unit,
            quantity
        ))

        refresh_grocery_title(conn, grocery_id)

        added += 1

    return {
        "added": added,
        "skipped": skipped,
        "merged": merged
    }
