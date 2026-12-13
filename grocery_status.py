from grocery_requirements import (
    calculate_requirements,
    base_key
)


def ingredient_transfer_status(conn, meal_id, ingredients):

    requirements = {
        item["id"]: item
        for item in calculate_requirements(conn, meal_id)
    }

    pending = {
        base_key(row["ingredient_key"])
        for row in conn.execute("""
            SELECT c.ingredient_key
            FROM grocery_contributions c
            JOIN list_items l ON l.id = c.grocery_id
            WHERE c.meal_id = ?
            AND l.list_type = 'grocery'
            AND l.completed = 0
        """, (meal_id,))
    }

    result = []

    for ingredient in ingredients:

        item = dict(ingredient)
        requirement = requirements[item["id"]]

        covered = requirement["covered"]

        item["transferred"] = (
            covered
            or requirement["ingredient_key"] in pending
        )

        item["purchased"] = covered

        item["purchased_amount"] = requirement["purchased"]
        item["outstanding_amount"] = requirement["outstanding"]
        item["required_amount"] = requirement["required"]
        item["measurement_unit"] = requirement["unit"]

        result.append(item)

    return result
