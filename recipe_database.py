# ========================================
# MOORE FAMILY HUB - RECIPE DATABASE
# ========================================


def initialize_recipe_database(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS recipes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            title TEXT NOT NULL,

            category TEXT NOT NULL DEFAULT 'Dinner',

            servings INTEGER NOT NULL DEFAULT 4
                CHECK(servings BETWEEN 1 AND 100),

            prep_time INTEGER NOT NULL DEFAULT 0
                CHECK(prep_time >= 0),

            cook_time INTEGER NOT NULL DEFAULT 0
                CHECK(cook_time >= 0),

            notes TEXT NOT NULL DEFAULT '',

            photo_path TEXT,

            favorite INTEGER NOT NULL DEFAULT 0
                CHECK(favorite IN (0, 1)),

            created_at TEXT NOT NULL
                DEFAULT CURRENT_TIMESTAMP,

            updated_at TEXT NOT NULL
                DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS recipe_ingredients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            recipe_id INTEGER NOT NULL,

            name TEXT NOT NULL,

            quantity REAL
                CHECK(quantity IS NULL OR quantity > 0),

            unit TEXT NOT NULL DEFAULT '',

            sort_order INTEGER NOT NULL,

            FOREIGN KEY(recipe_id)
                REFERENCES recipes(id)
                ON DELETE CASCADE
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS recipe_steps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            recipe_id INTEGER NOT NULL,

            step_number INTEGER NOT NULL,

            instruction TEXT NOT NULL,

            UNIQUE(recipe_id, step_number),

            FOREIGN KEY(recipe_id)
                REFERENCES recipes(id)
                ON DELETE CASCADE
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_recipe_ingredients_recipe
        ON recipe_ingredients(recipe_id)
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_recipe_steps_recipe
        ON recipe_steps(recipe_id)
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_recipes_title
        ON recipes(title COLLATE NOCASE)
    """)
