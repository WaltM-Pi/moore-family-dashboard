// ========================================
// MOORE FAMILY HUB - RECIPE SCHEDULING
// ========================================

(() => {

    function localDateString(date) {

        const year = date.getFullYear();

        const month = String(
            date.getMonth() + 1
        ).padStart(2, "0");

        const day = String(
            date.getDate()
        ).padStart(2, "0");

        return `${year}-${month}-${day}`;
    }

    function createSchedulingControls(
        recipe,
        getServings,
        onScheduled
    ) {

        const section = document.createElement("section");

        section.className = "recipe-scheduling-controls";

        section.innerHTML = `
            <h3>Schedule This Meal</h3>

            <p class="recipe-scheduling-description">
                Add this recipe and its adjusted ingredients
                to your weekly meal planner.
            </p>

            <label class="recipe-scheduling-label">

                Dinner date

                <input type="date"
                       class="recipe-scheduling-date"
                       required>

            </label>

            <div class="recipe-scheduling-summary">

                <strong>Scheduling summary</strong>

                <p class="recipe-scheduling-servings"></p>

                <p class="recipe-scheduling-ingredients"></p>

            </div>

            <label class="recipe-grocery-option">

                <input type="checkbox"
                       class="recipe-generate-groceries"
                       checked>

                <span>
                    Automatically add required groceries
                </span>

            </label>

            <p class="recipe-grocery-description">
                Matching ingredients will be combined
                using your Smart Grocery List.
            </p>

            <button type="button"
                    class="recipe-scheduling-submit">

                Schedule Dinner

            </button>

            <p class="recipe-scheduling-status"
               role="status"
               aria-live="polite"></p>

            <small>
                Your original recipe will remain unchanged.
            </small>
        `;

        const dateInput = section.querySelector(
            ".recipe-scheduling-date"
        );

        const submit = section.querySelector(
            ".recipe-scheduling-submit"
        );

        const status = section.querySelector(
            ".recipe-scheduling-status"
        );

        const servingsText = section.querySelector(
            ".recipe-scheduling-servings"
        );

        const ingredientText = section.querySelector(
            ".recipe-scheduling-ingredients"
        );

        const generateGroceries = section.querySelector(
            ".recipe-generate-groceries"
        );

        const groceryDescription = section.querySelector(
            ".recipe-grocery-description"
        );

        let busy = false;

        function updateGroceryOption() {

            submit.textContent = generateGroceries.checked
                ? "Schedule Dinner & Add Groceries"
                : "Schedule Dinner Only";

            groceryDescription.hidden =
                !generateGroceries.checked;
        }

        generateGroceries.addEventListener(
            "change",
            updateGroceryOption
        );

        updateGroceryOption();

        dateInput.value = localDateString(new Date());

        function updateSummary() {

            servingsText.textContent =
                `Servings: ${getServings()}`;

            ingredientText.textContent =
                `Ingredients: ${recipe.ingredients.length}`;
        }

        section.updateSummary = updateSummary;

        updateSummary();

        submit.addEventListener("click", async () => {

            if (busy) return;

            const mealDate = dateInput.value;

            const servings = getServings();

            const generate = generateGroceries.checked;

            if (!mealDate || !dateInput.checkValidity()) {

                status.textContent =
                    "Please select a valid dinner date.";

                return;
            }

            if (
                !Number.isInteger(servings) ||
                servings < 1 ||
                servings > 100
            ) {

                status.textContent =
                    "Invalid serving count.";

                return;
            }

            busy = true;

            submit.disabled = true;

            dateInput.disabled = true;

            generateGroceries.disabled = true;

            try {

                const confirmed = await familyConfirm(
                    `Schedule "${recipe.title}" for `
                    + `${servings} servings on ${mealDate}?`
                    + (
                        generate
                            ? " Required groceries will also be added."
                            : " Groceries will not be added automatically."
                    ),
                    {
                        title: "Schedule Dinner?",
                        confirmText: "Schedule Dinner"
                    }
                );

                if (!confirmed) return;

                if (!section.isConnected) return;

                status.textContent =
                    "Scheduling your meal...";

                async function sendSchedule(
                    replacementToken = null
                ) {

                    const payload = {
                        meal_date: mealDate,
                        servings,
                        generate_groceries: generate
                    };

                    if (replacementToken !== null) {

                        Object.assign(payload, {
                            replacement_token: replacementToken
                        });
                    }

                    const response = await fetch(
                        `/api/recipes/${recipe.id}/schedule`,
                        {
                            method: "POST",
                            headers: {
                                "Content-Type": "application/json"
                            },
                            body: JSON.stringify(payload)
                        }
                    );

                    const result = await response.json();

                    return {response, result};
                }

                let {response, result} =
                    await sendSchedule();

                if (
                    response.status === 409 &&
                    result.code === "meal_conflict"
                ) {

                    const existing = result.existing_meal;
                    const token = result.replacement_token;

                    if (
                        !existing ||
                        typeof token !== "string" ||
                        !/^[a-f0-9]{64}$/.test(token)
                    ) {

                        throw new Error(
                            "Replacement confirmation unavailable"
                        );
                    }

                    const groceryMessage = generate
                        ? " New required groceries will be added."
                        : " Existing requirements will be reconciled, "
                            + "but unrelated new ingredients "
                            + "will not be added automatically.";

                    const replaceConfirmed = await familyConfirm(
                        `Replace "${existing.title}" with `
                        + `"${recipe.title}" on ${mealDate} `
                        + `for ${servings} servings? `
                        + "Existing purchase history will be preserved. "
                        + "Compatible purchases will be credited "
                        + "and obsolete grocery requirements removed."
                        + groceryMessage,
                        {
                            title: "Replace Scheduled Dinner?",
                            confirmText: "Replace Dinner"
                        }
                    );

                    if (!replaceConfirmed) {

                        status.textContent =
                            "Replacement canceled. "
                            + "Original dinner retained.";

                        return;
                    }

                    if (
                        !section.isConnected ||
                        !section.closest("dialog")?.open
                    ) {
                        return;
                    }

                    status.textContent =
                        "Replacing dinner and reconciling groceries...";

                    ({response, result} =
                        await sendSchedule(token));
                }

                if (
                    response.status === 409 &&
                    (
                        result.code === "stale_meal" ||
                        result.code === "meal_conflict"
                    )
                ) {

                    status.textContent =
                        "The scheduled meal has changed. "
                        + "Review the meal planner before retrying.";

                    if (typeof loadMeals === "function") {
                        await loadMeals();
                    }

                    return;
                }

                if (!response.ok) {

                    throw new Error(
                        result.error ||
                        "Unable to schedule recipe"
                    );
                }

                status.textContent = result.replaced
                    ? `Successfully replaced dinner for ${mealDate}!`
                    : `Successfully scheduled for ${mealDate}!`;

                if (result.groceries_generated) {

                    const groceries = result.grocery_result;

                    status.textContent +=
                        ` ${groceries.added} grocery requirements processed.`
                        + ` ${groceries.merged} merged with existing items.`
                        + ` ${groceries.skipped} already covered or transferred.`;
                }

                if (typeof onScheduled === "function") {

                    try {

                        await onScheduled(result);

                    } catch (refreshError) {

                        status.textContent =
                            "Meal saved. Refresh your "
                            + "meal planner to view it.";

                        console.error(refreshError);
                    }
                }

            } catch (error) {

                status.textContent =
                    error.message
                    + ". Check your meal planner before retrying.";

            } finally {

                busy = false;

                submit.disabled = false;

                dateInput.disabled = false;

                generateGroceries.disabled = false;
            }
        });

        return section;
    }

    window.recipeScheduling = {
        createSchedulingControls
    };

    console.log("Recipe scheduling interface ready.");

})();
