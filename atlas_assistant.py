from atlas_engine import respond
from atlas_cloud import cloud_respond
from eva_household import household_reply


def assistant_respond(message, connection_factory, history=None):

    if isinstance(message, str) and len(message) <= 3000:

        household = household_reply(
            message,
            connection_factory
        )

        if household is not None:

            return household

    local = respond(message, connection_factory)

    if local["intent"] != "unknown":
        return local

    cloud = cloud_respond(
        message,
        connection_factory,
        history=history
    )

    command = cloud.get("command", "")

    if command:

        try:

            interpreted = respond(
                command,
                connection_factory
            )

            if interpreted["intent"] != "unknown":

                interpreted["source"] = "cloud"

                interpreted["ai_requests"] = (
                    cloud["ai_requests"]
                )

                return interpreted

        except ValueError:
            pass

        return {
            "reply": (
                "I understood your request, but I "
                "cannot safely perform that action yet."
            ),
            "source": "cloud",
            "intent": "unsupported",
            "ai_requests": cloud["ai_requests"]
        }

    return {
        "reply": cloud["reply"],
        "source": "cloud",
        "intent": "conversation",
        "ai_requests": cloud["ai_requests"]
    }
