(() => {

    const page = document.querySelector(
        '[data-page="meals"]'
    );

    if (!page) return;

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

    function todayKey() {
        const parts = new Intl.DateTimeFormat("en-US", {
            timeZone: "America/New_York",
            year: "numeric",
            month: "2-digit",
            day: "2-digit"
        }).formatToParts(new Date());

        const get = type =>
            parts.find(p => p.type === type).value;

        return `${get("year")}-${get("month")}-${get("day")}`;
    }

    function parseDate(value) {
        return new Date(`${value}T12:00:00Z`);
    }

    function dateKey(date) {
        return date.toISOString().slice(0, 10);
    }

    function shiftDate(value, offset) {
        const date = parseDate(value);
        date.setUTCDate(date.getUTCDate() + offset);
        return dateKey(date);
    }

    function weekStart(value) {
        return shiftDate(value, -parseDate(value).getUTCDay());
    }

    function formatDate(value, options) {
        return parseDate(value).toLocaleDateString(
            "en-US", {
                ...options,
                timeZone: "UTC"
            }
        );
    }

    async function request(url, options = {}) {

        const response = await fetch(url, {
            cache: "no-store",
            ...options
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Meal request failed."
            );
        }

        return result;
    }

    let start = weekStart(todayKey());
    let meals = [];
    let activeView = "planner";
    let expanded = new Set();
    let version = 0;
    let loading = false;
    let busy = false;

    page.innerHTML = `
        <div class="mv-heading">
            <h1>Meals</h1>
        </div>

        <p class="muted">
            Plan together. Eat together.
        </p>

        <div class="mv-tabs">
            <button type="button"
                    data-meal-view="planner"
                    aria-pressed="true">
                Meal planner
            </button>

            <button type="button"
                    data-meal-view="recipes"
                    aria-pressed="false">
                Recipe book
            </button>
        </div>

        <section id="mv-planner">

            <div class="mv-toolbar">
                <button type="button"
                        id="mv-prev"
                        aria-label="Previous week">‹</button>

                <h2 id="mv-week-label"></h2>

                <button type="button"
                        id="mv-next"
                        aria-label="Next week">›</button>
            </div>

            <button type="button"
                    id="mv-current"
                    class="mv-secondary">
                This week
            </button>

            <div id="mv-featured"></div>

            <div class="mv-section-heading">
                <h2>Weekly plan</h2>
                <span id="mv-week-count"
                      class="muted"></span>
            </div>

            <section id="mv-editor" hidden></section>

            <div id="mv-days"></div>

            <section class="overview-section">
                <h2>Weekly shopping</h2>

                <p class="muted">
                    Combine your meal ingredients into
                    one shared shopping list.
                </p>

                <button type="button"
                        id="mv-transfer-week"
                        class="mv-primary">
                    Add entire week to groceries
                </button>
            </section>

            <p id="mv-status" role="status"></p>

        </section>

        <section id="mv-recipes" hidden>

            <h2>Family recipe book</h2>

            <p class="muted">
                Your favorite recipes will appear here.
                Recipe library integration is next.
            </p>

        </section>
    `;

    const find = selector => page.querySelector(selector);

    const days = find("#mv-days");
    const featured = find("#mv-featured");
    const status = find("#mv-status");
    const editor = find("#mv-editor");

    let editingDate = null;

    function closeMealEditor() {
        editingDate = null;
        editor.hidden = true;
        editor.replaceChildren();
    }

    function discardEditor() {

        if (editor.hidden) return true;

        if (!window.confirm("Discard unsaved meal changes?")) {
            return false;
        }

        closeMealEditor();
        return true;
    }

    function openMealEditor(date, meal) {

        if (busy || loading) return;

        if (!discardEditor()) return;

        editingDate = date;

        editor.innerHTML = `
            <p id="mv-editor-date"
               class="mv-editor-date"></p>

            <h2 id="mv-editor-heading"></h2>

            <form id="mv-meal-form">

                <label for="mv-meal-title">Meal name</label>

                <input id="mv-meal-title"
                       maxlength="200"
                       autocomplete="off"
                       placeholder="What are we having?"
                       required>

                <section class="mv-eva-generation">

                    <h3>✦ Cook with EVA</h3>

                    <label for="mv-eva-servings">
                        Servings
                    </label>

                    <input id="mv-eva-servings"
                           type="number"
                           min="1"
                           max="100"
                           step="1"
                           placeholder="Optional">

                    <button type="button"
                            id="mv-eva-generate"
                            class="mv-primary">
                        Generate recipe with EVA
                    </button>

                    <p class="muted">
                        EVA can generate complete recipes
                        for 1–12 servings.
                    </p>

                    <p id="mv-eva-status"
                       role="status"></p>

                </section>

                <h3>Ingredients</h3>

                <div id="mv-ingredient-fields"></div>

                <button type="button"
                        id="mv-add-ingredient"
                        class="mv-secondary">
                    + Add ingredient
                </button>

                <div class="mv-recipe-times">

                    <label>
                        Prep (minutes)
                        <input id="mv-prep-time"
                               type="number"
                               min="0"
                               max="10080"
                               step="1"
                               value="0"
                               required>
                    </label>

                    <label>
                        Cook (minutes)
                        <input id="mv-cook-time"
                               type="number"
                               min="0"
                               max="10080"
                               step="1"
                               value="0"
                               required>
                    </label>

                </div>

                <h3>Cooking instructions</h3>

                <p class="muted">
                    Enter one cooking step per line.
                </p>

                <textarea id="mv-cooking-steps"
                          rows="8"
                          placeholder="Cooking instructions..."></textarea>

                <h3>Recipe notes</h3>

                <textarea id="mv-recipe-notes"
                          rows="4"
                          maxlength="10000"
                          placeholder="Tips, substitutions and leftovers..."></textarea>

                <p id="mv-editor-error"
                   class="mv-error"
                   role="alert"></p>

                <div class="mv-editor-actions">

                    <button type="button"
                            id="mv-cancel-editor"
                            class="mv-secondary">
                        Cancel
                    </button>

                    <button type="submit"
                            class="mv-primary">
                        Save dinner
                    </button>

                </div>

                <button type="button"
                        id="mv-delete-meal"
                        class="mv-danger">
                    Delete meal
                </button>

                <div id="mv-delete-confirmation" hidden>

                    <p>
                        Permanently remove this meal?
                        Grocery requirements will be reconciled.
                    </p>

                    <button type="button"
                            id="mv-confirm-delete"
                            class="mv-danger">
                        Confirm deletion
                    </button>

                    <button type="button"
                            id="mv-cancel-delete"
                            class="mv-secondary">
                        Keep meal
                    </button>

                </div>

            </form>
        `;

        find("#mv-editor-date").textContent =
            formatDate(date, {
                weekday: "long",
                month: "long",
                day: "numeric"
            }).toUpperCase();

        find("#mv-editor-heading").textContent =
            meal ? "Edit dinner" : "Plan dinner";

        find("#mv-meal-title").value =
            meal?.title || "";

        find("#mv-delete-meal").hidden = !meal;

        const savedDetails = meal?.recipe_details;

        find("#mv-eva-servings").value =
            savedDetails?.servings ?? "";

        find("#mv-prep-time").value =
            savedDetails?.prep_time ?? 0;

        find("#mv-cook-time").value =
            savedDetails?.cook_time ?? 0;

        find("#mv-cooking-steps").value =
            (savedDetails?.steps || []).join("\\n");

        find("#mv-recipe-notes").value =
            savedDetails?.notes || "";

        const fields = find("#mv-ingredient-fields");
        const errorBox = find("#mv-editor-error");

        function addIngredient(name = "", quantity = "") {

            if (fields.children.length >= 100) {
                errorBox.textContent =
                    "Maximum 100 ingredients per meal.";
                return;
            }

            const row = el(
                "div", "", "mv-ingredient-field"
            );

            const nameInput = document.createElement("input");

            nameInput.className = "mv-ingredient-name";
            nameInput.placeholder = "Ingredient";
            nameInput.maxLength = 150;
            nameInput.value = name;

            nameInput.setAttribute(
                "aria-label", "Ingredient name"
            );

            const quantityInput =
                document.createElement("input");

            quantityInput.className =
                "mv-ingredient-quantity";

            quantityInput.placeholder = "Quantity";
            quantityInput.maxLength = 49;
            quantityInput.value = quantity;

            quantityInput.setAttribute(
                "aria-label", "Ingredient quantity"
            );

            const remove = button(
                "×",
                () => row.remove(),
                "mv-remove-ingredient"
            );

            remove.setAttribute(
                "aria-label", "Remove ingredient"
            );

            row.append(
                nameInput,
                quantityInput,
                remove
            );

            fields.appendChild(row);
        }

        for (const ingredient of meal?.ingredients || []) {

            addIngredient(
                ingredient.name,
                ingredient.quantity || ""
            );
        }

        if (!fields.children.length) {
            addIngredient();
        }

        find("#mv-add-ingredient").onclick =
            () => addIngredient();

        find("#mv-eva-generate").onclick =
            async () => {

                if (busy) return;

                const title =
                    find("#mv-meal-title").value.trim();

                const servings = Number(
                    find("#mv-eva-servings").value
                );

                const aiStatus =
                    find("#mv-eva-status");

                if (!title) {

                    aiStatus.textContent =
                        "Enter a meal name first.";

                    return;
                }

                if (
                    !Number.isInteger(servings) ||
                    servings < 1 ||
                    servings > 12
                ) {

                    aiStatus.textContent =
                        "Choose 1–12 servings.";

                    return;
                }

                if (
                    [...fields.children].some(row =>
                        row.querySelector(
                            ".mv-ingredient-name"
                        ).value.trim()
                    ) ||
                    find("#mv-cooking-steps").value.trim()
                ) {

                    if (!window.confirm(
                        "Replace the current draft ingredients and instructions?"
                    )) return;
                }

                setBusy(true);

                aiStatus.textContent =
                    "EVA is preparing your complete recipe...";

                try {

                    const recipe = await request(
                        "/api/meals/generate",
                        {
                            method: "POST",
                            headers: {
                                "Content-Type": "application/json"
                            },
                            body: JSON.stringify({
                                title,
                                servings
                            })
                        }
                    );

                    if (
                        !Array.isArray(recipe.ingredients) ||
                        !Array.isArray(recipe.steps) ||
                        !recipe.steps.length
                    ) {

                        throw new Error(
                            "EVA returned an incomplete recipe."
                        );
                    }

                    find("#mv-meal-title").value =
                        recipe.title;

                    find("#mv-eva-servings").value =
                        recipe.servings;

                    find("#mv-prep-time").value =
                        recipe.prep_time;

                    find("#mv-cook-time").value =
                        recipe.cook_time;

                    find("#mv-cooking-steps").value =
                        recipe.steps.join("\\n");

                    find("#mv-recipe-notes").value =
                        recipe.notes || "";

                    fields.replaceChildren();

                    for (const ingredient of recipe.ingredients) {

                        addIngredient(
                            ingredient.name,
                            ingredient.quantity
                        );
                    }

                    aiStatus.textContent =
                        "Recipe ready! Review and save your dinner.";

                } catch (error) {

                    aiStatus.textContent = error.message;

                } finally {

                    setBusy(false);
                }
            };

        find("#mv-cancel-editor").onclick =
            discardEditor;

        find("#mv-meal-form").onsubmit =
            async event => {

                event.preventDefault();

                if (busy) return;

                errorBox.textContent = "";

                const title =
                    find("#mv-meal-title").value.trim();

                if (!title) {
                    errorBox.textContent =
                        "Enter a meal name.";
                    return;
                }

                const ingredients = [
                    ...fields.children
                ].map(row => ({

                    name: row.querySelector(
                        ".mv-ingredient-name"
                    ).value.trim(),

                    quantity: row.querySelector(
                        ".mv-ingredient-quantity"
                    ).value.trim()
                }));

                if (ingredients.some(
                    item => !item.name && item.quantity
                )) {

                    errorBox.textContent =
                        "Enter a name for every ingredient with a quantity.";

                    return;
                }

                const targetDate = editingDate;

                setBusy(true);

                try {

                    await request(
                        `/api/meals/${targetDate}`,
                        {
                            method: "PUT",
                            headers: {
                                "Content-Type":
                                    "application/json"
                            },
                            body: JSON.stringify({
                                title,
                                ingredients:
                                    ingredients.filter(
                                        item => item.name
                                    ),

                                recipe_details: {

                                    servings: find(
                                        "#mv-eva-servings"
                                    ).value
                                        ? Number(find(
                                            "#mv-eva-servings"
                                        ).value)
                                        : null,

                                    prep_time: Number(
                                        find("#mv-prep-time").value
                                    ),

                                    cook_time: Number(
                                        find("#mv-cook-time").value
                                    ),

                                    steps: find(
                                        "#mv-cooking-steps"
                                    ).value
                                     .split("\\n")
                                     .map(step => step.trim())
                                     .filter(Boolean),

                                    notes: find(
                                        "#mv-recipe-notes"
                                    ).value.trim()
                                }
                            })
                        }
                    );

                    expanded.add(targetDate);

                    closeMealEditor();

                    await loadWeek();

                    status.textContent =
                        "Dinner saved. Grocery requirements synchronized.";

                } catch (error) {

                    errorBox.textContent =
                        error.message;

                } finally {

                    setBusy(false);
                }
            };

        find("#mv-delete-meal").onclick = () => {

            if (busy) return;

            find("#mv-delete-confirmation").hidden =
                false;

            find("#mv-delete-meal").hidden = true;
        };

        find("#mv-cancel-delete").onclick = () => {

            find("#mv-delete-confirmation").hidden =
                true;

            find("#mv-delete-meal").hidden = false;
        };

        find("#mv-confirm-delete").onclick =
            async () => {

                if (busy || !editingDate) return;

                const targetDate = editingDate;

                setBusy(true);

                try {

                    await request(
                        `/api/meals/${targetDate}`,
                        { method: "DELETE" }
                    );

                    expanded.delete(targetDate);

                    closeMealEditor();

                    await loadWeek();

                    status.textContent =
                        "Meal deleted. Grocery requirements synchronized.";

                } catch (error) {

                    errorBox.textContent =
                        error.message;

                } finally {

                    setBusy(false);
                }
            };

        editor.hidden = false;

        editor.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
    }

    function setBusy(value) {

        busy = value;

        page.querySelectorAll(
            "#mv-planner button, #mv-planner input, #mv-planner textarea"
        ).forEach(control => {
            if (value && !control.disabled) {
                control.dataset.mvLocked = "1";
                control.disabled = true;
            } else if (
                !value && control.dataset.mvLocked
            ) {
                control.disabled = false;
                delete control.dataset.mvLocked;
            }
        });
    }

    function renderFeatured() {

        featured.replaceChildren();

        const today = todayKey();

        if (today < start ||
            today > shiftDate(start, 6)) return;

        const dinner = meals.find(
            meal => meal.meal_date === today
        );

        const card = el("section", "", "mv-featured");

        card.append(
            el("span", "TONIGHT'S DINNER", "mv-eyebrow"),
            el("h2", dinner
                ? dinner.title
                : "No dinner planned")
        );

        if (dinner) {

            card.appendChild(
                el("p",
                    `${dinner.ingredients.length} ingredients`)
            );

            card.appendChild(
                button("View dinner recipe", () => {

                    expanded.add(today);
                    renderWeek();

                    days.querySelector(
                        `[data-date="${today}"]`
                    )?.scrollIntoView({
                        behavior: "smooth",
                        block: "nearest"
                    });

                }, "mv-featured-button")
            );
        }

        featured.appendChild(card);
    }

    function renderWeek() {

        const end = shiftDate(start, 6);

        find("#mv-week-label").textContent =
            `${formatDate(start, {
                month: "short", day: "numeric"
            })} – ${formatDate(end, {
                month: "short", day: "numeric"
            })}`;

        find("#mv-week-count").textContent =
            loading ? "" : `${meals.length}/7 planned`;

        days.replaceChildren();

        if (loading) {
            featured.replaceChildren();
            days.appendChild(
                el("p", "Loading meal plan...", "muted")
            );
            return;
        }

        renderFeatured();

        for (let index = 0; index < 7; index++) {

            const date = shiftDate(start, index);

            const meal = meals.find(
                item => item.meal_date === date
            );

            const card = el("section", "", "mv-day");

            card.dataset.date = date;

            if (date === todayKey()) {
                card.classList.add("mv-today");
            }

            const header = button("", () => {

                if (busy) return;

                if (expanded.has(date)) {
                    expanded.delete(date);
                } else {
                    expanded.add(date);
                }

                renderWeek();

            }, "mv-day-header");

            header.setAttribute(
                "aria-expanded",
                String(expanded.has(date))
            );

            const badge = el("div", "", "mv-date-badge");

            badge.append(
                el("span", formatDate(date, {
                    weekday: "short"
                }).toUpperCase()),

                el("strong", formatDate(date, {
                    day: "numeric"
                }))
            );

            const info = el("div", "", "mv-day-info");

            info.append(
                el("strong",
                    meal ? meal.title : "No meal planned"),

                el("span",
                    meal
                        ? `${meal.ingredients.length} ingredients`
                        : "Dinner not scheduled",
                    "muted")
            );

            header.append(
                badge,
                info,
                el("span",
                    expanded.has(date) ? "−" : "›",
                    "mv-chevron")
            );

            card.appendChild(header);

            if (expanded.has(date)) {

                const details = el(
                    "div", "", "mv-meal-details"
                );

                if (!meal) {

                    details.appendChild(
                        button(
                            "+ Plan dinner",
                            () => openMealEditor(date, null),
                            "mv-primary"
                        )
                    );

                } else {

                    const selections = [];

                    for (const ingredient of meal.ingredients) {

                        const row = el(
                            "label", "", "mv-ingredient"
                        );

                        const checkbox =
                            document.createElement("input");

                        checkbox.type = "checkbox";
                        checkbox.checked =
                            !ingredient.transferred;

                        checkbox.disabled =
                            Boolean(ingredient.transferred);

                        selections.push({
                            id: ingredient.id,
                            checkbox
                        });

                        const info = el(
                            "div", "", "mv-ingredient-info"
                        );

                        info.appendChild(
                            el("span",
                                ingredient.name +
                                (ingredient.quantity
                                    ? ` — ${ingredient.quantity}`
                                    : ""))
                        );

                        if (ingredient.transferred) {

                            info.appendChild(
                                el("small",
                                    ingredient.purchased
                                        ? "Purchased"
                                        : "On grocery list",
                                    "mv-ingredient-status")
                            );
                        }

                        row.append(checkbox, info);
                        details.appendChild(row);
                    }

                    if (!meal.ingredients.length) {

                        details.appendChild(
                            el("p", "No ingredients added.", "muted")
                        );

                    } else if (
                        meal.ingredients.every(
                            item => item.transferred
                        )
                    ) {

                        details.appendChild(
                            el("p",
                                "All ingredients transferred.",
                                "mv-ingredient-status")
                        );

                    } else {

                        details.appendChild(
                            button(
                                "Add selected to groceries",
                                async () => {

                                    if (busy) return;

                                    const ids = selections
                                        .filter(item =>
                                            item.checkbox.checked &&
                                            !item.checkbox.disabled)
                                        .map(item => item.id);

                                    if (!ids.length) {
                                        status.textContent =
                                            "Select at least one ingredient.";
                                        return;
                                    }

                                    setBusy(true);

                                    try {

                                        await request(
                                            `/api/meals/${meal.id}/groceries`,
                                            {
                                                method: "POST",
                                                headers: {
                                                    "Content-Type":
                                                        "application/json"
                                                },
                                                body: JSON.stringify({
                                                    ingredient_ids: ids
                                                })
                                            }
                                        );

                                        await loadWeek();

                                        status.textContent =
                                            "Grocery requirements processed.";

                                    } catch (error) {

                                        status.textContent =
                                            error.message;

                                    } finally {
                                        setBusy(false);
                                    }
                                },
                                "mv-secondary"
                            )
                        );
                    }
                }

                if (meal) {

                    details.appendChild(
                        button(
                            "Edit dinner",
                            () => openMealEditor(date, meal),
                            "mv-secondary"
                        )
                    );
                }

                if (meal) {

                    details.appendChild(
                        button(
                            "Save to recipe book",
                            () => {

                                if (busy || loading) return;

                                try {

                                    window.familyRecipesV2
                                        .openFromMeal(meal);

                                } catch (error) {

                                    status.textContent =
                                        error.message;
                                }
                            },
                            "mv-secondary"
                        )
                    );
                }

                if (meal?.recipe_details) {

                    const recipe = meal.recipe_details;

                    const cooking = el(
                        "section", "", "mv-cooking-mode"
                    );

                    cooking.appendChild(
                        el("h3", "Cooking instructions")
                    );

                    const summary = [
                        recipe.servings
                            ? `${recipe.servings} servings`
                            : "",
                        `${recipe.prep_time} min prep`,
                        `${recipe.cook_time} min cook`
                    ].filter(Boolean).join(" · ");

                    cooking.appendChild(
                        el("p", summary, "muted")
                    );

                    for (const [index, step] of
                         recipe.steps.entries()) {

                        const row = el(
                            "label", "", "mv-cooking-step"
                        );

                        const checkbox =
                            document.createElement("input");

                        checkbox.type = "checkbox";

                        const instruction = el(
                            "span", `${index + 1}. ${step}`
                        );

                        checkbox.onchange = () => {
                            row.classList.toggle(
                                "mv-step-complete",
                                checkbox.checked
                            );
                        };

                        row.append(checkbox, instruction);

                        cooking.appendChild(row);
                    }

                    if (!recipe.steps.length) {

                        cooking.appendChild(
                            el("p",
                                "No instructions saved yet.",
                                "muted")
                        );
                    }

                    if (recipe.notes) {

                        cooking.append(
                            el("h3", "Recipe notes"),
                            el("p",
                                recipe.notes,
                                "mv-cooking-notes")
                        );
                    }

                    details.appendChild(cooking);
                }

                card.appendChild(details);
            }

            days.appendChild(card);
        }

        if (busy) setBusy(true);
    }

    async function loadWeek() {

        const id = ++version;

        loading = true;
        status.textContent = "";
        renderWeek();

        try {

            const data = await request(
                `/api/meals?start=${start}`
            );

            if (id !== version) return;

            if (!Array.isArray(data)) {
                throw new Error("Invalid meal response.");
            }

            meals = data;
            loading = false;
            renderWeek();

        } catch (error) {

            if (id !== version) return;

            loading = false;
            meals = [];

            featured.replaceChildren();
            days.replaceChildren(
                el("p",
                    "Unable to load this week's meals.",
                    "muted")
            );

            find("#mv-week-count").textContent = "";

            status.textContent = error.message;
        }
    }

    function changeWeek(offset) {

        if (busy || !discardEditor()) return;

        if (window.familyEvaWeek &&
            !window.familyEvaWeek.canChangeWeek()) return;

        window.familyEvaWeek?.clear();

        start = shiftDate(start, offset * 7);

        expanded.clear();
        loadWeek();
    }

    find("#mv-prev").onclick = () => changeWeek(-1);
    find("#mv-next").onclick = () => changeWeek(1);

    find("#mv-current").onclick = () => {

        if (busy) return;

        if (!discardEditor()) return;

        if (window.familyEvaWeek &&
            !window.familyEvaWeek.canChangeWeek()) return;

        window.familyEvaWeek?.clear();

        start = weekStart(todayKey());
        expanded.clear();

        loadWeek();
    };

    find("#mv-transfer-week").onclick = async () => {

        if (busy || loading) return;

        if (!meals.length) {
            status.textContent =
                "No meals planned for this week.";
            return;
        }

        if (!window.confirm(
            "Add required ingredients for this week to groceries?"
        )) return;

        setBusy(true);

        status.textContent = "Preparing shopping list...";

        try {

            const result = await request(
                "/api/meals/weekly-groceries",
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({ start })
                }
            );

            await loadWeek();

            status.textContent =
                `Shopping list updated. ` +
                `${result.added ?? 0} requirements processed, ` +
                `${result.skipped ?? 0} skipped.`;

        } catch (error) {

            status.textContent = error.message;

        } finally {
            setBusy(false);
        }
    };

    page.querySelectorAll("[data-meal-view]")
        .forEach(control => {

            control.onclick = () => {

                if (busy) return;

                if (control.dataset.mealView !== activeView &&
                    !discardEditor()) return;

                activeView = control.dataset.mealView;

                find("#mv-planner").hidden =
                    activeView !== "planner";

                find("#mv-recipes").hidden =
                    activeView !== "recipes";

                page.querySelectorAll("[data-meal-view]")
                    .forEach(tab => {

                        tab.setAttribute(
                            "aria-pressed",
                            String(tab.dataset.mealView === activeView)
                        );
                    });

                if (activeView === "planner") {
                    loadWeek();
                }
            };
        });

    document.querySelector(
        '#app-navigation [data-tab="meals"]'
    ).addEventListener("click", () => {

        if (!busy && activeView === "planner") {
            loadWeek();
        }
    });

    document.addEventListener(
        "visibilitychange", () => {

            if (!document.hidden &&
                !page.hidden &&
                !busy &&
                activeView === "planner") {

                loadWeek();
            }
        }
    );

    window.familyMealsV2 = {
        refresh: loadWeek,
        getWeekStart: () => start,
        isEditing: () => !editor.hidden || busy || loading,
        setWeeklyBusy: setBusy,
        request,
        todayKey,
        shiftDate,
        weekStart
    };

    console.log("Family Hub V2 Meals initialized.");

})();
