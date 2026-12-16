(() => {

    function createSchedulingControls(recipe, scaling) {

        const section = document.createElement("section");

        section.className = "rv-scheduling overview-section";

        section.innerHTML = `
            <h2>Schedule dinner</h2>

            <p class="muted rv-schedule-summary"></p>

            <label>
                Dinner date
                <input type="date"
                       class="rv-schedule-date"
                       required>
            </label>

            <label class="rv-grocery-option">
                <input type="checkbox"
                       class="rv-generate-groceries">

                <span>
                    <strong>Automatically add groceries</strong>
                    <small>
                        Matching ingredients will be consolidated.
                    </small>
                </span>
            </label>

            <button type="button"
                    class="mv-primary rv-schedule-submit">
                Schedule dinner
            </button>

            <div class="rv-schedule-confirmation" hidden></div>

            <p class="rv-schedule-status" role="status"></p>

            <small class="muted">
                Your original recipe remains unchanged.
            </small>
        `;

        const find = selector =>
            section.querySelector(selector);

        const dateInput =
            find(".rv-schedule-date");

        const groceryInput =
            find(".rv-generate-groceries");

        const submit =
            find(".rv-schedule-submit");

        const status =
            find(".rv-schedule-status");

        const confirmation =
            find(".rv-schedule-confirmation");

        let busy = false;

        dateInput.value =
            window.familyMealsV2.todayKey();

        function isActive() {

            const mealsPage = document.querySelector(
                '[data-page="meals"]'
            );

            return section.isConnected &&
                !section.closest("#rv-details").hidden &&
                !section.closest("#mv-recipes").hidden &&
                !mealsPage.hidden;
        }

        function clearConfirmation() {

            confirmation.hidden = true;
            confirmation.replaceChildren();
        }

        function updateSummary() {

            find(".rv-schedule-summary").textContent =
                `${scaling.getServings()} servings · ` +
                `${recipe.ingredients.length} ingredients`;

            submit.textContent = groceryInput.checked
                ? "Schedule dinner & add groceries"
                : "Schedule dinner only";

            clearConfirmation();
        }

        scaling.addEventListener(
            "recipe-servings-changed",
            updateSummary
        );

        groceryInput.addEventListener(
            "change", updateSummary
        );

        dateInput.addEventListener(
            "change", clearConfirmation
        );

        function lockControls(value) {

            busy = value;

            for (const control of [
                dateInput,
                groceryInput,
                submit,
                ...confirmation.querySelectorAll("button")
            ]) {
                control.disabled = value;
            }
        }

        function showConfirmation(
            message,
            confirmLabel,
            action
        ) {

            confirmation.replaceChildren();

            const text = document.createElement("p");
            text.textContent = message;

            const actions = document.createElement("div");
            actions.className = "mv-editor-actions";

            const cancel = document.createElement("button");
            cancel.type = "button";
            cancel.className = "mv-secondary";
            cancel.textContent = "Cancel";

            cancel.onclick = () => {
                clearConfirmation();
                status.textContent = "Scheduling canceled.";
            };

            const confirm = document.createElement("button");
            confirm.type = "button";
            confirm.className = "mv-primary";
            confirm.textContent = confirmLabel;
            confirm.onclick = action;

            actions.append(cancel, confirm);
            confirmation.append(text, actions);

            confirmation.hidden = false;
        }

        async function sendSchedule(
            payload,
            replacementToken = null
        ) {

            if (busy || !isActive()) return;

            if (
                payload.servings !== scaling.getServings() ||
                payload.meal_date !== dateInput.value ||
                payload.generate_groceries !== groceryInput.checked
            ) {

                clearConfirmation();

                status.textContent =
                    "Scheduling options changed. Please confirm again.";

                return;
            }

            lockControls(true);

            status.textContent = replacementToken
                ? "Replacing dinner and reconciling groceries..."
                : "Scheduling dinner...";

            try {

                const body = { ...payload };

                if (replacementToken !== null) {
                    body.replacement_token =
                        replacementToken;
                }

                const response = await fetch(
                    `/api/recipes/${recipe.id}/schedule`,
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify(body)
                    }
                );

                const result = await response.json();

                if (
                    response.status === 409 &&
                    result.code === "meal_conflict" &&
                    replacementToken === null
                ) {

                    const token = result.replacement_token;

                    if (
                        !result.existing_meal ||
                        typeof token !== "string" ||
                        !/^[a-f0-9]{64}$/.test(token)
                    ) {

                        throw new Error(
                            "Replacement confirmation unavailable."
                        );
                    }

                    if (!isActive()) return;

                    status.textContent =
                        "A dinner is already scheduled for this date.";

                    showConfirmation(
                        `Replace "${result.existing_meal.title}" ` +
                        `with "${recipe.title}" for ` +
                        `${payload.servings} servings? ` +
                        "Existing grocery requirements will be reconciled " +
                        "and purchase history preserved.",

                        "Replace dinner",

                        () => sendSchedule(payload, token)
                    );

                    return;
                }

                if (response.status === 409) {

                    clearConfirmation();

                    status.textContent =
                        "The scheduled dinner changed. " +
                        "Review the meal planner before retrying.";

                    return;
                }

                if (!response.ok) {
                    throw new Error(
                        result.error || "Unable to schedule dinner."
                    );
                }

                clearConfirmation();

                status.textContent = result.replaced
                    ? `Dinner replaced for ${payload.meal_date}.`
                    : `Dinner scheduled for ${payload.meal_date}.`;

                if (
                    result.groceries_generated &&
                    result.grocery_result
                ) {

                    const groceries =
                        result.grocery_result;

                    status.textContent +=
                        ` ${groceries.added ?? 0} grocery requirements processed. ` +
                        `${groceries.merged ?? 0} merged. ` +
                        `${groceries.skipped ?? 0} already covered or skipped.`;
                }

                try {
                    await window.familyMealsV2.refresh();
                } catch {
                    status.textContent +=
                        " Refresh the meal planner to view changes.";
                }

            } catch (error) {

                clearConfirmation();

                status.textContent =
                    error.message +
                    " Check your meal planner before retrying.";

            } finally {

                lockControls(false);
            }
        }

        submit.onclick = () => {

            if (busy || !isActive()) return;

            if (!dateInput.value ||
                !dateInput.checkValidity()) {

                status.textContent =
                    "Select a valid dinner date.";

                return;
            }

            const servings = scaling.getServings();

            if (!Number.isInteger(servings) ||
                servings < 1 || servings > 100) {

                status.textContent =
                    "Select between 1 and 100 servings.";

                return;
            }

            const payload = {

                meal_date: dateInput.value,

                servings,

                generate_groceries:
                    groceryInput.checked
            };

            showConfirmation(
                `Schedule "${recipe.title}" for ` +
                `${servings} servings on ${payload.meal_date}? ` +
                (payload.generate_groceries
                    ? "Required groceries will also be added."
                    : "Groceries will not be added automatically."),

                "Schedule dinner",

                () => sendSchedule(payload)
            );
        };

        updateSummary();

        return section;
    }

    window.recipeSchedulingV2 = {
        createSchedulingControls
    };

    console.log("V2 recipe scheduling initialized.");

})();
