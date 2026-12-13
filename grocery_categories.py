from ingredient_aliases import canonical_shopping_name
import re


CATEGORY_ORDER = [
    "Vegetables",
    "Fruit",
    "Meat and poultry",
    "Seafood",
    "Dairy and eggs",
    "Bread and tortillas",
    "Grains and pasta",
    "Beans and legumes",
    "Canned and jarred goods",
    "Sauces and condiments",
    "Oils and vinegars",
    "Herbs and spices",
    "Baking",
    "Nuts and seeds",
    "Frozen foods",
    "Other"
]


COMMON_ALIASES = {
    "egg": "eggs",
    "black bean": "black beans",
    "sweet potato": "sweet potatoes",
    "tomato": "tomatoes",
    "hamburger bun": "hamburger buns",
    "tortilla": "tortillas",
    "small flour or corn tortillas": "tortillas"
}


CATEGORY_OVERRIDES = {
    "milk": "Dairy and eggs",
    "egg": "Dairy and eggs",
    "eggs": "Dairy and eggs",
    "lettuce": "Vegetables",
    "shredded lettuce": "Vegetables",
    "tortilla": "Bread and tortillas",
    "tortillas": "Bread and tortillas",
    "flour tortillas": "Bread and tortillas",
    "corn tortillas": "Bread and tortillas",
    "small flour or corn tortillas": "Bread and tortillas",
    "noodles": "Grains and pasta",
    "pasta sauce": "Sauces and condiments",
    "sugar": "Baking",
    "granulated sugar": "Baking",
    "ground cumin": "Herbs and spices",
    "cumin": "Herbs and spices",
    "cilantro": "Herbs and spices"
}


def clean_name(name):

    return " ".join(name.casefold().strip().split())


def load_category_lookup(conn):

    lookup = {}

    for name, category in conn.execute("""
        SELECT name, category
        FROM ingredient_catalog
    """):

        lookup[clean_name(name)] = category

    for alias, category in conn.execute("""
        SELECT a.alias, c.category
        FROM ingredient_aliases a
        JOIN ingredient_catalog c
            ON c.id = a.ingredient_id
    """):

        lookup[clean_name(alias)] = category

    # Make catalog categories available under shopping aliases.
    for name, category in list(lookup.items()):

        shopping_name = canonical_shopping_name(name)

        lookup.setdefault(shopping_name, category)

    return lookup


def classify_ingredient(name, lookup):

    name = clean_name(name)

    if name in CATEGORY_OVERRIDES:
        return CATEGORY_OVERRIDES[name]

    if name in lookup:
        return lookup[name]

    alias = COMMON_ALIASES.get(name, name)

    if alias in lookup:
        return lookup[alias]

    for candidate in [
        name + "s",
        name + "es",
        name.removesuffix("s")
    ]:

        if candidate in lookup:
            return lookup[candidate]

    return "Other"


def categorize_groceries(conn):

    lookup = load_category_lookup(conn)

    rows = conn.execute("""
        SELECT l.id, l.title, l.completed,
               MIN(c.canonical_name) AS ingredient_name
        FROM list_items l
        LEFT JOIN grocery_contributions c
            ON c.grocery_id = l.id
        WHERE l.list_type = 'grocery'
        GROUP BY l.id
        ORDER BY l.completed, l.id
    """).fetchall()

    results = []

    for row in rows:

        name = row["ingredient_name"]

        if not name:

            name = re.split(
                r"\s+[-–—]\s+",
                row["title"],
                maxsplit=1
            )[0]

        category = classify_ingredient(
            name, lookup
        )

        results.append({
            "id": row["id"],
            "title": row["title"],
            "completed": row["completed"],
            "category": category
        })

    return results
