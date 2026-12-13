// ========================================
// MOORE FAMILY HUB - FAMILY RECIPE BOOK
// ========================================

(() => {

    const categories = [
        "Breakfast",
        "Lunch",
        "Dinner",
        "Snack",
        "Dessert",
        "Side Dish",
        "Drink",
        "Other"
    ];

    let recipes = [];
    let activeRecipe = null;
    let editingId = null;
    let saving = false;
    let loadVersion = 0;

    // ========================================
    // CREATE RECIPE BOOK PANEL
    // ========================================

    const panel = document.createElement("dialog");

    panel.id = "recipe-panel";
    panel.className = "widget-panel recipe-panel";

    panel.innerHTML = `
        <div class="recipe-content">

            <header class="recipe-header">
                <div>
                    <h1>Family Recipe Book</h1>
                    <p>Good food. Family memories.</p>
                </div>

                <button type="button"
                        id="close-recipe-book">
                    Close ×
                </button>
            </header>

            <section id="recipe-library">

                <button type="button"
                        id="create-recipe">
                    + Create Recipe
                </button>

                <input type="search"
                       id="recipe-search"
                       placeholder="Search family recipes..."
                       aria-label="Search recipes">

                <select id="recipe-category-filter"
                        aria-label="Filter recipe category">
                    <option value="All">All Recipes</option>
                    <option value="Favorites">Favorites</option>
                </select>

                <p id="recipe-count"></p>

                <div id="recipe-grid"></div>

            </section>

            <section id="recipe-details" hidden></section>

            <section id="recipe-editor" hidden>

                <h2 id="recipe-editor-heading">
                    Create Recipe
                </h2>

                <form id="recipe-form">

                    <label>
                        Recipe Name
                        <input id="recipe-title"
                               maxlength="200"
                               required>
                    </label>

                    <label>
                        Category
                        <select id="recipe-category"></select>
                    </label>

                    <div class="recipe-number-fields">

                        <label>
                            Servings
                            <input id="recipe-servings"
                                   type="number"
                                   min="1"
                                   max="100"
                                   value="4"
                                   required>
                        </label>

                        <label>
                            Prep (min)
                            <input id="recipe-prep"
                                   type="number"
                                   min="0"
                                   max="10080"
                                   value="0"
                                   required>
                        </label>

                        <label>
                            Cook (min)
                            <input id="recipe-cook"
                                   type="number"
                                   min="0"
                                   max="10080"
                                   value="0"
                                   required>
                        </label>

                    </div>

                    <h3>Ingredients</h3>

                    <div id="recipe-ingredient-fields"></div>

                    <button type="button"
                            id="add-recipe-ingredient">
                        + Add Ingredient
                    </button>

                    <h3>Cooking Instructions</h3>

                    <div id="recipe-step-fields"></div>

                    <button type="button"
                            id="add-recipe-step">
                        + Add Step
                    </button>

                    <label>
                        Notes
                        <textarea id="recipe-notes"
                                  maxlength="10000"
                                  rows="4"
                                  placeholder="Family tips, substitutions...">
                        </textarea>
                    </label>

                    <div class="recipe-actions">

                        <button type="submit"
                                id="save-recipe">
                            Save Recipe
                        </button>

                        <button type="button"
                                id="cancel-recipe">
                            Cancel
                        </button>

                    </div>

                </form>

            </section>

            <p id="recipe-status" role="status"></p>

        </div>
    `;

    document.body.appendChild(panel);

    const $ = id => document.getElementById(id);

    const library = $("recipe-library");
    const details = $("recipe-details");
    const editor = $("recipe-editor");

    function status(message) {
        $("recipe-status").textContent = message;
    }

    function showPage(page) {

        for (const section of [library, details, editor]) {
            section.hidden = section !== page;
        }

        panel.scrollTop = 0;
        status("");
    }

    for (const category of categories) {

        for (const id of [
            "recipe-category",
            "recipe-category-filter"
        ]) {

            const option = document.createElement("option");

            option.value = category;
            option.textContent = category;

            $(id).appendChild(option);
        }
    }

    // ========================================
    // API CONNECTION
    // ========================================

    async function recipeRequest(url, options = {}) {

        const response = await fetch(url, {
            cache: "no-store",
            ...options
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.error || "Recipe request failed"
            );
        }

        return data;
    }

    async function loadRecipes() {

        const version = ++loadVersion;

        status("Loading recipes...");

        try {

            const result = await recipeRequest(
                "/api/recipes"
            );

            if (version !== loadVersion) return;

            recipes = result;

            renderRecipes();

            status("");

        } catch (error) {

            if (version === loadVersion) {
                status(error.message);
            }
        }
    }

    // ========================================
    // RENDER RECIPE LIBRARY
    // ========================================

    function recipeSymbol(category) {

        return {
            Breakfast: "🍳",
            Lunch: "🥪",
            Dinner: "🍽️",
            Snack: "🍎",
            Dessert: "🧁",
            "Side Dish": "🥗",
            Drink: "🥤",
            Other: "📖"
        }[category] || "📖";
    }

    function renderRecipes() {

        const grid = $("recipe-grid");

        grid.replaceChildren();

        const query = $("recipe-search")
            .value.trim().toLowerCase();

        const filter = $("recipe-category-filter").value;

        const visible = recipes.filter(recipe => {

            const matchesSearch =
                recipe.title.toLowerCase().includes(query);

            const matchesCategory =
                filter === "All" ||
                (filter === "Favorites" && recipe.favorite) ||
                recipe.category === filter;

            return matchesSearch && matchesCategory;
        });

        $("recipe-count").textContent =
            `${visible.length} of ${recipes.length} recipes`;

        if (!visible.length) {

            const empty = document.createElement("p");

            empty.className = "recipe-empty";

            empty.textContent = recipes.length
                ? "No matching recipes."
                : "Your recipe book is empty. Add your first family recipe!";

            grid.appendChild(empty);

            return;
        }

        for (const recipe of visible) {

            const card = document.createElement("button");

            card.type = "button";
            card.className = "recipe-card";

            const symbol = document.createElement("div");

            symbol.className = "recipe-card-symbol";
            symbol.textContent = recipeSymbol(recipe.category);

            const title = document.createElement("h3");

            title.textContent =
                (recipe.favorite ? "♥ " : "") + recipe.title;

            const meta = document.createElement("p");

            meta.textContent =
                `${recipe.prep_time + recipe.cook_time} min`
                + ` · ${recipe.servings} servings`;

            const count = document.createElement("small");

            count.textContent =
                `${recipe.category} · `
                + `${recipe.ingredient_count} ingredients`;

            const photo = window.recipePhotos.createImage(
                recipe,
                "recipe-card-photo"
            );

            if (photo) {

                photo.addEventListener("error", () => {
                    symbol.hidden = false;
                });

                symbol.hidden = true;

                card.appendChild(photo);
            }

            card.append(symbol, title, meta, count);

            card.addEventListener("click", () => {
                openRecipe(recipe.id);
            });

            grid.appendChild(card);
        }
    }

    // ========================================
    // RECIPE DETAILS
    // ========================================

    async function openRecipe(id) {

        const version = ++loadVersion;

        status("Loading recipe...");

        try {

            const result = await recipeRequest(
                `/api/recipes/${id}`
            );

            if (version !== loadVersion || !panel.open) {
                return;
            }

            activeRecipe = result;

            renderRecipeDetails();

            showPage(details);

        } catch (error) {
            status(error.message);
        }
    }

    function renderRecipeDetails() {

        const recipe = activeRecipe;

        details.replaceChildren();

        const back = document.createElement("button");

        back.type = "button";
        back.textContent = "← Back to Recipes";

        back.addEventListener("click", () => {
            showPage(library);
            loadRecipes();
        });

        const heading = document.createElement("h2");

        heading.textContent = recipe.title;

        const meta = document.createElement("p");

        meta.textContent =
            `${recipe.category} · ${recipe.servings} servings`
            + ` · ${recipe.prep_time + recipe.cook_time} min`;

        details.append(back, heading, meta);

        const photoControls =
            window.recipePhotos.createPhotoControls(
                recipe,
                photoPath => {

                    if (activeRecipe?.id !== recipe.id) {
                        return;
                    }

                    activeRecipe.photo_path = photoPath;

                    renderRecipeDetails();

                    status(
                        photoPath
                            ? "Recipe photo saved."
                            : "Recipe photo removed."
                    );
                }
            );

        details.appendChild(photoControls);

        const actions = document.createElement("div");

        actions.className = "recipe-actions";

        const favorite = document.createElement("button");

        favorite.type = "button";

        favorite.textContent = recipe.favorite
            ? "♥ Favorited"
            : "♡ Add to Favorites";

        favorite.addEventListener("click", async () => {

            favorite.disabled = true;

            try {

                activeRecipe = await recipeRequest(
                    `/api/recipes/${recipe.id}/favorite`,
                    {
                        method: "PATCH",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({
                            favorite: !recipe.favorite
                        })
                    }
                );

                renderRecipeDetails();

            } catch (error) {

                status(error.message);

            } finally {

                favorite.disabled = false;
            }
        });

        const edit = document.createElement("button");

        edit.type = "button";
        edit.textContent = "Edit Recipe";

        edit.addEventListener("click", () => {
            openEditor(recipe);
        });

        actions.append(favorite, edit);

        details.appendChild(actions);

        const ingredientContainer =
            document.createElement("div");

        ingredientContainer.className =
            "recipe-scaled-ingredients";

        const scalingControls =
            window.recipeScaling.createScalingControls(
                recipe,
                ingredientContainer
            );

        details.appendChild(scalingControls);

        const ingredientsHeading =
            document.createElement("h3");

        ingredientsHeading.textContent = "Ingredients";

        details.append(
            ingredientsHeading,
            ingredientContainer
        );

        const schedulingControls =
            window.recipeScheduling.createSchedulingControls(
                recipe,
                () => scalingControls.getServings(),
                async result => {

                    if (typeof loadMeals === "function") {
                        await loadMeals();
                    }

                    if (typeof loadList === "function") {
                        await loadList("grocery");
                    }

                    status(
                        `${result.title} `
                        + (result.replaced ? "replaced dinner" : "scheduled")
                        + ` for ${result.meal_date}.`
                    );
                }
            );

        scalingControls.addEventListener(
            "recipe-servings-changed",
            () => schedulingControls.updateSummary()
        );

        details.appendChild(schedulingControls);

        const stepsHeading = document.createElement("h3");

        stepsHeading.textContent = "Cooking Instructions";

        details.appendChild(stepsHeading);

        const steps = document.createElement("ol");

        steps.className = "recipe-instructions";

        for (const instruction of recipe.steps) {

            const step = document.createElement("li");

            step.textContent = instruction;

            steps.appendChild(step);
        }

        details.appendChild(steps);

        if (recipe.notes) {

            const heading = document.createElement("h3");

            heading.textContent = "Family Notes";

            const notes = document.createElement("p");

            notes.className = "recipe-notes";
            notes.textContent = recipe.notes;

            details.append(heading, notes);
        }

        const remove = document.createElement("button");

        remove.type = "button";
        remove.className = "recipe-delete";
        remove.textContent = "Delete Recipe";

        remove.addEventListener("click", async () => {

            remove.disabled = true;

            try {

                const confirmed = await familyConfirm(
                    `Delete "${recipe.title}"?`,
                    {
                        title: "Delete Family Recipe?",
                        confirmText: "Delete Recipe"
                    }
                );

                if (!confirmed) return;

                await recipeRequest(
                    `/api/recipes/${recipe.id}`,
                    { method: "DELETE" }
                );

                activeRecipe = null;

                showPage(library);

                await loadRecipes();

            } catch (error) {

                status(error.message);

            } finally {

                remove.disabled = false;
            }
        });

        details.appendChild(remove);
    }

    // ========================================
    // INGREDIENT EDITOR
    // ========================================

    function addIngredient(ingredient = {}) {

        const row = document.createElement("div");

        row.className = "recipe-ingredient-row";

        row.innerHTML = `
            <input class="recipe-ingredient-name"
                   placeholder="Ingredient"
                   aria-label="Ingredient name"
                   maxlength="150"
                   required>

            <input class="recipe-ingredient-quantity"
                   type="text"
                   maxlength="49"
                   autocomplete="off"
                   placeholder="Qty"
                   aria-label="Ingredient quantity">

            <input class="recipe-ingredient-unit"
                   placeholder="Unit"
                   aria-label="Ingredient unit"
                   maxlength="40">

            <button type="button"
                    class="recipe-remove-row"
                    aria-label="Remove ingredient">
                ×
            </button>
        `;

        row.querySelector(
            ".recipe-ingredient-name"
        ).value = ingredient.name || "";

        row.querySelector(
            ".recipe-ingredient-quantity"
        ).value = ingredient.quantity ?? "";

        row.querySelector(
            ".recipe-ingredient-unit"
        ).value = ingredient.unit || "";

        row.querySelector(
            "button"
        ).addEventListener("click", () => {
            row.remove();
        });

        $("recipe-ingredient-fields").appendChild(row);
    }

    // ========================================
    // COOKING STEP EDITOR
    // ========================================

    function renumberSteps() {

        editor.querySelectorAll(".recipe-step-row")
            .forEach((row, index) => {

                row.querySelector(
                    ".recipe-step-number"
                ).textContent = `Step ${index + 1}`;
            });
    }

    function addStep(instruction = "") {

        const row = document.createElement("div");

        row.className = "recipe-step-row";

        row.innerHTML = `
            <span class="recipe-step-number"></span>

            <textarea rows="3"
                      maxlength="5000"
                      aria-label="Cooking instruction"
                      placeholder="Enter cooking instruction..."
                      required></textarea>

            <button type="button"
                    class="recipe-remove-row"
                    aria-label="Remove cooking step">
                ×
            </button>
        `;

        row.querySelector("textarea").value = instruction;

        row.querySelector("button")
            .addEventListener("click", () => {
                row.remove();
                renumberSteps();
            });

        $("recipe-step-fields").appendChild(row);

        renumberSteps();
    }

    // ========================================
    // CREATE OR EDIT RECIPE
    // ========================================

    function openEditor(recipe = null) {

        editingId = recipe?.id ?? null;

        $("recipe-editor-heading").textContent =
            editingId ? "Edit Recipe" : "Create Recipe";

        $("recipe-title").value = recipe?.title || "";

        $("recipe-category").value =
            recipe?.category || "Dinner";

        $("recipe-servings").value = recipe?.servings ?? 4;

        $("recipe-prep").value = recipe?.prep_time ?? 0;

        $("recipe-cook").value = recipe?.cook_time ?? 0;

        $("recipe-notes").value = recipe?.notes || "";

        $("recipe-ingredient-fields").replaceChildren();

        $("recipe-step-fields").replaceChildren();

        for (const ingredient of recipe?.ingredients || []) {
            addIngredient(ingredient);
        }

        for (const instruction of recipe?.steps || []) {
            addStep(instruction);
        }

        showPage(editor);
    }

    $("recipe-form").addEventListener(
        "submit",
        async event => {

            event.preventDefault();

            if (saving) return;

            for (const input of editor.querySelectorAll(
                ".recipe-ingredient-quantity"
            )) {

                try {

                    window.recipeQuantities.parseQuantity(
                        input.value
                    );

                } catch (error) {

                    status(error.message);

                    input.focus();

                    return;
                }
            }

            const ingredients = Array.from(
                editor.querySelectorAll(
                    ".recipe-ingredient-row"
                )
            ).map(row => {

                const amount = row.querySelector(
                    ".recipe-ingredient-quantity"
                ).value.trim();

                return {

                    name: row.querySelector(
                        ".recipe-ingredient-name"
                    ).value.trim(),

                    quantity:
                        window.recipeQuantities.parseQuantity(amount),

                    unit: row.querySelector(
                        ".recipe-ingredient-unit"
                    ).value.trim()
                };
            });

            const steps = Array.from(
                editor.querySelectorAll(
                    ".recipe-step-row textarea"
                )
            ).map(input => input.value.trim());

            const payload = {

                title: $("recipe-title").value.trim(),

                category: $("recipe-category").value,

                servings: Number(
                    $("recipe-servings").value
                ),

                prep_time: Number(
                    $("recipe-prep").value
                ),

                cook_time: Number(
                    $("recipe-cook").value
                ),

                notes: $("recipe-notes").value.trim(),

                ingredients,
                steps
            };

            saving = true;

            const controls = Array.from(
                editor.querySelectorAll(
                    "input, select, textarea, button"
                )
            );

            const previous = controls.map(
                control => control.disabled
            );

            controls.forEach(control => {
                control.disabled = true;
            });

            $("close-recipe-book").disabled = true;

            status("Saving recipe...");

            try {

                const result = await recipeRequest(
                    editingId
                        ? `/api/recipes/${editingId}`
                        : "/api/recipes",
                    {
                        method: editingId ? "PUT" : "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify(payload)
                    }
                );

                activeRecipe = result;

                renderRecipeDetails();

                showPage(details);

                status("Recipe saved successfully.");

            } catch (error) {

                status(error.message);

            } finally {

                controls.forEach((control, index) => {
                    control.disabled = previous[index];
                });

                $("close-recipe-book").disabled = false;

                saving = false;
            }
        }
    );

    // ========================================
    // NAVIGATION
    // ========================================

    $("create-recipe").addEventListener("click", () => {
        openEditor();
    });

    $("add-recipe-ingredient")
        .addEventListener("click", () => {

            if (
                $("recipe-ingredient-fields")
                    .children.length < 100
            ) {
                addIngredient();
            }
        });

    $("add-recipe-step")
        .addEventListener("click", () => {

            if (
                $("recipe-step-fields")
                    .children.length < 100
            ) {
                addStep();
            }
        });

    $("cancel-recipe").addEventListener("click", async () => {

        if (saving) return;

        const confirmed = await familyConfirm(
            "Discard unsaved recipe changes?",
            {
                title: "Cancel Editing?",
                confirmText: "Discard Changes"
            }
        );

        if (!confirmed) return;

        if (editingId && activeRecipe) {

            renderRecipeDetails();

            showPage(details);

        } else {

            showPage(library);

            loadRecipes();
        }
    });

    $("recipe-search").addEventListener(
        "input", renderRecipes
    );

    $("recipe-category-filter").addEventListener(
        "change", renderRecipes
    );

    async function closeBook() {

        if (saving) return;

        if (!editor.hidden) {

            const confirmed = await familyConfirm(
                "Discard unsaved recipe changes?",
                {
                    title: "Close Recipe Book?",
                    confirmText: "Discard Changes"
                }
            );

            if (!confirmed) return;
        }

        loadVersion++;

        panel.close();
    }

    $("close-recipe-book").addEventListener(
        "click", closeBook
    );

    panel.addEventListener("cancel", event => {

        event.preventDefault();

        closeBook();
    });

    // ========================================
    // CONNECT TO MEAL PLANNER
    // ========================================

    const mealHeader = document.querySelector(
        "#meal-panel .meal-panel-header"
    );

    if (mealHeader) {

        const button = document.createElement("button");

        button.type = "button";
        button.id = "open-recipe-book";
        button.textContent = "📖 Recipe Book";

        mealHeader.after(button);

        button.addEventListener("click", () => {

            if (!panel.open) {
                panel.showModal();
            }

            showPage(library);

            loadRecipes();
        });
    }

    window.familyRecipes = {

        openFromMeal(meal) {

            if (saving) {

                throw new Error(
                    "Please finish saving your current recipe."
                );
            }

            if (panel.open) {

                throw new Error(
                    "Please close the current Recipe Book first."
                );
            }

            const draft =
                window.recipeImport.convertMeal(meal);

            loadVersion++;

            activeRecipe = null;

            panel.showModal();

            openEditor(draft);

            $("recipe-editor-heading").textContent =
                "Save Meal as Family Recipe";

            $("recipe-servings").value = "";

            $("recipe-servings").placeholder =
                "Enter original servings";

            let message =
                "Meal imported. Enter the original serving count.";

            if (draft.reviewCount) {

                message +=
                    ` Review ${draft.reviewCount} `
                    + "unspecified or unusual measurements in Notes.";
            }

            status(message);
        }
    };

    console.log("Family Recipe Book initialized.");

})();
