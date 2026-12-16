from atlas_engine import respond
from atlas_cloud import cloud_respond
from eva_household import household_reply
from eva_memory_commands import memory_reply

from eva_actions import (
    requires_cloud,
    validate_actions
)


def assistant_respond(message, connection_factory, history=None):

    if isinstance(message, str) and len(message) <= 3000:

        memory = memory_reply(
            message,
            connection_factory
        )

        if memory is not None:
            return memory

        household = household_reply(
            message,
            connection_factory
        )

        if household is not None:

            return household

    if not isinstance(message, str):
        raise ValueError("Invalid message")

    if not message.strip():
        raise ValueError("Message cannot be empty")

    if len(message) > 1000:
        raise ValueError("Message is too long")

    if not requires_cloud(message):

        local = respond(
            message,
            connection_factory
        )

        if local["intent"] != "unknown":
            return local

    cloud = cloud_respond(
        message,
        connection_factory,
        history=history
    )

    try:

        actions = validate_actions(
            cloud.get("actions", [])
        )

    except ValueError:

        return {
            "reply": (
                "I couldn't safely validate all of "
                "those requested changes. "
                "Nothing has been saved."
            ),
            "source": "cloud",
            "intent": "unsupported",
            "ai_requests": cloud["ai_requests"]
        }

    if actions:

        from eva_recipe_actions import bind_recipe_proposals

        try:

            actions = bind_recipe_proposals(
                actions,
                connection_factory
            )

            from eva_generated_meals import prepare_generated_meals

            actions = prepare_generated_meals(
                actions,
                connection_factory
            )

        except (ValueError, LookupError) as error:

            return {
                "reply": str(error)
                    + " Nothing has been saved.",
                "source": "cloud",
                "intent": "unsupported",
                "ai_requests": cloud["ai_requests"]
            }

        result = {
            "reply": cloud.get("reply") or (
                f"I have {len(actions)} changes "
                "ready for review."
            ),
            "source": "cloud",
            "intent": "action" if len(actions) == 1
                else "batch_action",
            "ai_requests": cloud["ai_requests"],
            "actions": actions
        }

        if any(
            item["kind"] == "generated_meal"
            for item in actions
        ):

            result["reply"] = (
                "Your meal proposals are ready. "
                "Review the recipes and approve the "
                "changes you want to save."
            )

        if len(actions) == 1:

            result["action"] = actions[0]

        else:

            result["reply"] += (
                "\\n\\nThese changes have not been saved. "
                "Multiple-action approval requires "
                "the upgraded EVA interface."
            )

        return result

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
