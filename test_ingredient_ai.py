import os
import json
import sqlite3
import tempfile

from pathlib import Path
from contextlib import closing
from unittest.mock import patch

import app as dashboard

with tempfile.TemporaryDirectory() as directory:

    database = Path(directory) / "test.db"

    def connect():

        conn = sqlite3.connect(database)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")

        return conn

    with closing(sqlite3.connect(
        "file:dashboard.db?mode=ro", uri=True
    )) as source:

        with closing(connect()) as target:
            source.backup(target)

    dashboard.get_db_connection = connect

    client = dashboard.app.test_client()

    name = "Unfamiliar Test Ingredient"

    response = client.post(
        "/api/lists/grocery",
        json={"title": name}
    )

    assert response.status_code == 201

    item_id = response.get_json()["id"]

    url = f"/api/groceries/{item_id}/identify"

    suggestion = {
        "category": "Sauces and condiments",
        "description": "Example cooking paste",
        "measurement": "Weight or volume",
        "packaging": "Package size varies by brand"
    }

    with patch.dict(os.environ, {
        "OPENAI_API_KEY": "mock-test-key"
    }), patch(
        "ingredient_ai.reserve_request",
        return_value=True
    ) as reserve, patch(
        "ingredient_ai.requests.post"
    ) as ai:

        ai.return_value.json.return_value = {
            "status": "completed",
            "output": [{
                "type": "message",
                "content": [{
                    "type": "output_text",
                    "text": json.dumps(suggestion)
                }]
            }]
        }

        response = client.post(
            url, json={"action": "suggest"}
        )

        assert response.status_code == 200
        assert response.get_json()["suggestion"] == suggestion

        print("PASS 1: AI suggestion generated")

        response = client.post(
            url, json={"action": "suggest"}
        )

        assert response.get_json()["cached"]
        assert ai.call_count == 1
        assert reserve.call_count == 1

        print("PASS 2: Cached suggestion avoids repeat charges")

        with closing(connect()) as conn:

            assert not conn.execute("""
                SELECT 1 FROM ingredient_catalog
                WHERE name = ?
            """, (name.casefold(),)).fetchone()

        print("PASS 3: Approval required before learning")

        response = client.post(
            url, json={"action": "approve"}
        )

        assert response.status_code == 200

        print("PASS 4: Ingredient approved")

        with closing(connect()) as conn:

            row = conn.execute("""
                SELECT *
                FROM ingredient_catalog
                WHERE name = ?
            """, (name.casefold(),)).fetchone()

            assert row["category"] == suggestion["category"]
            assert row["package_size"] is None
            assert row["oz_per_cup"] is None
            assert row["verification_status"] == "needs_review"

        print("PASS 5: No unverified measurements installed")

        items = client.get(
            "/api/lists/grocery"
        ).get_json()

        item = next(
            row for row in items
            if row["id"] == item_id
        )

        assert item["category"] == suggestion["category"]
        assert not item["ai_eligible"]

        print("PASS 6: Learned ingredient categorized correctly")

        response = client.post(
            url, json={"action": "suggest"}
        )

        assert response.status_code == 409
        assert ai.call_count == 1

        print("PASS 7: Recognized ingredient needs no AI request")

        with closing(connect()) as conn:

            assert conn.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0] == "ok"

            assert not conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

        print("PASS 8: Database integrity")

    print("\nALL 8 INGREDIENT AI TESTS PASSED")
    print("NO REAL API REQUESTS MADE")
    print("ORIGINAL DATABASE UNCHANGED")
