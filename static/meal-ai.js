const aiMealTitle = document.getElementById("meal-title");

const aiControls = document.createElement("div");
aiControls.className = "meal-ai-controls";

aiControls.innerHTML = `
    <div class="meal-ai-heading">
        <h3>✦ Ask Atlas</h3>
        <p>Let AI build your ingredient list.</p>
    </div>

    <div class="meal-ai-options">
        <label for="ai-servings">Servings</label>

        <select id="ai-servings">
            ${Array.from({length: 12}, (_, i) => `
                <option value="${i + 1}"
                    ${i === 2 ? "selected" : ""}>
                    ${i + 1}
                </option>
            `).join("")}
        </select>

        <button type="button" id="generate-recipe">
            ✦ Generate Ingredients
        </button>
    </div>

    <p class="meal-ai-note">
        Generating replaces the current ingredient draft.
        Review before saving.
    </p>

    <div id="ai-recipe-status" role="status"></div>
`;

aiMealTitle.after(aiControls);

const aiGenerateButton = document.getElementById("generate-recipe");
const aiRecipeStatus = document.getElementById("ai-recipe-status");

aiGenerateButton.addEventListener("click", async () => {
    const title = aiMealTitle.value.trim();

    if (!title) {
        aiRecipeStatus.textContent = "Enter a dinner name first.";
        return;
    }

    const servings = Number(
        document.getElementById("ai-servings").value
    );

    const originalDate = activeMealDate;
    const fields = document.getElementById("meal-ingredient-fields");
    const originalDraft = JSON.stringify(
        Array.from(fields.querySelectorAll("input")).map(input => input.value)
    );

    hideKeyboard();

    aiGenerateButton.disabled = true;
    aiGenerateButton.textContent = "Atlas is thinking...";
    aiRecipeStatus.textContent = "Preparing your ingredient list...";

    try {
        const recipe = await mealRequest("/api/meals/generate", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({title, servings})
        });

        const currentDraft = JSON.stringify(
            Array.from(fields.querySelectorAll("input")).map(input => input.value)
        );

        if (
            activeMealDate !== originalDate ||
            aiMealTitle.value.trim() !== title ||
            currentDraft !== originalDraft ||
            !mealPanel.open ||
            document.getElementById("meal-editor").hidden
        ) {
            aiRecipeStatus.textContent =
                "Meal changed. Generated draft was not applied.";
            return;
        }

        aiMealTitle.value = recipe.title;
        fields.replaceChildren();

        recipe.ingredients.forEach(ingredient => {
            addIngredientField(
                ingredient.name,
                ingredient.quantity
            );
        });

        aiRecipeStatus.textContent =
            `Atlas generated ${recipe.ingredients.length} ingredients ` +
            `for ${servings} servings. Review and save your meal.`;

    } catch (error) {
        aiRecipeStatus.textContent = error.message;

    } finally {
        aiGenerateButton.disabled = false;
        aiGenerateButton.textContent = "✦ Generate Ingredients";
    }
});
