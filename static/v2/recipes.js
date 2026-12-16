(() => {

    const page = document.getElementById("mv-recipes");

    if (!page) return;

    const request = window.familyMealsV2.request;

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

    const symbols = {
        Breakfast: "🍳",
        Lunch: "🥪",
        Dinner: "🍽️",
        Snack: "🍎",
        Dessert: "🧁",
        "Side Dish": "🥗",
        Drink: "🥤",
        Other: "📖"
    };

    let recipes = [];
    let activeRecipe = null;
    let version = 0;
    let busy = false;

    function el(tag, text = "", cls = "") {
        const node = document.createElement(tag);
        node.textContent = text;
        node.className = cls;
        return node;
    }

    function button(text, action, cls = "") {
        const node = el("button", text, cls);
        node.type = "button";
        node.onclick = action;
        return node;
    }

    page.innerHTML = `
        <section id="rv-library">

            <div class="rv-heading">
                <h2>Family recipe book</h2>

                <button type="button"
                        id="rv-create"
                        class="mv-primary">
                    + Recipe
                </button>
            </div>

            <p class="muted">
                Good food. Family memories.
            </p>

            <input type="search"
                   id="rv-search"
                   placeholder="Search your recipes..."
                   aria-label="Search recipes">

            <select id="rv-filter"
                    aria-label="Filter recipes">
                <option value="All">All recipes</option>
                <option value="Favorites">Favorites</option>
            </select>

            <p id="rv-count" class="muted"></p>

            <div id="rv-grid"></div>

        </section>

        <section id="rv-details" hidden></section>

        <section id="rv-editor" hidden></section>

        <p id="rv-status" role="status"></p>
    `;

    const find = selector => page.querySelector(selector);

    const library = find("#rv-library");
    const details = find("#rv-details");
    const grid = find("#rv-grid");
    const editor = find("#rv-editor");
    const status = find("#rv-status");

    for (const category of categories) {
        find("#rv-filter").add(
            new Option(category, category)
        );
    }

    function showView(view) {

        library.hidden = view !== "library";
        details.hidden = view !== "details";
        editor.hidden = view !== "editor";

        status.textContent = "";
    }

    function recipeMeta(recipe) {

        const minutes =
            Number(recipe.prep_time || 0) +
            Number(recipe.cook_time || 0);

        return `${minutes} min · ${recipe.servings} servings`;
    }

    function renderLibrary() {

        grid.replaceChildren();

        const query =
            find("#rv-search").value.trim().toLowerCase();

        const filter = find("#rv-filter").value;

        const visible = recipes.filter(recipe => {

            const searchMatch =
                recipe.title.toLowerCase().includes(query);

            const categoryMatch =
                filter === "All" ||
                (filter === "Favorites" && recipe.favorite) ||
                recipe.category === filter;

            return searchMatch && categoryMatch;
        });

        find("#rv-count").textContent =
            `${visible.length} of ${recipes.length} recipes`;

        if (!visible.length) {

            grid.appendChild(
                el("p",
                    recipes.length
                        ? "No matching recipes."
                        : "Your family recipe book is empty.",
                    "rv-empty muted")
            );

            return;
        }

        for (const recipe of visible) {

            const card = button(
                "",
                () => openRecipe(recipe.id),
                "rv-card"
            );

            const visual = el(
                "div", "", "rv-card-visual"
            );

            visual.appendChild(
                el("span",
                    symbols[recipe.category] || "📖",
                    "rv-symbol")
            );

            if (recipe.favorite) {
                visual.appendChild(
                    el("span", "♥", "rv-heart")
                );
            }

            const info = el(
                "div", "", "rv-card-info"
            );

            info.append(
                el("span", recipe.category, "rv-category"),
                el("strong", recipe.title),
                el("small", recipeMeta(recipe), "muted"),
                el("small",
                    `${recipe.ingredient_count ?? 0} ingredients`,
                    "muted")
            );

            card.append(visual, info);
            grid.appendChild(card);
        }
    }

    async function loadRecipes() {

        if (busy) return;

        const id = ++version;

        activeRecipe = null;

        showView("library");

        grid.replaceChildren(
            el("p", "Loading recipes...", "muted")
        );

        try {

            const data = await request("/api/recipes");

            if (id !== version) return;

            if (!Array.isArray(data)) {
                throw new Error("Invalid recipe response.");
            }

            recipes = data;

            renderLibrary();

        } catch (error) {

            if (id !== version) return;

            grid.replaceChildren(
                el("p", "Unable to load recipes.", "muted")
            );

            status.textContent = error.message;
        }
    }

    async function openRecipe(id) {

        if (busy) return;

        const current = ++version;

        status.textContent = "Loading recipe...";

        try {

            const recipe = await request(
                `/api/recipes/${id}`
            );

            if (current !== version) return;

            activeRecipe = recipe;

            renderDetails();

        } catch (error) {

            if (current === version) {
                status.textContent = error.message;
            }
        }
    }

    function renderDetails() {

        const recipe = activeRecipe;

        if (!recipe) return;

        details.replaceChildren();

        showView("details");

        const back = button(
            "← Recipe book",
            loadRecipes,
            "mv-secondary"
        );

        const hero = el(
            "div", "", "rv-detail-hero"
        );

        hero.append(
            el("span",
                symbols[recipe.category] || "📖",
                "rv-symbol"),
            el("h2", recipe.title),
            el("p", recipe.category)
        );

        const stats = el(
            "div", "", "rv-stats"
        );

        for (const [value, label] of [
            [recipe.servings, "Servings"],
            [`${recipe.prep_time} min`, "Prep"],
            [`${recipe.cook_time} min`, "Cook"]
        ]) {

            const item = el("div");

            item.append(
                el("strong", value),
                el("span", label, "muted")
            );

            stats.appendChild(item);
        }

        const favorite = button(
            recipe.favorite
                ? "♥ Favorited"
                : "♡ Add to favorites",

            async () => {

                if (busy) return;

                busy = true;
                favorite.disabled = true;
                back.disabled = true;
                remove.disabled = true;

                try {

                    activeRecipe = await request(
                        `/api/recipes/${recipe.id}/favorite`,
                        {
                            method: "PATCH",
                            headers: {
                                "Content-Type":
                                    "application/json"
                            },
                            body: JSON.stringify({
                                favorite: !recipe.favorite
                            })
                        }
                    );

                    renderDetails();

                } catch (error) {

                    status.textContent = error.message;

                } finally {

                    busy = false;
                    favorite.disabled = false;
                    back.disabled = false;
                    remove.disabled = false;
                }
            },

            "rv-favorite mv-secondary"
        );

        favorite.setAttribute(
            "aria-pressed", String(Boolean(recipe.favorite))
        );

        const edit = button(
            "Edit recipe",
            () => openEditor(recipe),
            "mv-secondary rv-edit-button"
        );

        details.append(
            back, hero, stats, favorite, edit
        );

        const scaledIngredients = el(
            "div", "", "rv-scaled-ingredients"
        );

        const scaling =
            window.recipeScaling.createScalingControls(
                recipe,
                scaledIngredients
            );

        details.appendChild(scaling);

        const ingredients = el(
            "section", "", "overview-section"
        );

        ingredients.append(
            el("h2", "Ingredients"),
            scaledIngredients
        );

        details.appendChild(ingredients);

        const scheduling =
            window.recipeSchedulingV2.createSchedulingControls(
                recipe,
                scaling
            );

        details.appendChild(scheduling);

        const instructions = el(
            "section", "", "overview-section"
        );

        instructions.appendChild(
            el("h2", "Cooking instructions")
        );

        for (const [index, instruction] of
             (recipe.steps || []).entries()) {

            const row = el(
                "div", "", "rv-step"
            );

            row.append(
                el("span", String(index + 1),
                    "rv-step-number"),
                el("p", instruction)
            );

            instructions.appendChild(row);
        }

        if (!recipe.steps?.length) {

            instructions.appendChild(
                el("p",
                    "No cooking instructions saved.",
                    "muted")
            );
        }

        details.appendChild(instructions);

        if (recipe.notes) {

            const notes = el(
                "section", "", "overview-section"
            );

            notes.append(
                el("h2", "Family notes"),
                el("p", recipe.notes, "rv-notes")
            );

            details.appendChild(notes);
        }

        const confirmation = el(
            "div", "", "rv-delete-confirmation"
        );

        confirmation.hidden = true;

        const remove = button(
            "Delete recipe",
            () => {
                if (!busy) confirmation.hidden = false;
            },
            "mv-danger"
        );

        const cancel = button(
            "Keep recipe",
            () => confirmation.hidden = true,
            "mv-secondary"
        );

        const confirm = button(
            "Confirm deletion",

            async () => {

                if (busy) return;

                busy = true;

                const controls = [
                    back, favorite, remove, confirm, cancel
                ];

                controls.forEach(
                    node => node.disabled = true
                );

                try {

                    await request(
                        `/api/recipes/${recipe.id}`,
                        { method: "DELETE" }
                    );

                    activeRecipe = null;
                    busy = false;

                    await loadRecipes();

                    status.textContent = "Recipe deleted.";

                } catch (error) {

                    status.textContent = error.message;

                } finally {

                    busy = false;

                    controls.forEach(
                        node => node.disabled = false
                    );
                }
            },

            "mv-danger"
        );

        confirmation.append(
            el("p", "Permanently delete this saved recipe?"),
            cancel,
            confirm
        );

        details.append(remove, confirmation);
    }

    function openEditor(recipe = null, imported = false) {

        if (busy) return;

        if (!editor.hidden &&
            !window.confirm("Discard unsaved recipe changes?")) {
            return;
        }

        const editingId = imported ? null : recipe?.id;

        editor.innerHTML = `
            <h2 id="rv-editor-heading"></h2>

            <form id="rv-form">

                <label for="rv-title">Recipe name</label>
                <input id="rv-title"
                       maxlength="200"
                       required>

                <label for="rv-category">Category</label>
                <select id="rv-category"></select>

                <div class="rv-number-fields">

                    <label>
                        Servings
                        <input id="rv-servings"
                               type="number"
                               min="1"
                               max="100"
                               step="1"
                               required>
                    </label>

                    <label>
                        Prep (min)
                        <input id="rv-prep"
                               type="number"
                               min="0"
                               max="10080"
                               step="1"
                               required>
                    </label>

                    <label>
                        Cook (min)
                        <input id="rv-cook"
                               type="number"
                               min="0"
                               max="10080"
                               step="1"
                               required>
                    </label>

                </div>

                <section class="overview-section">

                    <h2>Ingredients</h2>

                    <p class="muted">
                        Enter quantities as numbers or fractions.
                        Leave the quantity blank for as-needed ingredients.
                    </p>

                    <div id="rv-ingredient-fields"></div>

                    <button type="button"
                            id="rv-add-ingredient"
                            class="mv-secondary">
                        + Add ingredient
                    </button>

                </section>

                <section class="overview-section">

                    <h2>Cooking instructions</h2>

                    <div id="rv-step-fields"></div>

                    <button type="button"
                            id="rv-add-step"
                            class="mv-secondary">
                        + Add cooking step
                    </button>

                </section>

                <label for="rv-notes">Family notes</label>

                <textarea id="rv-notes"
                          maxlength="10000"
                          rows="4"
                          placeholder="Substitutions, tips and variations...">
                </textarea>

                <p id="rv-editor-error"
                   class="rv-error"
                   role="alert"></p>

                <div class="mv-editor-actions">

                    <button type="button"
                            id="rv-cancel"
                            class="mv-secondary">
                        Cancel
                    </button>

                    <button type="submit"
                            class="mv-primary">
                        Save recipe
                    </button>

                </div>

            </form>
        `;

        find("#rv-editor-heading").textContent =
            imported
                ? "Save meal as recipe"
                : editingId
                    ? "Edit recipe"
                    : "Create recipe";

        for (const category of categories) {
            find("#rv-category").add(
                new Option(category, category)
            );
        }

        find("#rv-title").value =
            recipe?.title || "";

        find("#rv-category").value =
            recipe?.category || "Dinner";

        find("#rv-servings").value =
            imported
                ? (recipe?.servings || "")
                : (recipe?.servings ?? 4);

        find("#rv-prep").value =
            recipe?.prep_time ?? 0;

        find("#rv-cook").value =
            recipe?.cook_time ?? 0;

        find("#rv-notes").value =
            recipe?.notes || "";

        const ingredientFields =
            find("#rv-ingredient-fields");

        const stepFields =
            find("#rv-step-fields");

        const errorBox =
            find("#rv-editor-error");

        function addIngredient(ingredient = {}) {

            if (ingredientFields.children.length >= 100) {
                errorBox.textContent =
                    "Maximum 100 ingredients.";
                return;
            }

            const row = el(
                "div", "", "rv-ingredient-field"
            );

            row.innerHTML = `
                <input class="rv-name"
                       placeholder="Ingredient"
                       aria-label="Ingredient name"
                       maxlength="150">

                <input class="rv-quantity"
                       placeholder="Qty"
                       aria-label="Ingredient quantity"
                       maxlength="49">

                <input class="rv-unit"
                       placeholder="Unit"
                       aria-label="Ingredient unit"
                       maxlength="40">
            `;

            row.querySelector(".rv-name").value =
                ingredient.name || "";

            const quantityInput =
                row.querySelector(".rv-quantity");

            quantityInput.value =
                ingredient.quantity ?? "";

            if (typeof ingredient.quantity === "number") {
                quantityInput.dataset.originalNumber =
                    String(ingredient.quantity);

                quantityInput.dataset.originalText =
                    quantityInput.value;
            }

            row.querySelector(".rv-unit").value =
                ingredient.unit || "";

            const remove = button(
                "×",
                () => row.remove(),
                "mv-remove-ingredient"
            );

            remove.setAttribute(
                "aria-label", "Remove ingredient"
            );

            row.appendChild(remove);
            ingredientFields.appendChild(row);
        }

        function renumberSteps() {

            [...stepFields.children].forEach(
                (row, index) => {

                    row.querySelector(
                        ".rv-step-number"
                    ).textContent = index + 1;
                }
            );
        }

        function addStep(instruction = "") {

            if (stepFields.children.length >= 100) {
                errorBox.textContent =
                    "Maximum 100 cooking steps.";
                return;
            }

            const row = el(
                "div", "", "rv-step-field"
            );

            const number = el(
                "span", "", "rv-step-number"
            );

            const input =
                document.createElement("textarea");

            input.rows = 3;
            input.maxLength = 5000;
            input.placeholder = "Enter cooking instruction...";
            input.value = instruction;

            input.setAttribute(
                "aria-label", "Cooking instruction"
            );

            const remove = button(
                "×",
                () => {
                    row.remove();
                    renumberSteps();
                },
                "mv-remove-ingredient"
            );

            remove.setAttribute(
                "aria-label", "Remove cooking step"
            );

            row.append(number, input, remove);
            stepFields.appendChild(row);

            renumberSteps();
        }

        for (const ingredient of recipe?.ingredients || []) {
            addIngredient(ingredient);
        }

        for (const instruction of recipe?.steps || []) {
            addStep(instruction);
        }

        if (!ingredientFields.children.length) {
            addIngredient();
        }

        if (!stepFields.children.length) {
            addStep();
        }

        find("#rv-add-ingredient").onclick =
            () => addIngredient();

        find("#rv-add-step").onclick =
            () => addStep();

        find("#rv-cancel").onclick = () => {

            if (busy) return;

            if (!window.confirm(
                "Discard unsaved recipe changes?"
            )) return;

            if (editingId && activeRecipe) {
                renderDetails();
            } else {
                loadRecipes();
            }
        };

        find("#rv-form").onsubmit =
            async event => {

                event.preventDefault();

                if (busy) return;

                errorBox.textContent = "";

                let ingredients;
                let steps;

                try {

                    ingredients = [
                        ...ingredientFields.children
                    ].map(row => {

                        const name = row.querySelector(
                            ".rv-name"
                        ).value.trim();

                        const quantityInput =
                            row.querySelector(".rv-quantity");

                        const raw =
                            quantityInput.value.trim();

                        const unit = row.querySelector(
                            ".rv-unit"
                        ).value.trim();

                        if (!name && (raw || unit)) {
                            throw new Error(
                                "Enter a name for every ingredient."
                            );
                        }

                        const quantity =
                            raw === quantityInput.dataset.originalText
                            ? Number(quantityInput.dataset.originalNumber)
                            : window.recipeQuantities.parseQuantity(raw);

                        return { name, quantity, unit };

                    }).filter(item => item.name);

                    steps = [
                        ...stepFields.querySelectorAll("textarea")
                    ].map(input =>
                        input.value.trim()
                    ).filter(Boolean);

                } catch (error) {

                    errorBox.textContent = error.message;
                    return;
                }

                const payload = {

                    title: find("#rv-title").value.trim(),

                    category: find("#rv-category").value,

                    servings: Number(
                        find("#rv-servings").value
                    ),

                    prep_time: Number(
                        find("#rv-prep").value
                    ),

                    cook_time: Number(
                        find("#rv-cook").value
                    ),

                    notes: find("#rv-notes").value.trim(),

                    ingredients,
                    steps
                };

                if (!payload.title) {
                    errorBox.textContent =
                        "Enter a recipe name.";
                    return;
                }

                busy = true;

                const controls = [
                    ...editor.querySelectorAll(
                        "input, select, textarea, button"
                    )
                ];

                controls.forEach(
                    control => control.disabled = true
                );

                try {

                    activeRecipe = await request(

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

                    renderDetails();

                    status.textContent =
                        "Recipe saved successfully.";

                } catch (error) {

                    errorBox.textContent = error.message;

                } finally {

                    busy = false;

                    controls.forEach(
                        control => control.disabled = false
                    );
                }
            };

        version++;

        showView("editor");

        if (imported) {

            status.textContent =
                "Meal imported. Enter the original serving count.";

            if (recipe.reviewCount) {

                status.textContent +=
                    ` Review ${recipe.reviewCount} unusual measurements in Family notes.`;
            }
        }

        editor.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
    }

    find("#rv-create").onclick =
        () => openEditor();

    find("#rv-search").oninput = renderLibrary;
    find("#rv-filter").onchange = renderLibrary;

    document.querySelector(
        '[data-meal-view="recipes"]'
    ).addEventListener("click", () => {

        if (!page.hidden && !busy && editor.hidden) {
            loadRecipes();
        }
    });

    document.querySelector(
        '#app-navigation [data-tab="meals"]'
    ).addEventListener("click", () => {

        if (!page.hidden && !busy &&
            !activeRecipe && editor.hidden) {
            loadRecipes();
        }
    });

    document.addEventListener(
        "visibilitychange", () => {

            const mealsPage = document.querySelector(
                '[data-page="meals"]'
            );

            if (!document.hidden &&
                !mealsPage.hidden &&
                !page.hidden &&
                !busy &&
                !activeRecipe &&
                editor.hidden) {

                loadRecipes();
            }
        }
    );

    window.familyRecipesV2 = {
        refresh: loadRecipes,
        openRecipe,

        openFromMeal(meal) {

            if (busy) {
                throw new Error("Please finish saving your recipe.");
            }

            const draft =
                window.recipeImport.convertMeal(meal);

            if (meal.recipe_details) {

                const details = meal.recipe_details;

                draft.servings = details.servings ?? "";
                draft.prep_time = details.prep_time;
                draft.cook_time = details.cook_time;
                draft.steps = details.steps || [];

                draft.notes = [
                    details.notes,
                    draft.notes
                ].filter(Boolean).join("\\n\\n").slice(0, 10000);
            }

            document.querySelector(
                '[data-meal-view="recipes"]'
            ).click();

            if (page.hidden) return;

            openEditor(draft, true);
        }
    };

    console.log("Family Hub V2 Recipe Book initialized.");

})();
