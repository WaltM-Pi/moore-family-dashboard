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
    from grocery_requirements import (
        calculate_requirements,
        base_key
    )

    load_database_catalog()
    init_smart_grocery(conn)

    requirements = calculate_requirements(
        conn, meal_id
    )

    current = {
        item["ingredient_key"]: item
        for item in requirements
    }

    pending = conn.execute("""
        SELECT c.*, l.completed
        FROM grocery_contributions c
        LEFT JOIN list_items l
            ON l.id = c.grocery_id
        WHERE c.meal_id = ?
        AND (
            l.completed = 0
            OR l.id IS NULL
        )
    """, (meal_id,)).fetchall()

    selected = set()
    affected = set()
    replacements = Counter()

    for row in pending:

        key = base_key(row["ingredient_key"])

        if (
            key in current
            and row["completed"] == 0
        ):
            selected.add(current[key]["id"])
            continue

        affected.add(row["grocery_id"])

        if row["completed"] == 0:
            name = canonical_shopping_name(
                row["canonical_name"]
            )
            replacements[name] += 1

        conn.execute("""
            DELETE FROM grocery_contributions
            WHERE id = ?
        """, (row["id"],))

    refresh_affected_groceries(conn, affected)

    for item in requirements:

        if item["id"] in selected:
            continue

        name = item["canonical_name"]

        if replacements[name] > 0:

            selected.add(item["id"])
            replacements[name] -= 1

        elif (item["purchased"] or 0) > 0:

            selected.add(item["id"])

    if selected:

        transfer_smart_ingredients(
            conn, meal_id, list(selected)
        )


def clear_grocery_transfer_history(conn, grocery_id):

    from grocery_ledger import archive_grocery_purchase

    init_smart_grocery(conn)

    archive_grocery_purchase(conn, grocery_id)

    conn.execute("""
        DELETE FROM grocery_contributions
        WHERE grocery_id = ?
    """, (grocery_id,))
