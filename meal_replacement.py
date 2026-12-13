# ========================================
# MOORE FAMILY HUB - MEAL REPLACEMENT
# ========================================

import hashlib
import json
import re


def meal_fingerprint(conn, meal):

    ingredients = [
        dict(row)
        for row in conn.execute("""
            SELECT id, name, quantity
            FROM meal_ingredients
            WHERE meal_id = ?
            ORDER BY id
        """, (meal["id"],))
    ]

    state = {
        "id": meal["id"],
        "meal_date": meal["meal_date"],
        "title": meal["title"],
        "ingredients": ingredients
    }

    encoded = json.dumps(
        state,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":")
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def validate_replacement_token(token):

    if token is None:
        return None

    if (
        not isinstance(token, str)
        or re.fullmatch(r"[a-f0-9]{64}", token) is None
    ):

        raise ValueError("Invalid replacement token")

    return token


class StaleMealError(Exception):

    pass
