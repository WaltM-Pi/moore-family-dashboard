import math
import re
from fractions import Fraction


UNICODE_FRACTIONS = {
    "½": "1/2",
    "⅓": "1/3",
    "⅔": "2/3",
    "¼": "1/4",
    "¾": "3/4",
    "⅛": "1/8",
    "⅜": "3/8",
    "⅝": "5/8",
    "⅞": "7/8"
}


UNITS = {}


def register(base, multiplier, aliases):

    for alias in aliases.split("|"):
        UNITS[alias] = (base, multiplier)


# Weight
register("oz", 1, "oz|ounce|ounces")
register("oz", 16, "lb|lbs|pound|pounds")
register("oz", 1/28.349523125, "g|gram|grams")
register("oz", 1000/28.349523125, "kg|kilogram|kilograms")

# Volume
register("cup", 1, "cup|cups")
register("cup", 1/16, "tbsp|tablespoon|tablespoons")
register("cup", 1/48, "tsp|teaspoon|teaspoons")
register("cup", 1/8, "fl oz|fluid ounce|fluid ounces")
register("cup", 1/236.5882365, "ml|milliliter|milliliters")
register("cup", 1000/236.5882365, "l|liter|liters")
register("cup", 2, "pint|pints")
register("cup", 4, "quart|quarts")
register("cup", 16, "gallon|gallons")

# Individual items
register("each", 1, "|each|item|items|piece|pieces")
register("each", 12, "dozen")

# Countable units
for unit in [
    "clove", "slice", "leaf", "head",
    "stalk", "sprig", "bunch", "can",
    "packet", "package", "bag", "box",
    "bottle", "jar", "stick"
]:

    plural = {
        "leaf": "leaves",
        "bunch": "bunches",
        "box": "boxes"
    }.get(unit, unit + "s")

    register(unit, 1, f"{unit}|{plural}")

# Ingredient sizes
register("small", 1, "small")
register("medium", 1, "medium")
register("large", 1, "large")


def parse_quantity(quantity):

    if not isinstance(quantity, str):
        return None

    text = quantity.casefold().strip()

    for symbol, fraction in UNICODE_FRACTIONS.items():
        text = text.replace(symbol, " " + fraction)

    text = " ".join(text.split())

    # Preserve package counts with approximate weights.
    text = re.sub(
        r"(?<=packet)\s*\(about [^)]+\)$",
        "",
        text
    )

    text = re.sub(
        r"(?<=packets)\s*\(about [^)]+\)$",
        "",
        text
    )

    match = re.fullmatch(
        r"(\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"
        r"\s*([a-z ]*)",
        text
    )

    if not match:
        return None

    number, unit = match.groups()
    unit = unit.strip()

    if unit not in UNITS:
        return None

    try:

        amount = sum(
            float(Fraction(part))
            for part in number.split()
        )

    except (ValueError, ZeroDivisionError, OverflowError):
        return None

    if not math.isfinite(amount) or amount <= 0:
        return None

    base, multiplier = UNITS[unit]

    result = amount * multiplier

    if not math.isfinite(result):
        return None

    return result, base
