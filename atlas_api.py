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

        from eva_proposals import sign_proposals

        actions = result.get("actions")

        if not actions and result.get("action"):

            actions = [result["action"]]

        if actions:

            result["proposal_token"] = sign_proposals(
                actions
            )

        response = jsonify(result)

        response.headers["Cache-Control"] = "no-store"

        return response

    @api.post("/api/atlas/execute")
    def execute_eva_actions():

        from contextlib import closing
        from eva_execution import execute_batch

        if not request.is_json:

            return jsonify(
                error="JSON required"
            ), 415

        if (
            request.content_length is None
            or request.content_length > 65536
        ):

            return jsonify(
                error="Invalid request size"
            ), 413

        # Same-origin browser requests only.

        origin = request.headers.get("Origin")

        trusted = {
            "https://raspberrypi.taildf0808.ts.net",
            "http://raspberrypi.local:5000"
        }

        if origin not in trusted:

            return jsonify(
                error="Untrusted origin"
            ), 403

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            return jsonify(
                error="Invalid execution request"
            ), 400

        if data.get("confirmed") is not True:

            return jsonify(
                error="Explicit confirmation required"
            ), 400

        try:

            with closing(connection_factory()) as conn:

                conn.execute("BEGIN IMMEDIATE")

                from eva_proposals import verify_proposals

                proposal_id = verify_proposals(
                    data.get("proposal_token"),
                    data.get("actions")
                )

                result = execute_batch(
                    conn,
                    proposal_id,
                    data.get("actions")
                )

                conn.commit()

        except (ValueError, LookupError) as error:

            return jsonify(
                error=str(error),
                success=False
            ), 400

        response = jsonify(result)

        response.headers["Cache-Control"] = "no-store"

        return response

    return api
