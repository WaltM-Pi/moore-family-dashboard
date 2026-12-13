from datetime import date, timedelta

from smart_grocery import transfer_smart_ingredients


def transfer_week(conn, start):

    end = start + timedelta(days=6)

    meals = conn.execute("""
        SELECT id
        FROM meals
        WHERE meal_date BETWEEN ? AND ?
        ORDER BY meal_date
    """, (
        start.isoformat(),
        end.isoformat()
    )).fetchall()

    totals = {
        "meal_count": len(meals),
        "ingredient_count": 0,
        "added": 0,
        "skipped": 0,
        "merged": 0
    }

    for meal in meals:

        ingredients = conn.execute("""
            SELECT id
            FROM meal_ingredients
            WHERE meal_id = ?
            ORDER BY id
        """, (meal["id"],)).fetchall()

        selected = {
            ingredient["id"]
            for ingredient in ingredients
        }

        totals["ingredient_count"] += len(selected)

        if not selected:
            continue

        result = transfer_smart_ingredients(
            conn,
            meal["id"],
            selected
        )

        for key in ("added", "skipped", "merged"):
            totals[key] += result[key]

    return totals
