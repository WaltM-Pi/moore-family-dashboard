import math
import re
from fractions import Fraction

INGREDIENT_CATALOG = {
    "sour cream": {
        "aliases": ["sourcream"],
        "oz_per_cup": 8.5,
        "package_oz": 16,
        "package_type": "container"
    },
    "red kidney beans": {
        "aliases": ["kidney beans", "canned kidney beans",
                    "canned red kidney beans"],
        "cups_per_package": 1.5,
        "package_oz": 15,
        "package_type": "can"
    },
    "black beans": {
        "aliases": ["canned black beans"],
        "cups_per_package": 1.5,
        "package_oz": 15,
        "package_type": "can"
    },
    "ground turkey": {
        "aliases": ["turkey mince"],
        "package_oz": 16,
        "package_type": "package"
    },
    "ground beef": {
        "aliases": ["beef mince"],
        "package_oz": 16,
        "package_type": "package"
    },
    "shredded cheddar cheese": {
        "aliases": ["shredded cheddar"],
        "oz_per_cup": 4,
        "package_oz": 8,
        "package_type": "bag"
    },
    "all-purpose flour": {
        "aliases": ["all purpose flour"],
        "oz_per_cup": 4.25,
        "package_oz": 80,
        "package_type": "bag"
    },
    "butter": {
        "aliases": [],
        "oz_per_cup": 8,
        "package_oz": 16,
        "package_type": "box"
    }
}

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

UNITS = {
    "cups": ("cup", 1),
    "cup": ("cup", 1),
    "tbsp": ("cup", 1/16),
    "tablespoon": ("cup", 1/16),
    "tablespoons": ("cup", 1/16),
    "tsp": ("cup", 1/48),
    "teaspoon": ("cup", 1/48),
    "teaspoons": ("cup", 1/48),
    "oz": ("oz", 1),
    "ounce": ("oz", 1),
    "ounces": ("oz", 1),
    "lb": ("oz", 16),
    "lbs": ("oz", 16),
    "pound": ("oz", 16),
    "pounds": ("oz", 16),
    "g": ("oz", 1/28.3495),
    "gram": ("oz", 1/28.3495),
    "grams": ("oz", 1/28.3495),
    "kg": ("oz", 1000/28.3495)
}


def normalize_name(name):
    name = " ".join(name.casefold().strip().split())

    for canonical, info in INGREDIENT_CATALOG.items():
        if name == canonical or name in info["aliases"]:
            return canonical

    return name


from quantity_engine import parse_quantity


def normalize_ingredient(name, quantity):
    canonical = normalize_name(name)
    quantity_text = quantity.casefold().strip()

    info = INGREDIENT_CATALOG.get(canonical, {})

    if (
        "cups_per_package" in info
        and quantity_text.endswith(" drained")
    ):
        quantity_text = quantity_text.removesuffix(
            " drained"
        ).strip()

    parsed = parse_quantity(quantity_text)

    if parsed is None:
        return None

    amount, unit = parsed
    info = INGREDIENT_CATALOG.get(canonical, {})

    if "cups_per_package" in info:
        if unit not in ("cup", "can"):
            return None

    elif unit == "cup" and "oz_per_cup" in info:
        amount *= info["oz_per_cup"]
        unit = "oz"

    return canonical, amount, unit


def shopping_quantity(name, amount, unit):
    info = INGREDIENT_CATALOG.get(name)

    if not info:
        return f"{amount:.2f} {unit} (review package size)"

    if unit == "cup" and "cups_per_package" in info:
        packages = math.ceil(
            amount / info["cups_per_package"] - 1e-9
        )

    elif unit == "oz" and "package_oz" in info:
        if "cups_per_package" in info:
            return "Review drained weight"

        packages = math.ceil(
            amount / info["package_oz"] - 1e-9
        )

    else:
        return f"{amount:.2f} {unit} (review package size)"

    return (
        f"{packages} x {info['package_oz']} oz "
        f"{info['package_type']}"
    )


INGREDIENT_CATALOG.update({
    "shredded mozzarella cheese": {
        "aliases": ["shredded mozzarella"],
        "oz_per_cup": 4,
        "package_oz": 8,
        "package_type": "bag"
    },
    "cream cheese": {
        "aliases": [],
        "oz_per_cup": 8,
        "package_oz": 8,
        "package_type": "package"
    },
    "ricotta cheese": {
        "aliases": ["ricotta"],
        "oz_per_cup": 8.7,
        "package_oz": 15,
        "package_type": "container"
    },
    "pasta": {
        "aliases": ["dry pasta"],
        "package_oz": 16,
        "package_type": "box"
    },
    "spaghetti": {
        "aliases": ["dry spaghetti", "spaghetti noodles"],
        "package_oz": 16,
        "package_type": "box"
    },
    "lasagna noodles": {
        "aliases": ["lasagna pasta"],
        "package_oz": 16,
        "package_type": "box"
    },
    "white rice": {
        "aliases": ["uncooked white rice", "dry white rice"],
        "oz_per_cup": 6.5,
        "package_oz": 32,
        "package_type": "bag"
    },
    "diced tomatoes": {
        "aliases": ["canned diced tomatoes"],
        "cups_per_package": 1.75,
        "package_oz": 14.5,
        "package_type": "can"
    },
    "tomato paste": {
        "aliases": [],
        "oz_per_cup": 9,
        "package_oz": 6,
        "package_type": "can"
    },
    "pinto beans": {
        "aliases": ["canned pinto beans"],
        "cups_per_package": 1.5,
        "package_oz": 15,
        "package_type": "can"
    },
    "ground pork": {
        "aliases": ["pork mince"],
        "package_oz": 16,
        "package_type": "package"
    },
    "bacon": {
        "aliases": [],
        "package_oz": 16,
        "package_type": "package"
    },
    "granulated sugar": {
        "aliases": ["white sugar", "granulated white sugar"],
        "oz_per_cup": 7,
        "package_oz": 64,
        "package_type": "bag"
    }
})


def load_database_catalog():
    import sqlite3
    from pathlib import Path

    database = (
        Path(__file__).resolve().parent
        / "dashboard.db"
    )

    catalog = {}

    with sqlite3.connect(database) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT *
            FROM ingredient_catalog
        """).fetchall()

        for row in rows:
            aliases = conn.execute("""
                SELECT alias
                FROM ingredient_aliases
                WHERE ingredient_id = ?
            """, (row["id"],)).fetchall()

            info = {
                "aliases": [
                    alias["alias"]
                    for alias in aliases
                ]
            }

            fields = {
                "package_oz": (
                    row["package_size"]
                    if row["shopping_unit"] == "oz"
                    else None
                ),
                "package_type": row["package_type"],
                "oz_per_cup": row["oz_per_cup"],
                "cups_per_package": row["cups_per_package"]
            }

            for key, value in fields.items():
                if value is not None:
                    info[key] = value

            catalog[row["name"]] = info

    INGREDIENT_CATALOG.clear()
    INGREDIENT_CATALOG.update(catalog)

    return len(catalog)
