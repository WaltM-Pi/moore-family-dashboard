# ========================================
# MOORE FAMILY HUB - ATLAS API
# ========================================

from flask import Blueprint, request, jsonify
from atlas_engine import respond


def create_atlas_blueprint(connection_factory, responder=respond):

    api = Blueprint("atlas_api", __name__)

    @api.post("/api/atlas/chat")
    def atlas_chat():

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            return jsonify(
                error="Invalid request"
            ), 400

        try:

            history = data.get("history", [])

            if not isinstance(history, list) or len(history) > 10:
                raise ValueError("Invalid conversation history")

            clean_history = []

            for entry in history:

                if not isinstance(entry, dict):
                    raise ValueError("Invalid history entry")

                role = entry.get("role")
                content = entry.get("content")

                if role not in ("user", "assistant"):
                    raise ValueError("Invalid history role")

                if not isinstance(content, str):
                    raise ValueError("Invalid history content")

                if len(content) > 3000:
                    raise ValueError("History content too long")

                clean_history.append({
                    "role": role,
                    "content": content
                })

            if responder is respond:
                result = responder(
                    data.get("message"),
                    connection_factory
                )
            else:
                result = responder(
                    data.get("message"),
                    connection_factory,
                    history=clean_history
                )

        except ValueError as error:

            return jsonify(
                error=str(error)
            ), 400

        response = jsonify(result)

        response.headers["Cache-Control"] = "no-store"

        return response

    return api
