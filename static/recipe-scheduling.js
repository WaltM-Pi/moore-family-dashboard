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

        let busy = false;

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

            try {

                const confirmed = await familyConfirm(
                    `Schedule "${recipe.title}" for `
                    + `${servings} servings on ${mealDate}?`,
                    {
                        title: "Schedule Dinner?",
                        confirmText: "Schedule Dinner"
                    }
                );

                if (!confirmed) return;

                if (!section.isConnected) return;

                status.textContent =
                    "Scheduling your meal...";

                const response = await fetch(
                    `/api/recipes/${recipe.id}/schedule`,
                    {
                        method: "POST",

                        headers: {
                            "Content-Type": "application/json"
                        },

                        body: JSON.stringify({
                            meal_date: mealDate,
                            servings
                        })
                    }
                );

                const result = await response.json();

                if (
                    response.status === 409 &&
                    result.code === "meal_conflict"
                ) {

                    status.textContent =
                        `Dinner is already scheduled: `
                        + `${result.existing_meal.title}. `
                        + `Choose another date.`;

                    return;
                }

                if (!response.ok) {

                    throw new Error(
                        result.error ||
                        "Unable to schedule recipe"
                    );
                }

                status.textContent =
                    `Successfully scheduled for ${mealDate}!`;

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
            }
        });

        return section;
    }

    window.recipeScheduling = {
        createSchedulingControls
    };

    console.log("Recipe scheduling interface ready.");

})();
