COMMON_INGREDIENT_ALIASES = {
    "egg": "eggs",
    "eggs": "eggs",
    "large egg": "eggs",
    "large eggs": "eggs",
    "extra large egg": "eggs",
    "extra large eggs": "eggs",

    "tomato": "tomatoes",
    "tomatoes": "tomatoes",

    "sweet potato": "sweet potatoes",
    "sweet potatoes": "sweet potatoes",

    "potato": "potatoes",
    "potatoes": "potatoes",

    "hamburger bun": "hamburger buns",
    "hamburger buns": "hamburger buns",

    "hot dog bun": "hot dog buns",
    "hot dog buns": "hot dog buns",

    "black bean": "black beans",
    "black beans": "black beans",

    "pinto bean": "pinto beans",
    "pinto beans": "pinto beans",

    "tortilla": "tortillas",
    "tortillas": "tortillas",

    "flour tortilla": "flour tortillas",
    "corn tortilla": "corn tortillas",

    "carrot": "carrots",
    "carrots": "carrots",

    "yellow onion": "yellow onions",
    "yellow onions": "yellow onions",

    "red onion": "red onions",
    "red onions": "red onions",

    "red bell pepper": "red bell peppers",
    "red bell peppers": "red bell peppers",

    "lime": "limes",
    "limes": "limes",

    "lemon": "lemons",
    "lemons": "lemons",

    "banana": "bananas",
    "bananas": "bananas",

    "ground cumin": "cumin",
    "cumin": "cumin",

    "sugar": "granulated sugar",
    "white sugar": "granulated sugar",

    "all purpose flour": "all-purpose flour",

    "beef mince": "ground beef",
    "turkey mince": "ground turkey",
    "pork mince": "ground pork",

    "shredded cheddar": "shredded cheddar cheese",
    "shredded mozzarella": "shredded mozzarella cheese"
}


def canonical_shopping_name(name):

    name = " ".join(
        name.casefold().strip().split()
    )

    return COMMON_INGREDIENT_ALIASES.get(
        name, name
    )
