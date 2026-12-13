import sqlite3
from pathlib import Path
from ingredients import INGREDIENT_CATALOG

DATABASE = Path(__file__).resolve().parent / "dashboard.db"

SEED_DATA = {
    "Meat and poultry": """
        ground beef, ground turkey, ground pork,
        ground chicken, ground lamb, chicken breast,
        chicken thigh, chicken drumstick, chicken wing,
        whole chicken, turkey breast, turkey thigh,
        bacon, turkey bacon, pork chop, pork tenderloin,
        pork shoulder, pork belly, beef brisket,
        beef chuck roast, beef sirloin, ribeye steak,
        flank steak, skirt steak, beef tenderloin,
        beef stew meat, beef short ribs, pork ribs,
        breakfast sausage, Italian sausage, bratwurst,
        chorizo, smoked sausage, ham, deli turkey,
        deli ham, pepperoni, salami, Canadian bacon,
        lamb chop
    """,
    "Seafood": """
        salmon, tuna, cod, tilapia, haddock, halibut,
        trout, catfish, mahi mahi, flounder, snapper,
        shrimp, scallops, crab meat, lobster,
        mussels, clams, oysters, sardines,
        anchovies, canned tuna, canned salmon,
        imitation crab, calamari, pollock
    """,
    "Dairy and eggs": """
        whole milk, 2 percent milk, skim milk,
        almond milk, oat milk, soy milk,
        heavy cream, half and half, whipping cream,
        buttermilk, sour cream, cream cheese,
        cottage cheese, ricotta cheese, plain yogurt,
        Greek yogurt, vanilla yogurt, butter,
        unsalted butter, margarine, ghee,
        cheddar cheese, shredded cheddar cheese,
        mozzarella cheese, shredded mozzarella cheese,
        Parmesan cheese, grated Parmesan cheese,
        Monterey Jack cheese, pepper Jack cheese,
        Colby Jack cheese, Swiss cheese, provolone cheese,
        feta cheese, blue cheese, goat cheese,
        American cheese, queso fresco, large eggs,
        egg whites, condensed milk, evaporated milk
    """,
    "Vegetables": """
        yellow onion, white onion, red onion,
        sweet onion, green onion, shallot, garlic,
        russet potato, red potato, Yukon Gold potato,
        sweet potato, carrot, baby carrot, celery,
        broccoli, cauliflower, Brussels sprouts,
        green cabbage, red cabbage, Napa cabbage,
        spinach, baby spinach, kale, romaine lettuce,
        iceberg lettuce, arugula, mixed greens,
        cucumber, zucchini, yellow squash,
        butternut squash, acorn squash, spaghetti squash,
        green bell pepper, red bell pepper,
        yellow bell pepper, orange bell pepper,
        jalapeno pepper, poblano pepper, serrano pepper,
        tomato, Roma tomato, cherry tomato, grape tomato,
        asparagus, green beans, snow peas, snap peas,
        corn, white mushroom, cremini mushroom,
        portobello mushroom, eggplant, radish,
        beet, turnip, parsnip, leek, okra,
        artichoke, bok choy, collard greens,
        Swiss chard, avocado, fresh ginger
    """,
    "Fruit": """
        apple, Granny Smith apple, Honeycrisp apple,
        banana, orange, mandarin orange, clementine,
        lemon, lime, grapefruit, strawberry,
        blueberry, raspberry, blackberry,
        cranberry, red grapes, green grapes,
        pineapple, mango, papaya, peach,
        nectarine, plum, pear, watermelon,
        cantaloupe, honeydew melon, kiwi,
        pomegranate, cherry, apricot, fig,
        dates, raisins, dried cranberries,
        dried apricots, coconut, passion fruit,
        dragon fruit, plantain
    """,
    "Grains and pasta": """
        white rice, brown rice, jasmine rice,
        basmati rice, wild rice, Arborio rice,
        instant rice, quinoa, couscous, barley,
        bulgur wheat, farro, rolled oats,
        quick oats, steel cut oats, grits,
        cornmeal, pasta, spaghetti, linguine,
        fettuccine, angel hair pasta, penne,
        rigatoni, rotini, elbow macaroni,
        lasagna noodles, egg noodles, orzo,
        bow tie pasta, ziti, ramen noodles,
        rice noodles, gnocchi, tortellini,
        ravioli
    """,
    "Canned and jarred goods": """
        diced tomatoes, crushed tomatoes,
        whole peeled tomatoes, tomato sauce,
        tomato paste, fire roasted tomatoes,
        canned corn, creamed corn, canned green beans,
        canned peas, canned carrots, canned mushrooms,
        canned pumpkin, canned sweet potato,
        canned pineapple, canned peaches,
        canned pears, applesauce, chicken broth,
        beef broth, vegetable broth, chicken stock,
        beef stock, vegetable stock, bone broth,
        cream of chicken soup, cream of mushroom soup,
        tomato soup, coconut milk, coconut cream,
        marinara sauce, Alfredo sauce, pizza sauce,
        salsa, salsa verde, enchilada sauce,
        green chilies, chipotle peppers in adobo,
        roasted red peppers, artichoke hearts,
        hearts of palm, black olives, green olives,
        capers, dill pickles, sweet pickles,
        sauerkraut, water chestnuts, bamboo shoots,
        canned chili
    """,
    "Beans and legumes": """
        red kidney beans, black beans, pinto beans,
        navy beans, great northern beans,
        cannellini beans, chickpeas, butter beans,
        lima beans, black eyed peas, baked beans,
        refried beans, dry kidney beans,
        dry black beans, dry pinto beans,
        dry navy beans, dry chickpeas,
        dry great northern beans, dry lima beans,
        green lentils, red lentils, brown lentils,
        split peas, edamame, tofu, tempeh
    """,
    "Baking": """
        all-purpose flour, bread flour, cake flour,
        self rising flour, whole wheat flour,
        almond flour, coconut flour, oat flour,
        rice flour, cornstarch, potato starch,
        tapioca starch, granulated sugar,
        brown sugar, dark brown sugar,
        powdered sugar, baking powder, baking soda,
        active dry yeast, instant yeast,
        vanilla extract, almond extract,
        cocoa powder, chocolate chips,
        white chocolate chips, dark chocolate,
        milk chocolate, baking chocolate,
        cream of tartar, gelatin, molasses,
        corn syrup, honey, maple syrup,
        shredded coconut
    """,
    "Herbs and spices": """
        salt, kosher salt, sea salt, black pepper,
        white pepper, garlic powder, onion powder,
        paprika, smoked paprika, chili powder,
        cayenne pepper, cumin, coriander,
        turmeric, ground ginger, cinnamon,
        nutmeg, cloves, allspice, cardamom,
        ground mustard, oregano, basil, thyme,
        rosemary, sage, parsley, dill,
        tarragon, marjoram, bay leaf,
        red pepper flakes, Italian seasoning,
        taco seasoning, Cajun seasoning,
        poultry seasoning, steak seasoning,
        lemon pepper, curry powder, garam masala,
        ranch seasoning, seasoned salt,
        celery salt, celery seed, fennel seed,
        mustard seed, sesame seed, poppy seed,
        caraway seed, star anise, saffron,
        Chinese five spice, everything bagel seasoning,
        fresh basil, fresh cilantro, fresh parsley,
        fresh dill, fresh rosemary, fresh thyme,
        fresh mint
    """,
    "Sauces and condiments": """
        ketchup, yellow mustard, Dijon mustard,
        honey mustard, spicy brown mustard,
        mayonnaise, light mayonnaise, barbecue sauce,
        hot sauce, sriracha, buffalo sauce,
        Worcestershire sauce, soy sauce,
        low sodium soy sauce, tamari,
        teriyaki sauce, oyster sauce, fish sauce,
        hoisin sauce, sweet chili sauce,
        steak sauce, cocktail sauce, tartar sauce,
        ranch dressing, Italian dressing,
        Caesar dressing, balsamic dressing,
        French dressing, blue cheese dressing,
        thousand island dressing, relish,
        horseradish, pesto, hummus, guacamole,
        peanut butter, almond butter, strawberry jam,
        grape jelly, raspberry preserves,
        orange marmalade, apple butter,
        tahini, miso paste, chili garlic sauce
    """,
    "Oils and vinegars": """
        olive oil, extra virgin olive oil,
        vegetable oil, canola oil, avocado oil,
        coconut oil, sesame oil, toasted sesame oil,
        peanut oil, sunflower oil, grapeseed oil,
        corn oil, cooking spray, white vinegar,
        apple cider vinegar, red wine vinegar,
        white wine vinegar, balsamic vinegar,
        rice vinegar, malt vinegar
    """,
    "Frozen foods": """
        frozen broccoli, frozen cauliflower,
        frozen mixed vegetables, frozen peas,
        frozen corn, frozen green beans,
        frozen spinach, frozen carrots,
        frozen Brussels sprouts, frozen peppers,
        frozen onions, frozen stir fry vegetables,
        frozen blueberries, frozen strawberries,
        frozen raspberries, frozen mixed berries,
        frozen mango, frozen pineapple,
        frozen hash browns, frozen french fries,
        frozen tater tots, frozen pizza,
        frozen meatballs, frozen chicken nuggets,
        frozen chicken tenders, frozen fish sticks,
        frozen shrimp, frozen waffles,
        frozen pancakes, ice cream
    """,
    "Nuts and seeds": """
        almonds, walnuts, pecans, cashews,
        peanuts, pistachios, macadamia nuts,
        hazelnuts, Brazil nuts, pine nuts,
        sunflower seeds, pumpkin seeds,
        chia seeds, flaxseed, hemp seeds,
        sliced almonds, slivered almonds,
        chopped walnuts, chopped pecans,
        mixed nuts
    """,
    "Bread and tortillas": """
        white bread, wheat bread, sourdough bread,
        rye bread, French bread, Italian bread,
        hamburger buns, hot dog buns, dinner rolls,
        Hawaiian rolls, English muffins, bagels,
        pita bread, naan bread, flour tortillas,
        corn tortillas, taco shells, breadcrumbs,
        panko breadcrumbs, croutons, biscuits,
        crescent rolls, puff pastry, pie crust,
        pizza dough
    """
}


