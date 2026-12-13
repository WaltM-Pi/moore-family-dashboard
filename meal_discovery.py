import sqlite3
from pathlib import Path

DATABASE = Path(__file__).resolve().parent / "dashboard.db"


def init_discovery():
    with sqlite3.connect(DATABASE) as conn:

        conn.execute("PRAGMA foreign_keys = ON")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS meal_suggestions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL UNIQUE COLLATE NOCASE,
                description TEXT NOT NULL,
                cuisine TEXT NOT NULL DEFAULT 'Other',
                protein TEXT NOT NULL DEFAULT 'Other',
                cooking_minutes INTEGER NOT NULL,
                image_path TEXT,
                source TEXT NOT NULL DEFAULT 'local',
                accepted_count INTEGER NOT NULL DEFAULT 0,
                skipped_count INTEGER NOT NULL DEFAULT 0,
                favorite INTEGER NOT NULL DEFAULT 0,
                excluded INTEGER NOT NULL DEFAULT 0,
                last_suggested TEXT,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS meal_preferences (
                preference TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)

        conn.executemany("""
            INSERT OR IGNORE INTO meal_preferences
            (preference, value)
            VALUES (?, ?)
        """, [
            ("default_servings", "3"),
            ("weekly_budget", "115"),
            ("excluded_proteins", ""),
            ("avoid_recent_meals", "true")
        ])

        print("Meal discovery database initialized.")


if __name__ == "__main__":
    init_discovery()
