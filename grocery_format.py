from fractions import Fraction
import re


FRACTIONS = {
    "1/2": "½",
    "1/3": "⅓",
    "2/3": "⅔",
    "1/4": "¼",
    "3/4": "¾",
    "1/8": "⅛",
    "3/8": "⅜",
    "5/8": "⅝",
    "7/8": "⅞"
}


def format_number(amount):

    fraction = Fraction(amount).limit_denominator(8)

    if abs(float(fraction) - amount) > 0.00001:
        return f"{amount:.2f}".rstrip("0").rstrip(".")

    whole = fraction.numerator // fraction.denominator
    remainder = fraction - whole

    if not remainder:
        return str(whole)

    symbol = FRACTIONS.get(str(remainder))

    if symbol:
        return (str(whole) if whole else "") + symbol

    return f"{amount:.2f}".rstrip("0").rstrip(".")


def format_measurement(amount, unit):

    if unit == "each":
        return format_number(amount)

    count_units = {
        "clove": "cloves",
        "slice": "slices",
        "leaf": "leaves",
        "head": "heads",
        "stalk": "stalks",
        "sprig": "sprigs",
        "bunch": "bunches",
        "can": "cans",
        "packet": "packets",
        "package": "packages",
        "bag": "bags",
        "box": "boxes",
        "bottle": "bottles",
        "jar": "jars",
        "stick": "sticks"
    }

    if unit in count_units:

        label = (
            count_units[unit]
            if amount > 1
            else unit
        )

        return f"{format_number(amount)} {label}"


    if unit == "oz" and amount >= 16:

        pounds = amount / 16

        label = "lb" if pounds <= 1 else "lbs"

        return f"{format_number(pounds)} {label}"

    if unit == "cup":

        if amount < 1/16:
            amount *= 48
            unit = "tsp"

        elif amount < 1/4:
            amount *= 16
            unit = "tbsp"

        else:
            unit = "cup" if amount <= 1 else "cups"

    return f"{format_number(amount)} {unit}"


def format_package(text):

    def convert(match):

        amount = float(match.group(1))

        if amount >= 16:
            return f"{format_number(amount / 16)} lb"

        return format_measurement(amount, "oz")

    return re.sub(
        r"(\d+(?:\.\d+)?)\s+oz\b",
        convert,
        text
    )


def format_grocery_title(name, total, unit, purchase):

    needed = format_measurement(total, unit)

    if name in {
        "ground beef",
        "ground turkey",
        "ground pork"
    } and unit == "oz":

        pounds = total / 16
        label = "lb" if pounds <= 1 else "lbs"

        return (
            f"{name.title()} - "
            f"{format_number(pounds)} {label}"
        )

    if "review package size" in purchase:

        return f"{name.title()} - {needed}"

    purchase = format_package(purchase)

    return (
        f"{name.title()} - {purchase}"
        f" (need {needed})"
    )
