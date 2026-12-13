# ========================================
# MOORE FAMILY HUB - RECIPE SCALING ENGINE
# ========================================

import math

from fractions import Fraction
from grocery_format import FRACTIONS
from quantity_engine import UNITS


MIN_SERVINGS = 1
MAX_SERVINGS = 100


def validate_servings(value):

    if type(value) is not int:
        raise ValueError("Servings must be a whole number")

    if not MIN_SERVINGS <= value <= MAX_SERVINGS:
        raise ValueError("Servings must be between 1 and 100")

    return value


def scaling_multiplier(original, desired):

    validate_servings(original)
    validate_servings(desired)

    return Fraction(desired, original)


def format_recipe_number(amount):

    if not isinstance(amount, Fraction):
        amount = Fraction(str(amount))

    whole = amount.numerator // amount.denominator

    remainder = amount - whole

    if not remainder:
        return str(whole)

    symbol = FRACTIONS.get(str(remainder))

    if symbol:
        return (str(whole) if whole else "") + symbol

    # Preserve uncommon fractions without rounding.

    fraction = (
        f"{remainder.numerator}/{remainder.denominator}"
    )

    if len(fraction) <= 9:

        return (
            f"{whole} {fraction}"
            if whole else fraction
        )

    # Long fractions receive a readable approximation.

    return f"≈{float(amount):.6g}"


def scale_ingredient(ingredient, multiplier):

    result = dict(ingredient)

    quantity = ingredient.get("quantity")

    unit = ingredient.get("unit", "").strip()

    result["original_quantity"] = quantity

    result["recognized_unit"] = unit.casefold() in UNITS

    if quantity is None:

        result["quantity"] = None
        result["exact_quantity"] = None
        result["display_quantity"] = unit

        return result

    if (
        type(quantity) not in (int, float)
        or not math.isfinite(quantity)
        or quantity <= 0
    ):
        raise ValueError("Invalid ingredient quantity")

    scaled = Fraction(str(quantity)) * multiplier

    numeric = float(scaled)

    if not math.isfinite(numeric) or numeric <= 0:
        raise ValueError("Scaled quantity is out of range")

    result["quantity"] = numeric

    result["exact_quantity"] = str(scaled)

    result["display_quantity"] = " ".join(
        part for part in [
            format_recipe_number(scaled),
            unit
        ]
        if part
    )

    return result


def scale_recipe(recipe, desired_servings):

    original_servings = recipe["servings"]

    multiplier = scaling_multiplier(
        original_servings,
        desired_servings
    )

    result = dict(recipe)

    result["original_servings"] = original_servings

    result["servings"] = desired_servings

    result["multiplier"] = float(multiplier)

    result["ingredients"] = [
        scale_ingredient(ingredient, multiplier)
        for ingredient in recipe["ingredients"]
    ]

    return result
