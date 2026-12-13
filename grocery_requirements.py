from collections import Counter, defaultdict

from ingredients import normalize_name, normalize_ingredient
from ingredient_aliases import canonical_shopping_name
from smart_grocery import init_smart_grocery
from grocery_ledger import init_purchase_ledger
from grocery_cleanup import init_purchase_history


def base_key(key):
    import re

    return re.sub(r"\|pending(?::\d+)?$", "", key)


def calculate_requirements(conn, meal_id):

    init_smart_grocery(conn)
    init_purchase_ledger(conn)
    init_purchase_history(conn)

    ingredients = conn.execute("""
        SELECT *
        FROM meal_ingredients
        WHERE meal_id = ?
        ORDER BY id
    """, (meal_id,)).fetchall()

    purchases = conn.execute("""
        SELECT ingredient_key, canonical_name,
               amount, unit
        FROM grocery_purchase_ledger
        WHERE meal_id = ?

        UNION ALL

        SELECT c.ingredient_key, c.canonical_name,
               c.amount, c.unit
        FROM grocery_contributions c
        JOIN list_items l ON l.id = c.grocery_id
        WHERE c.meal_id = ?
        AND l.completed = 1
        AND l.list_type = 'grocery'
        AND NOT EXISTS (
            SELECT 1
            FROM grocery_purchase_ledger p
            WHERE p.contribution_id = c.id
        )
    """, (meal_id, meal_id)).fetchall()

    pool = defaultdict(float)
    exact = defaultdict(float)
    known_keys = set()

    for row in purchases:

        name = canonical_shopping_name(
            row["canonical_name"]
        )

        key = base_key(row["ingredient_key"])
        group = (name, row["unit"])

        known_keys.add(key)

        if row["unit"] != "review":
            pool[group] += row["amount"]
            exact[(group, key)] += row["amount"]

    legacy = {
        base_key(row["ingredient_key"])
        for row in conn.execute("""
            SELECT ingredient_key
            FROM grocery_purchase_history
            WHERE meal_id = ?
        """, (meal_id,))
    } - known_keys

    occurrences = Counter()
    results = []

    for ingredient in ingredients:

        identity = normalize_name(ingredient["name"])
        quantity = ingredient["quantity"]

        signature = (
            identity + "|" +
            quantity.strip().casefold()
        )

        occurrences[signature] += 1

        key = signature + "|" + str(
            occurrences[signature]
        )

        name = canonical_shopping_name(identity)

        normalized = normalize_ingredient(
            name, quantity
        )

        if normalized:
            name, required, unit = normalized
            name = canonical_shopping_name(name)
        else:
            required = None
            unit = "review"

        results.append({
            "id": ingredient["id"],
            "ingredient_key": key,
            "canonical_name": name,
            "unit": unit,
            "required": required,
            "purchased": 0.0,
            "outstanding": required,
            "covered": False,
            "legacy": key in legacy
        })

    # Allocate exact matching purchases first.
    for item in results:

        key = item["ingredient_key"]

        if item["legacy"]:
            item["purchased"] = None
            item["outstanding"] = 0
            item["covered"] = True
            continue

        if item["unit"] == "review":
            if key in known_keys:
                item["covered"] = True
                item["outstanding"] = 0
            continue

        group = (
            item["canonical_name"],
            item["unit"]
        )

        credit = min(
            item["required"],
            exact[(group, key)],
            pool[group]
        )

        item["purchased"] += credit
        pool[group] -= credit

    # Allocate remaining purchases to compatible requirements.
    for item in results:

        if item["legacy"] or item["unit"] == "review":
            continue

        group = (
            item["canonical_name"],
            item["unit"]
        )

        needed = max(
            0,
            item["required"] - item["purchased"]
        )

        credit = min(needed, max(0, pool[group]))

        item["purchased"] += credit
        pool[group] -= credit

        item["outstanding"] = max(
            0,
            item["required"] - item["purchased"]
        )

        if item["outstanding"] < 1e-9:
            item["outstanding"] = 0

        item["covered"] = item["outstanding"] == 0

    return results
