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

    init_category_overrides(conn)

    overrides = dict(conn.execute("""
        SELECT grocery_id, category
        FROM grocery_category_overrides
    """).fetchall())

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
            "category": overrides.get(row["id"], category),
            "automatic_category": category,
            "available_categories": list(CATEGORY_ORDER),
            "ingredient_lookup_name": canonical_shopping_name(
                clean_name(name)
            ),
            "ai_eligible": (
                category == "Other"
                and clean_name(name) not in lookup
                and canonical_shopping_name(
                    clean_name(name)
                ) not in lookup
            ),
            "category_override": overrides.get(row["id"])
        })

    return results


def init_category_overrides(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS grocery_category_overrides (
            grocery_id INTEGER PRIMARY KEY,
            category TEXT NOT NULL,
            FOREIGN KEY(grocery_id)
                REFERENCES list_items(id)
                ON DELETE CASCADE
        )
    """)


def save_category_override(conn, grocery_id, category):

    init_category_overrides(conn)

    item = conn.execute("""
        SELECT completed FROM list_items
        WHERE id = ?
        AND list_type = 'grocery'
    """, (grocery_id,)).fetchone()

    if item is None:
        raise LookupError("Grocery item not found")

    if item["completed"]:
        raise ValueError("Uncheck this item before editing")

    if category is None:

        conn.execute("""
            DELETE FROM grocery_category_overrides
            WHERE grocery_id = ?
        """, (grocery_id,))

        return

    if (
        not isinstance(category, str)
        or category not in CATEGORY_ORDER
    ):
        raise ValueError("Invalid grocery category")

    conn.execute("""
        INSERT INTO grocery_category_overrides
            (grocery_id, category)
        VALUES (?, ?)
        ON CONFLICT(grocery_id)
        DO UPDATE SET category = excluded.category
    """, (grocery_id, category))
