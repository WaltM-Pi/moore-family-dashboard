from ingredient_aliases import canonical_shopping_name
from collections import Counter

from ingredients import normalize_name

from smart_grocery import (
    init_smart_grocery,
    refresh_grocery_title,
    transfer_smart_ingredients
)


def refresh_affected_groceries(conn, grocery_ids):

    for grocery_id in grocery_ids:

        if grocery_id is None:
            continue

        item = conn.execute("""
            SELECT id, completed
            FROM list_items
            WHERE id = ?
            AND list_type = 'grocery'
        """, (grocery_id,)).fetchone()

        if not item or item["completed"]:
            continue

        remaining = conn.execute("""
            SELECT COUNT(*)
            FROM grocery_contributions
            WHERE grocery_id = ?
        """, (grocery_id,)).fetchone()[0]

        if remaining:

            refresh_grocery_title(conn, grocery_id)

        else:

            conn.execute("""
                DELETE FROM list_items
                WHERE id = ?
                AND list_type = 'grocery'
                AND completed = 0
            """, (grocery_id,))


def remove_meal_contributions(conn, meal_id):

    from grocery_cleanup import init_purchase_history

    init_smart_grocery(conn)
    init_purchase_history(conn)

    conn.execute("""
        DELETE FROM grocery_purchase_history
        WHERE meal_id = ?
    """, (meal_id,))

    rows = conn.execute("""
        SELECT c.id, c.grocery_id
        FROM grocery_contributions c
        LEFT JOIN list_items l
            ON l.id = c.grocery_id
        WHERE c.meal_id = ?
        AND (
            l.completed = 0
            OR l.id IS NULL
        )
    """, (meal_id,)).fetchall()

    affected = {
        row["grocery_id"] for row in rows
    }

    conn.executemany("""
        DELETE FROM grocery_contributions
        WHERE id = ?
    """, [(row["id"],) for row in rows])

    refresh_affected_groceries(conn, affected)

    return len(rows)


def reconcile_meal_contributions(conn, meal_id):

    from ingredients import load_database_catalog

    load_database_catalog()
    init_smart_grocery(conn)

    ingredients = conn.execute("""
        SELECT id, name, quantity
        FROM meal_ingredients
        WHERE meal_id = ?
        ORDER BY id
    """, (meal_id,)).fetchall()

    occurrences = Counter()
    current = {}

    for ingredient in ingredients:

        canonical = normalize_name(
            ingredient["name"]
        )

        signature = (
            canonical + "|" +
            ingredient["quantity"].strip().casefold()
        )

        occurrences[signature] += 1

        key = (
            signature + "|" +
            str(occurrences[signature])
        )

        current[key] = ingredient["id"]

    previous = conn.execute("""
        SELECT c.*, l.completed
        FROM grocery_contributions c
        LEFT JOIN list_items l
            ON l.id = c.grocery_id
        WHERE c.meal_id = ?
    """, (meal_id,)).fetchall()

    existing_keys = set()
    affected = set()
    purchased_keys = set()

    for row in previous:

        key = row["ingredient_key"]

        if row["completed"] == 1:

            purchased_keys.add(key)
            existing_keys.add(key)
            continue

        if (
            key in current
            and row["grocery_id"] is not None
        ):
            existing_keys.add(key)
            continue

        if row["grocery_id"] is not None:
            affected.add(row["grocery_id"])

        conn.execute("""
            DELETE FROM grocery_contributions
            WHERE id = ?
        """, (row["id"],))

    refresh_affected_groceries(conn, affected)

    selected = [
        ingredient_id
        for key, ingredient_id in current.items()
        if key not in existing_keys
        and key not in purchased_keys
    ]

    if selected:

        transfer_smart_ingredients(
            conn, meal_id, selected
        )


def clear_grocery_transfer_history(conn, grocery_id):

    from grocery_ledger import archive_grocery_purchase

    init_smart_grocery(conn)

    archive_grocery_purchase(conn, grocery_id)

    conn.execute("""
        DELETE FROM grocery_contributions
        WHERE grocery_id = ?
    """, (grocery_id,))
