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

        <p id="rv-status" role="status"></p>
    `;

    const find = selector => page.querySelector(selector);

    const library = find("#rv-library");
    const details = find("#rv-details");
    const grid = find("#rv-grid");
    const status = find("#rv-status");

    for (const category of categories) {
        find("#rv-filter").add(
            new Option(category, category)
        );
    }

    function showView(view) {

        library.hidden = view !== "library";
        details.hidden = view !== "details";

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

        details.append(back, hero, stats, favorite);

        const ingredients = el(
            "section", "", "overview-section"
        );

        ingredients.appendChild(
            el("h2", "Ingredients")
        );

        for (const ingredient of recipe.ingredients || []) {

            const row = el(
                "div", "", "rv-ingredient"
            );

            const quantity = [
                ingredient.quantity ?? "",
                ingredient.unit || ""
            ].filter(value => String(value).length)
             .join(" ");

            row.append(
                el("span", ingredient.name),
                el("strong", quantity || "As needed")
            );

            ingredients.appendChild(row);
        }

        if (!recipe.ingredients?.length) {
            ingredients.appendChild(
                el("p", "No ingredients saved.", "muted")
            );
        }

        details.appendChild(ingredients);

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

    find("#rv-search").oninput = renderLibrary;
    find("#rv-filter").onchange = renderLibrary;

    document.querySelector(
        '[data-meal-view="recipes"]'
    ).addEventListener("click", () => {

        if (!page.hidden && !busy) {
            loadRecipes();
        }
    });

    document.querySelector(
        '#app-navigation [data-tab="meals"]'
    ).addEventListener("click", () => {

        if (!page.hidden && !busy && !activeRecipe) {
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
                !activeRecipe) {

                loadRecipes();
            }
        }
    );

    window.familyRecipesV2 = {
        refresh: loadRecipes,
        openRecipe
    };

    console.log("Family Hub V2 Recipe Book initialized.");

})();
