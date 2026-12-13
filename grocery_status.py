from collections import Counter

from ingredients import normalize_name
from smart_grocery import init_smart_grocery


def ingredient_transfer_status(conn, meal_id, ingredients):

    init_smart_grocery(conn)

    rows = conn.execute("""
        SELECT c.ingredient_key, l.completed
        FROM grocery_contributions c
        JOIN list_items l
            ON l.id = c.grocery_id
        WHERE c.meal_id = ?
        AND l.list_type = 'grocery'
    """, (meal_id,)).fetchall()

    transferred = {
        row["ingredient_key"]: row["completed"]
        for row in rows
    }

    from grocery_cleanup import init_purchase_history

    init_purchase_history(conn)

    purchased = conn.execute("""
        SELECT ingredient_key
        FROM grocery_purchase_history
        WHERE meal_id = ?
    """, (meal_id,)).fetchall()

    for row in purchased:
        transferred[row["ingredient_key"]] = 1

    occurrences = Counter()
    result = []

    for ingredient in ingredients:

        item = dict(ingredient)

        canonical = normalize_name(item["name"])

        signature = (
            canonical + "|" +
            item["quantity"].strip().casefold()
        )

        occurrences[signature] += 1

        key = (
            signature + "|" +
            str(occurrences[signature])
        )

        item["transferred"] = key in transferred

        item["purchased"] = (
            transferred.get(key) == 1
        )

        result.append(item)

    return result
