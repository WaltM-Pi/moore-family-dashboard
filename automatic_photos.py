import re
import time
import sqlite3

from threading import Lock
from flask import Blueprint, jsonify

from meal_images import (
    DATABASE,
    SEARCH_OVERRIDES,
    search_photographs,
    save_meal_image,
    get_cached_image
)

photo_api = Blueprint("photo_api", __name__)

retrieval_lock = Lock()

RETRY_SECONDS = 86400

STOP_WORDS = {
    "homemade", "with", "and", "the",
    "style", "fresh", "easy", "creamy"
}


def words(value):
    return {
        word for word in re.findall(
            r"[a-z]+", value.lower()
        )
        if word not in STOP_WORDS
    }


def choose_candidate(title, candidates):

    query = SEARCH_OVERRIDES.get(title, title)
    required = words(query)

    if not required:
        return None

    matches = []

    for candidate in candidates:

        name = candidate["title"]

        available = words(
            name.removeprefix("File:")
        )

        if not required.issubset(available):
            continue

        score = len(required & available)

        if "vegetarian" in available and (
            required & {"beef", "pork", "turkey", "meaty"}
        ):
            continue

        if "raw" in available:
            continue

        sequence = re.search(
            r"(\d+)\s*of\s*(\d+)", name
        )

        if sequence:
            if sequence.group(1) == sequence.group(2):
                score += 3
            else:
                continue

        matches.append((score, candidate))

    if not matches:
        return None

    return max(matches, key=lambda item: item[0])[1]


def init_photo_attempts(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS meal_photo_attempts (
            meal_id INTEGER PRIMARY KEY,
            attempted_at REAL NOT NULL
        )
    """)

    conn.commit()


@photo_api.route(
    "/api/discovery/meals/<int:meal_id>/photo",
    methods=["POST"]
)
def retrieve_meal_photo(meal_id):

    with sqlite3.connect(DATABASE) as conn:

        init_photo_attempts(conn)

        meal = conn.execute("""
            SELECT title
            FROM meal_suggestions
            WHERE id = ? AND excluded = 0
        """, (meal_id,)).fetchone()

    if not meal:
        return jsonify({"status": "not_found"}), 404

    cached = get_cached_image(meal_id)

    if cached:
        return jsonify({
            "status": "cached",
            "photo": cached
        })

    if not retrieval_lock.acquire(blocking=False):
        return jsonify({"status": "busy"})

    try:

        with sqlite3.connect(DATABASE) as conn:

            previous = conn.execute("""
                SELECT attempted_at
                FROM meal_photo_attempts
                WHERE meal_id = ?
            """, (meal_id,)).fetchone()

            if previous and (
                time.time() - previous[0] < RETRY_SECONDS
            ):
                return jsonify({"status": "cooldown"})

            conn.execute("""
                INSERT INTO meal_photo_attempts
                    (meal_id, attempted_at)
                VALUES (?, ?)
                ON CONFLICT(meal_id)
                DO UPDATE SET
                    attempted_at = excluded.attempted_at
            """, (meal_id, time.time()))

        candidates = search_photographs(meal[0])

        candidate = choose_candidate(
            meal[0], candidates
        )

        if not candidate:
            return jsonify({"status": "no_match"})

        photo = save_meal_image(
            meal_id, candidate
        )

        return jsonify({
            "status": "downloaded",
            "photo": photo
        })

    except Exception as error:

        print("Photograph retrieval failed:", error)

        return jsonify({"status": "unavailable"})

    finally:

        retrieval_lock.release()
