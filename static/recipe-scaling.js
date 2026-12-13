// ========================================
// MOORE FAMILY HUB - RECIPE SCALING
// ========================================

(() => {

    function createScalingControls(recipe, container) {

        const original = recipe.servings;

        let desired = original;

        let requestVersion = 0;

        let timer = null;

        let controller = null;

        const section = document.createElement("section");

        section.className = "recipe-scaling-controls";

        section.innerHTML = `
            <p class="recipe-original-servings"></p>

            <div class="recipe-serving-adjustment">

                <span>Desired servings</span>

                <div class="recipe-serving-buttons">

                    <button type="button"
                            class="recipe-serving-minus"
                            aria-label="Decrease servings">
                        −
                    </button>

                    <input type="number"
                           class="recipe-serving-value"
                           min="1"
                           max="100"
                           step="1"
                           aria-label="Desired servings">

                    <button type="button"
                            class="recipe-serving-plus"
                            aria-label="Increase servings">
                        +
                    </button>

                </div>

            </div>

            <div class="recipe-scaling-footer">

                <span class="recipe-scaling-multiplier"></span>

                <button type="button"
                        class="recipe-serving-reset">
                    Reset
                </button>

            </div>

            <p class="recipe-scaling-status"
               role="status"></p>

            <small>
                Adjusting servings does not change
                your original recipe.
            </small>
        `;

        const minus = section.querySelector(
            ".recipe-serving-minus"
        );

        const plus = section.querySelector(
            ".recipe-serving-plus"
        );

        const value = section.querySelector(
            ".recipe-serving-value"
        );

        const reset = section.querySelector(
            ".recipe-serving-reset"
        );

        const multiplier = section.querySelector(
            ".recipe-scaling-multiplier"
        );

        const status = section.querySelector(
            ".recipe-scaling-status"
        );

        section.querySelector(
            ".recipe-original-servings"
        ).textContent =
            `Original recipe: ${original} servings`;

        function renderIngredients(ingredients) {

            container.replaceChildren();

            for (const ingredient of ingredients) {

                const row = document.createElement("div");

                row.className =
                    "recipe-detail-ingredient";

                const name =
                    document.createElement("span");

                name.textContent = ingredient.name;

                const amount =
                    document.createElement("strong");

                amount.textContent =
                    ingredient.display_quantity ??
                    [
                        ingredient.quantity ?? "",
                        ingredient.unit
                    ].filter(
                        item => item !== ""
                    ).join(" ");

                row.append(name, amount);

                container.appendChild(row);
            }
        }

        function updateControls() {

            value.value = desired;

            minus.disabled = desired <= 1;

            plus.disabled = desired >= 100;

            reset.disabled = desired === original;

            section.dispatchEvent(
                new CustomEvent("recipe-servings-changed", {
                    detail: { servings: desired }
                })
            );
        }

        async function loadScaledRecipe() {

            const version = ++requestVersion;

            const requested = desired;

            controller?.abort();

            controller = new AbortController();

            status.textContent =
                "Calculating ingredients...";

            try {

                const response = await fetch(
                    `/api/recipes/${recipe.id}/scale`
                    + `?servings=${requested}`,
                    {
                        cache: "no-store",
                        signal: controller.signal
                    }
                );

                const result = await response.json();

                if (!response.ok) {

                    throw new Error(
                        result.error ||
                        "Unable to scale recipe"
                    );
                }

                if (
                    version !== requestVersion ||
                    !section.isConnected ||
                    requested !== desired
                ) {
                    return;
                }

                renderIngredients(result.ingredients);

                multiplier.textContent =
                    `${Number(
                        result.multiplier.toFixed(4)
                    )}× original recipe`;

                status.textContent =
                    `Ingredients for ${result.servings} servings`;

                container.removeAttribute("aria-busy");

            } catch (error) {

                if (
                    error.name === "AbortError" ||
                    version !== requestVersion ||
                    !section.isConnected
                ) {
                    return;
                }

                container.replaceChildren();

                status.textContent =
                    error.message +
                    ". Adjust servings or press Reset to retry.";

                container.removeAttribute("aria-busy");
            }
        }

        function setServings(number) {

            if (
                !Number.isInteger(number) ||
                number < 1 ||
                number > 100
            ) {

                value.value = desired;

                status.textContent =
                    "Enter a whole number from 1 to 100.";

                return;
            }

            desired = number;

            requestVersion++;

            controller?.abort();

            clearTimeout(timer);

            updateControls();

            multiplier.textContent =
                "Calculating...";

            status.textContent =
                "Updating ingredients...";

            container.replaceChildren();

            container.setAttribute(
                "aria-busy", "true"
            );

            timer = setTimeout(
                loadScaledRecipe,
                180
            );
        }

        minus.addEventListener("click", () => {
            setServings(desired - 1);
        });

        plus.addEventListener("click", () => {
            setServings(desired + 1);
        });

        reset.addEventListener("click", () => {
            setServings(original);
        });

        value.addEventListener("change", () => {
            setServings(Number(value.value));
        });

        updateControls();

        renderIngredients(recipe.ingredients);

        multiplier.textContent =
            "1× original recipe";

        // Format the original quantities using
        // the same backend as adjusted quantities.

        queueMicrotask(() => {

            if (section.isConnected) {
                loadScaledRecipe();
            }
        });

        section.getServings = () => desired;

        return section;
    }

    window.recipeScaling = {
        createScalingControls
    };

    console.log("Recipe serving controls ready.");

})();
