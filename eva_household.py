import re

from eva_context import household_context


def normalize(message):

    message = message.casefold().strip()

    message = re.sub(
        r"^(?:hey\s+)?(?:eva|atlas)[,\s]+",
        "",
        message
    )

    message = message.replace("’", "'")

    return message.rstrip("?!.")


def household_reply(message, connection_factory):

    text = normalize(message)

    groups = {
        "chores": {
            "what chores do we have today",
            "what chores do i have today",
            "what are today's chores",
            "show my chores",
            "show our chores",
            "what chores are left",
            "what chores are overdue",
            "how much housework is left"
        },
        "briefing": {
            "give me a daily briefing",
            "give me my daily briefing",
            "daily briefing",
            "household briefing",
            "what does today look like",
            "what's happening today"
        },
        "recipes": {
            "show my recipes",
            "show our recipes",
            "what recipes do we have",
            "what recipes have we saved"
        },
        "week": {
            "what's for dinner this week",
            "what is for dinner this week",
            "show our meal plan",
            "show my meal plan"
        }
    }

    intent = next(
        (
            name
            for name, phrases in groups.items()
            if text in phrases
        ),
        None
    )

    if intent is None:
        return None

    context = household_context(
        connection_factory
    )

    if intent == "chores":

        chores = context["chores"]

        if "overdue" in text:

            chores = [
                item for item in chores
                if item["overdue"]
            ]

        if not chores:

            reply = (
                "You're all caught up! "
                "There are no matching outstanding chores."
            )

        else:

            minutes = sum(
                item["estimated_minutes"]
                for item in chores
            )

            lines = [
                f"You have {len(chores)} outstanding "
                f"chores, totaling approximately {minutes} minutes."
            ]

            for item in chores:

                overdue = (
                    " — overdue"
                    if item["overdue"]
                    else ""
                )

                lines.append(
                    f'• {item["title"]} '
                    f'({item["estimated_minutes"]} min)'
                    f'{overdue}'
                )

            reply = "\n".join(lines)

    elif intent == "briefing":

        events = [
            event for event in context["calendar"]
            if event["date"] == context["today"]
        ]

        dinner = (
            context["tonight"]
            or "Nothing planned yet"
        )

        lines = [
            f'Here is your {context["weekday"]} household briefing.',
            f'Calendar events: {len(events)}',
            f'Outstanding chores: {len(context["chores"])}',
            f'Estimated housework: '
            f'{context["estimated_chore_minutes"]} minutes',
            f'Outstanding tasks: '
            f'{len(context["outstanding_tasks"])}',
            f'Grocery items remaining: '
            f'{len(context["groceries"])}',
            f'Tonight’s dinner: {dinner}'
        ]

        for event in events:

            lines.append(
                f'• {event["title"]} — '
                f'{event["time"] or "All day"}'
            )

        reply = "\n".join(lines)

    elif intent == "recipes":

        recipes = context["saved_recipes"]

        if not recipes:

            reply = (
                "Your recipe book is empty right now."
            )

        else:

            lines = ["Here are your saved recipes:"]

            for recipe in recipes:

                favorite = (
                    " — favorite"
                    if recipe["favorite"]
                    else ""
                )

                lines.append(
                    f'• {recipe["title"]}'
                    f'{favorite}'
                )

            reply = "\n".join(lines)

    else:

        from datetime import date, timedelta

        today = date.fromisoformat(
            context["today"]
        )

        end = today + timedelta(
            days=6 - today.weekday()
        )

        meals = [
            item for item in context["meals"]
            if item["date"] <= end.isoformat()
        ]

        if not meals:

            reply = (
                "There are no dinners planned "
                "for the remainder of this week."
            )

        else:

            lines = ["Here is your remaining weekly meal plan:"]

            for meal in meals:

                day = date.fromisoformat(
                    meal["date"]
                ).strftime("%A")

                lines.append(
                    f'• {day}: {meal["title"]}'
                )

            reply = "\n".join(lines)

    return {
        "reply": reply,
        "source": "local",
        "intent": f"household_{intent}"
    }
