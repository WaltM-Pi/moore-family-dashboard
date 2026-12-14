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

            result = responder(
                data.get("message"),
                connection_factory
            )

        except ValueError as error:

            return jsonify(
                error=str(error)
            ), 400

        response = jsonify(result)

        response.headers["Cache-Control"] = "no-store"

        return response

    return api
