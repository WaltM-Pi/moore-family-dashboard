import hashlib
import json
import re

from datetime import datetime, timezone

from eva_actions import validate_actions

from eva_recipe_actions import execute_recipe_schedule
from eva_generated_meals import execute_generated_meal

from grocery_edit import (
    merge_manual_grocery,
    save_grocery_override
)


def initialize_execution(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS eva_execution_history (
            execution_id TEXT PRIMARY KEY,
            fingerprint TEXT NOT NULL,
            result_json TEXT NOT NULL,
            executed_at TEXT NOT NULL
        )
    """)


def normalize_proposals(proposals):

    if not isinstance(proposals, list):

        raise ValueError("Invalid action proposals")

    raw = []

    for proposal in proposals:

        if not isinstance(proposal, dict):

            raise ValueError("Invalid action proposal")

        payload = proposal.get("payload")

        if not isinstance(payload, dict):

            raise ValueError("Invalid action payload")

        raw.append({
            **payload,
            "kind": proposal.get("kind")
        })

    actions = validate_actions(raw)

    if not actions:

        raise ValueError("No actions selected")

    return actions


def execute_grocery(conn, payload):

    item_id = merge_manual_grocery(
        conn,
        payload["title"],
        payload["quantity"],
        payload["unit"]
    )

    if item_id is not None:

        return {
            "id": item_id,
            "merged": True
        }

    cursor = conn.execute("""
        INSERT INTO list_items (
            list_type, title, completed
        )
        VALUES ('grocery', ?, 0)
    """, (payload["title"],))

    item_id = cursor.lastrowid

    save_grocery_override(
        conn,
        item_id,
        {
            "quantity": payload["quantity"],
            "unit": payload["unit"]
        }
    )

    return {
        "id": item_id,
        "merged": False
    }


def execute_todo(conn, payload):

    cursor = conn.execute("""
        INSERT INTO list_items (
            list_type, title, completed
        )
        VALUES ('todo', ?, 0)
    """, (payload["title"],))

    return {
        "id": cursor.lastrowid
    }


def execute_event(conn, payload):

    cursor = conn.execute("""
        INSERT INTO events (
            date,
            title,
            time,
            category,
            recurrence,
            milestone_year
        )
        VALUES (?, ?, ?, ?, 'none', NULL)
    """, (
        payload["date"],
        payload["title"],
        payload["time"],
        payload["category"]
    ))

    return {
        "id": cursor.lastrowid
    }


def execute_memory_save(conn, payload):

    from eva_memory import save_memory

    result = save_memory(
        conn,
        payload["title"],
        payload["category"]
    )

    return {
        "id": result["id"]
    }


def execute_memory_forget(conn, payload):

    from eva_memory import (
        initialize_memory,
        delete_memory
    )

    initialize_memory(conn)

    row = conn.execute("""
        SELECT content FROM eva_memories
        WHERE id = ?
    """, (payload["memory_id"],)).fetchone()

    if row is None:
        raise LookupError("Memory no longer exists")

    if row["content"] != payload["title"]:
        raise ValueError("Memory has changed. Ask EVA again.")

    delete_memory(conn, payload["memory_id"])

    return {
        "id": payload["memory_id"],
        "deleted": True
    }


def execute_batch(conn, execution_id, proposals):

    if (
        not isinstance(execution_id, str)
        or not re.fullmatch(
            r"[a-zA-Z0-9_-]{16,80}",
            execution_id
        )
    ):

        raise ValueError("Invalid execution ID")

    # The caller owns the transaction.

    if not conn.in_transaction:

        raise RuntimeError(
            "An active database transaction is required"
        )

    initialize_execution(conn)

    fingerprint = hashlib.sha256(
        json.dumps(
            proposals,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False
        ).encode("utf-8")
    ).hexdigest()

    existing = conn.execute("""
        SELECT fingerprint, result_json
        FROM eva_execution_history
        WHERE execution_id = ?
    """, (execution_id,)).fetchone()

    if existing:

        if existing["fingerprint"] != fingerprint:

            raise ValueError(
                "This execution ID was already used "
                "for different actions"
            )

        result = json.loads(existing["result_json"])

        result["replayed"] = True

        return result

    actions = normalize_proposals(proposals)

    handlers = {
        "grocery": execute_grocery,
        "todo": execute_todo,
        "event": execute_event,
        "memory_save": execute_memory_save,
        "memory_forget": execute_memory_forget,
        "recipe_schedule": execute_recipe_schedule,
        "generated_meal": execute_generated_meal
    }

    results = []

    for action in actions:

        kind = action["kind"]

        payload = action["payload"]

        saved = handlers[kind](conn, payload)

        results.append({
            "kind": kind,
            "title": payload["title"],
            **saved
        })

    result = {
        "success": True,
        "saved_count": len(results),
        "results": results,
        "replayed": False
    }

    conn.execute("""
        INSERT INTO eva_execution_history (
            execution_id,
            fingerprint,
            result_json,
            executed_at
        )
        VALUES (?, ?, ?, ?)
    """, (
        execution_id,
        fingerprint,
        json.dumps(result),
        datetime.now(timezone.utc).isoformat()
    ))

    return result
