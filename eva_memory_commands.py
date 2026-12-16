import re

from contextlib import closing

from eva_memory import (
    memory_context,
    validate_memory
)


def memory_reply(message, connection_factory):

    if not isinstance(message, str):
        return None

    text = re.sub(
        r"^(?:hey\s+)?(?:eva|atlas)[,\s]+",
        "",
        message.strip(),
        flags=re.IGNORECASE
    )

    def reply(text, action=None):

        result = {
            "reply": text,
            "source": "local",
            "intent": "memory",
            "ai_requests": 0
        }

        if action:
            result["intent"] = "action"
            result["action"] = action

        return result

    remember = re.fullmatch(
        r"remember (?:that )?(.+)",
        text,
        re.IGNORECASE
    )

    if remember:

        content, category = validate_memory(
            remember.group(1).rstrip("."),
            "General"
        )

        action = {
            "kind": "memory_save",
            "description": f"Remember: {content}?",
            "payload": {
                "title": content,
                "category": category
            }
        }

        return reply(
            "I can remember that. Please approve "
            "the memory below.",
            action
        )

    forget = re.fullmatch(
        r"forget (?:that )?(.+)",
        text,
        re.IGNORECASE
    )

    if forget:

        content, _ = validate_memory(
            forget.group(1).rstrip("."),
            "General"
        )

        with closing(connection_factory()) as db:

            db.execute("PRAGMA query_only = ON")

            exists = db.execute("""
                SELECT 1 FROM sqlite_master
                WHERE type = 'table'
                  AND name = 'eva_memories'
            """).fetchone()

            item = None

            if exists:

                item = db.execute("""
                    SELECT id, content
                    FROM eva_memories
                    WHERE normalized = ?
                """, (
                    content.casefold(),
                )).fetchone()

        if item is None:

            return reply(
                "I couldn't find that exact memory. "
                "Open memory management to review "
                "and remove saved memories."
            )

        return reply(
            "I found that memory. Please approve "
            "its removal.",
            {
                "kind": "memory_forget",
                "description": (
                    f'Forget: {item["content"]}?'
                ),
                "payload": {
                    "title": item["content"],
                    "memory_id": item["id"]
                }
            }
        )

    if text.casefold().rstrip("?! .") in (
        "what do you remember about us",
        "what do you remember",
        "show your memories",
        "show household memories"
    ):

        with closing(connection_factory()) as db:

            db.execute("PRAGMA query_only = ON")

            memories = memory_context(db)

        if not memories:

            return reply(
                "I don't have any saved household "
                "memories yet."
            )

        lines = ["Here are my recent household memories:"]

        for item in memories:

            lines.append(
                f'• {item["content"]}'
            )

        return reply(
            "\n".join(lines)[:2800]
            + "\nOpen memory management for the full list."
        )

    return None