def initialize_database():
    with sqlite3.connect(DATABASE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ingredient_catalog (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                category TEXT NOT NULL,
                shopping_unit TEXT,
                package_size REAL,
                package_type TEXT,
                oz_per_cup REAL,
                cups_per_package REAL,
                count_per_package REAL,
                verification_status TEXT NOT NULL
                    DEFAULT 'needs_review'
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS ingredient_aliases (
                alias TEXT PRIMARY KEY COLLATE NOCASE,
                ingredient_id INTEGER NOT NULL,
                FOREIGN KEY (ingredient_id)
                    REFERENCES ingredient_catalog(id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("PRAGMA foreign_keys = ON")

        for category, names in SEED_DATA.items():
            for name in names.split(","):
                name = " ".join(name.strip().lower().split())

                if not name:
                    continue

                conn.execute("""
                    INSERT OR IGNORE INTO ingredient_catalog
                    (name, category)
                    VALUES (?, ?)
                """, (name, category))

        for name, info in INGREDIENT_CATALOG.items():
            conn.execute("""
                INSERT OR IGNORE INTO ingredient_catalog
                (name, category)
                VALUES (?, 'Other')
            """, (name,))

            conn.execute("""
                UPDATE ingredient_catalog
                SET shopping_unit = 'oz',
                    package_size = ?,
                    package_type = ?,
                    oz_per_cup = ?,
                    cups_per_package = ?,
                    verification_status = 'estimated'
                WHERE name = ?
                AND verification_status = 'needs_review'
            """, (
                info.get("package_oz"),
                info.get("package_type"),
                info.get("oz_per_cup"),
                info.get("cups_per_package"),
                name
            ))

            ingredient_id = conn.execute("""
                SELECT id FROM ingredient_catalog
                WHERE name = ?
            """, (name,)).fetchone()[0]

            for alias in info.get("aliases", []):
                conn.execute("""
                    INSERT OR IGNORE INTO ingredient_aliases
                    (alias, ingredient_id)
                    VALUES (?, ?)
                """, (alias, ingredient_id))

        total = conn.execute("""
            SELECT COUNT(*) FROM ingredient_catalog
        """).fetchone()[0]

        print(f"Ingredient database initialized: {total} ingredients")


if __name__ == "__main__":
    initialize_database()
