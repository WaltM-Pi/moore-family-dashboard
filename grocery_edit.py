import math
import re

from grocery_format import format_number
from smart_grocery import init_smart_grocery


# Unit: (measurement family, conversion to base unit)
UNITS = {
    "oz": ("weight", 1),
    "lb": ("weight", 16),
    "g": ("weight", 1/28.349523125),
    "kg": ("weight", 1000/28.349523125),

    "cup": ("volume", 1),
    "tbsp": ("volume", 1/16),
    "tsp": ("volume", 1/48),
    "ml": ("volume", 1/236.5882365),
    "l": ("volume", 1000/236.5882365),
    "fl oz": ("volume", 1/8)
}

for unit in [
    "each", "clove", "slice", "leaf",
    "head", "stalk", "sprig", "bunch",
    "can", "packet", "package", "bag",
    "box", "bottle", "jar", "stick",
    "small", "medium", "large"
]:
    UNITS[unit] = (unit, 1)


def init_grocery_edits(conn):

    init_smart_grocery(conn)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS grocery_overrides (
            grocery_id INTEGER PRIMARY KEY,
            quantity REAL NOT NULL CHECK(quantity > 0),
            unit TEXT NOT NULL,
            FOREIGN KEY(grocery_id)
                REFERENCES list_items(id)
                ON DELETE CASCADE
        )
    """)


def compatible_units(unit):

    if unit not in UNITS:
        return []

    family = UNITS[unit][0]

    return [
        name for name, info in UNITS.items()
        if info[0] == family
    ]


def convert_quantity(amount, source, target):

    if target not in compatible_units(source):
        raise ValueError("Incompatible measurement units")

    return (
        amount * UNITS[source][1]
        / UNITS[target][1]
    )


def grocery_details(conn, item):

    init_grocery_edits(conn)

    item = dict(item)
    grocery_id = item["id"]

    rows = conn.execute("""
        SELECT canonical_name, amount, unit
        FROM grocery_contributions
        WHERE grocery_id = ?
    """, (grocery_id,)).fetchall()

    name = re.split(
        r"\s+[-–—]\s+", item["title"],
        maxsplit=1
    )[0]

    required = None
    unit = None

    if rows:

        name = rows[0]["canonical_name"].title()
        unit = rows[0]["unit"]

        if (
            unit in UNITS
            and all(
                row["unit"] == unit
                and row["canonical_name"]
                == rows[0]["canonical_name"]
                for row in rows
            )
        ):
            required = sum(
                row["amount"] for row in rows
            )
        else:
            unit = "review"

    available = (
        compatible_units(unit)
        if rows else list(UNITS)
    )

    override = conn.execute("""
        SELECT quantity, unit
        FROM grocery_overrides
        WHERE grocery_id = ?
    """, (grocery_id,)).fetchone()

    item.update({
        "base_title": item["title"],
        "ingredient_name": name,
        "recipe_amount": required,
        "recipe_unit": unit,
        "available_units": available,
        "override_active": False,
        "override_invalid": False,
        "shopping_quantity": required,
        "shopping_unit": unit
    })

    if override:

        quantity = override["quantity"]
        chosen_unit = override["unit"]

        valid = chosen_unit in available

        if valid and required is not None:

            converted = convert_quantity(
                quantity, chosen_unit, unit
            )

            valid = converted + 1e-8 >= required

        if valid:

            number = format_number(quantity)

            if number == "0":
                number = f"{quantity:.6g}"

            label = "" if chosen_unit == "each" else (
                " " + chosen_unit
            )

            item["title"] = (
                f"{name} - {number}{label}"
            )

            item["shopping_quantity"] = quantity
            item["shopping_unit"] = chosen_unit
            item["override_active"] = True

        else:
            item["override_invalid"] = True

    return item


def save_grocery_override(conn, grocery_id, data):

    init_grocery_edits(conn)

    item = conn.execute("""
        SELECT id, title, completed
        FROM list_items
        WHERE id = ?
        AND list_type = 'grocery'
    """, (grocery_id,)).fetchone()

    if item is None:
        raise LookupError("Grocery item not found")

    if item["completed"]:
        raise ValueError("Uncheck this item before editing")

    if data.get("reset") is True:

        conn.execute("""
            DELETE FROM grocery_overrides
            WHERE grocery_id = ?
        """, (grocery_id,))

        return grocery_details(conn, item)

    quantity = data.get("quantity")
    unit = data.get("unit")

    if (
        isinstance(quantity, bool)
        or not isinstance(quantity, (int, float))
        or not math.isfinite(quantity)
        or not 0 < quantity <= 1000000
    ):
        raise ValueError("Enter a valid positive quantity")

    details = grocery_details(conn, item)

    if (
        not isinstance(unit, str)
        or unit not in details["available_units"]
    ):
        raise ValueError("Incompatible measurement unit")

    required = details["recipe_amount"]

    if required is not None:

        converted = convert_quantity(
            quantity, unit, details["recipe_unit"]
        )

        if converted + 1e-8 < required:

            raise ValueError(
                "Shopping quantity cannot be below "
                "the recipe requirement"
            )

    conn.execute("""
        INSERT INTO grocery_overrides
            (grocery_id, quantity, unit)
        VALUES (?, ?, ?)
        ON CONFLICT(grocery_id)
        DO UPDATE SET
            quantity = excluded.quantity,
            unit = excluded.unit
    """, (grocery_id, quantity, unit))

    return grocery_details(conn, item)


# ========================================
# MANUAL GROCERY CONSOLIDATION
# ========================================

def merge_manual_grocery(conn, title, quantity, unit):

    from grocery_ledger import init_purchase_ledger

    if (
        isinstance(quantity, bool)
        or not isinstance(quantity, (int, float))
        or not 0 < quantity <= 1000000
        or not math.isfinite(quantity)
    ):
        raise ValueError("Enter a valid positive quantity")

    if not isinstance(unit, str) or unit not in UNITS:
        raise ValueError("Invalid measurement unit")

    init_grocery_edits(conn)
    init_purchase_ledger(conn)

    normalized = " ".join(title.casefold().split())

    candidates = conn.execute("""
        SELECT l.id, l.title,
               o.quantity, o.unit
        FROM list_items l
        JOIN grocery_overrides o
            ON o.grocery_id = l.id
        WHERE l.list_type = 'grocery'
        AND l.completed = 0
        AND NOT EXISTS (
            SELECT 1
            FROM grocery_contributions c
            WHERE c.grocery_id = l.id
        )
        AND NOT EXISTS (
            SELECT 1
            FROM grocery_purchase_ledger p
            WHERE p.grocery_id = l.id
        )
        ORDER BY l.id
    """).fetchall()

    for item in candidates:

        existing_name = " ".join(
            item["title"].casefold().split()
        )

        if existing_name != normalized:
            continue

        if item["unit"] not in compatible_units(unit):
            continue

        additional = convert_quantity(
            quantity,
            unit,
            item["unit"]
        )

        total = item["quantity"] + additional

        save_grocery_override(
            conn,
            item["id"],
            {
                "quantity": total,
                "unit": item["unit"]
            }
        )

        return item["id"]

    return None
