let mealWeek = new Date();
mealWeek.setHours(0, 0, 0, 0);
mealWeek.setDate(mealWeek.getDate() - mealWeek.getDay());

let weeklyMeals = [];
let activeMealDate = null;

const mealWidget = document.createElement("button");

mealWidget.type = "button";
mealWidget.className = "card compact-widget meal-widget";

mealWidget.innerHTML = `
    <div class="compact-heading">
        <h2>Meal Planner</h2>
    </div>
    <div class="meal-preview-label">Tonight's Dinner</div>
    <div id="meal-preview-title">No dinner planned</div>
    <div class="meal-preview-link">Open weekly planner →</div>
`;

document.querySelector(".sidebar").appendChild(mealWidget);

const mealPanel = document.createElement("dialog");

mealPanel.id = "meal-panel";
mealPanel.className = "widget-panel meal-panel";

mealPanel.innerHTML = `
    <div class="meal-panel-content">
        <div class="meal-panel-header">
            <div>
                <h1>Weekly Meal Planner</h1>
                <p>Good food. Happy family.</p>
            </div>
            <button type="button" id="close-meal-panel">Close</button>
        </div>

        <div class="meal-navigation">
            <button type="button" id="previous-meal-week">❮</button>
            <h2 id="meal-week-label"></h2>
            <button type="button" id="next-meal-week">❯</button>
            <button type="button" id="current-meal-week">This Week</button>
        </div>

        <div id="meal-week-grid"></div>

        <section id="meal-editor" hidden>
            <h2 id="meal-editor-date"></h2>

            <form id="meal-form">
                <label for="meal-title">Dinner</label>

                <input id="meal-title"
                       placeholder="What are we having?"
                       maxlength="200"
                       autocomplete="off"
                       required>

                <h3>Ingredients</h3>

                <div id="meal-ingredient-fields"></div>

                <button type="button" id="add-meal-ingredient">
                    + Add Ingredient
                </button>

                <div class="meal-actions">
                    <button type="submit">Save Meal</button>
                    <button type="button" id="cancel-meal">Cancel</button>
                    <button type="button" id="delete-meal">Delete Meal</button>
                </div>
            </form>
        </section>

        <div id="meal-status" role="status"></div>
    </div>
`;

document.body.appendChild(mealPanel);

function mealDateString(value) {
    const year = value.getFullYear();
    const month = String(value.getMonth() + 1).padStart(2, "0");
    const day = String(value.getDate()).padStart(2, "0");

    return `${year}-${month}-${day}`;
}

function mealDateObject(value) {
    const [year, month, day] = value.split("-").map(Number);

    return new Date(year, month - 1, day);
}

function mealStatus(message) {
    document.getElementById("meal-status").textContent = message;
}

async function mealRequest(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.error || "Meal request failed");
    }

    return data;
}

async function loadMeals() {
    try {
        const today = mealDateString(new Date());

        const upcoming = await mealRequest(
            `/api/meals?start=${today}`
        );

        const dinner = upcoming.find(
            meal => meal.meal_date === today
        );

        document.getElementById("meal-preview-title").textContent =
            dinner ? dinner.title : "No dinner planned";

        if (mealPanel.open) {
            weeklyMeals = await mealRequest(
                `/api/meals?start=${mealDateString(mealWeek)}`
            );

            renderMealWeek();
        }

    } catch (error) {
        console.error(error);
        mealStatus(error.message);
    }
}

function mealButton(label, action, className = "") {
    const button = document.createElement("button");

    button.type = "button";
    button.textContent = label;
    button.className = className;
    button.addEventListener("click", action);

    return button;
}

function renderMealWeek() {
    const grid = document.getElementById("meal-week-grid");
    grid.replaceChildren();

    const end = new Date(mealWeek);
    end.setDate(end.getDate() + 6);

    const options = {
        month: "short",
        day: "numeric"
    };

    document.getElementById("meal-week-label").textContent =
        `${mealWeek.toLocaleDateString("en-US", options)} – ` +
        `${end.toLocaleDateString("en-US", options)}, ${end.getFullYear()}`;

    for (let index = 0; index < 7; index++) {
        const day = new Date(mealWeek);
        day.setDate(day.getDate() + index);

        const dateKey = mealDateString(day);

        const meal = weeklyMeals.find(
            item => item.meal_date === dateKey
        );

        const card = document.createElement("section");
        card.className = "meal-day-card";

        if (dateKey === mealDateString(new Date())) {
            card.classList.add("meal-today");
        }

        const heading = document.createElement("h3");

        heading.textContent = day.toLocaleDateString(
            "en-US",
            {
                weekday: "long",
                month: "short",
                day: "numeric"
            }
        );

        card.appendChild(heading);

        const title = document.createElement("h2");

        title.textContent = meal
            ? meal.title
            : "No meal planned";

        card.appendChild(title);

        if (meal && meal.ingredients.length) {
            const ingredientList = document.createElement("div");
            ingredientList.className = "meal-ingredient-list";

            const checkboxes = [];

            meal.ingredients.forEach(ingredient => {
                const row = document.createElement("label");
                row.className = "meal-ingredient-row";

                const checkbox = document.createElement("input");
                checkbox.type = "checkbox";
                checkbox.checked = !ingredient.transferred;
                checkbox.disabled = ingredient.transferred;

                if (ingredient.transferred) {
                    row.classList.add("ingredient-transferred");
                }

                checkboxes.push({
                    id: ingredient.id,
                    checkbox
                });

                const name = document.createElement("span");

                name.textContent = ingredient.name +
                    (ingredient.quantity
                        ? ` — ${ingredient.quantity}`
                        : "");

                row.append(checkbox, name);

                if (ingredient.transferred) {
                    const status = document.createElement("span");
                    status.className = "ingredient-transfer-status";

                    status.textContent = ingredient.purchased
                        ? "✓ Purchased"
                        : "✓ On grocery list";

                    row.appendChild(status);
                }
                ingredientList.appendChild(row);
            });

            card.appendChild(ingredientList);

            const transfer = mealButton(
                "Add Selected to Groceries",
                async () => {
                    const ids = checkboxes
                        .filter(item => item.checkbox.checked && !item.checkbox.disabled)
                        .map(item => item.id);

                    if (!ids.length) {
                        mealStatus("Select at least one ingredient.");
                        return;
                    }

                    transfer.disabled = true;

                    try {
                        const result = await mealRequest(
                            `/api/meals/${meal.id}/groceries`,
                            {
                                method: "POST",
                                headers: {
                                    "Content-Type": "application/json"
                                },
                                body: JSON.stringify({
                                    ingredient_ids: ids
                                })
                            }
                        );

                        await loadList("grocery");
                        await loadMeals();

                        mealStatus(
                            `${result.added} added, ` +
                            `${result.skipped} duplicates skipped.`
                        );

                    } catch (error) {
                        mealStatus(error.message);
                    } finally {
                        transfer.disabled = false;
                    }
                },
                "meal-transfer-button"
            );

            if (meal.ingredients.every(item => item.transferred)) {

                const confirmation = document.createElement("div");

                confirmation.className = "meal-transfer-complete";
                confirmation.textContent = "✓ All Ingredients Transferred";

                card.appendChild(confirmation);

            } else {
                card.appendChild(transfer);
            }
        }

        card.appendChild(
            mealButton(
                meal ? "Edit Meal" : "+ Plan Dinner",
                () => openMealEditor(dateKey, meal)
            )
        );

        if (meal) {

            const saveRecipe = mealButton(
                "Save to Recipe Book",
                () => {

                    try {

                        if (!window.familyRecipes) {

                            throw new Error(
                                "Recipe Book is unavailable."
                            );
                        }

                        window.familyRecipes.openFromMeal(meal);

                    } catch (error) {

                        mealStatus(error.message);
                    }
                },
                "meal-save-recipe-button"
            );

            card.appendChild(saveRecipe);
        }

        grid.appendChild(card);
    }
}

function bindMealKeyboard(input) {
    if (!keyboardInputs.includes(input.id)) {
        keyboardInputs.push(input.id);
    }

    input.addEventListener("focus", () => showKeyboard(input));
    input.addEventListener("click", () => showKeyboard(input));
}

let ingredientCounter = 0;

function addIngredientField(name = "", quantity = "") {
    ingredientCounter++;

    const row = document.createElement("div");
    row.className = "meal-ingredient-field";

    const nameInput = document.createElement("input");

    nameInput.id = `meal-name-${ingredientCounter}`;
    nameInput.className = "ingredient-name";
    nameInput.placeholder = "Ingredient";
    nameInput.maxLength = 150;
    nameInput.value = name;

    const quantityInput = document.createElement("input");

    quantityInput.id = `meal-quantity-${ingredientCounter}`;
    quantityInput.className = "ingredient-quantity";
    quantityInput.placeholder = "Quantity";
    quantityInput.maxLength = 49;
    quantityInput.value = quantity;

    bindMealKeyboard(nameInput);
    bindMealKeyboard(quantityInput);

    const remove = mealButton("×", () => {
        hideKeyboard();
        row.remove();
    });

    row.append(nameInput, quantityInput, remove);

    document.getElementById(
        "meal-ingredient-fields"
    ).appendChild(row);
}

function openMealEditor(dateKey, meal) {
    hideKeyboard();

    activeMealDate = dateKey;

    document.getElementById("meal-editor-date").textContent =
        mealDateObject(dateKey).toLocaleDateString(
            "en-US",
            {
                weekday: "long",
                month: "long",
                day: "numeric"
            }
        );

    document.getElementById("meal-title").value =
        meal ? meal.title : "";

    document.getElementById(
        "meal-ingredient-fields"
    ).replaceChildren();

    if (meal && meal.ingredients.length) {
        meal.ingredients.forEach(ingredient => {
            addIngredientField(
                ingredient.name,
                ingredient.quantity
            );
        });
    } else {
        addIngredientField();
    }

    document.getElementById("delete-meal").hidden = !meal;

    const editor = document.getElementById("meal-editor");

    editor.hidden = false;

    editor.scrollIntoView({
        behavior: "smooth",
        block: "start"
    });

    mealStatus("");
}

function closeMealEditor() {
    hideKeyboard();

    document.getElementById("meal-editor").hidden = true;

    activeMealDate = null;
}

bindMealKeyboard(document.getElementById("meal-title"));

document.getElementById(
    "add-meal-ingredient"
).addEventListener("click", () => {
    addIngredientField();
});

document.getElementById(
    "cancel-meal"
).addEventListener("click", closeMealEditor);

document.getElementById(
    "meal-form"
).addEventListener("submit", async event => {
    event.preventDefault();

    hideKeyboard();

    const title = document.getElementById(
        "meal-title"
    ).value.trim();

    const ingredients = Array.from(
        document.querySelectorAll(".meal-ingredient-field")
    ).map(row => ({
        name: row.querySelector(".ingredient-name").value.trim(),
        quantity: row.querySelector(".ingredient-quantity").value.trim()
    })).filter(item => item.name);

    if (!title || !activeMealDate) {
        return;
    }

    const submit = event.currentTarget.querySelector(
        'button[type="submit"]'
    );

    submit.disabled = true;

    try {
        await mealRequest(
            `/api/meals/${activeMealDate}`,
            {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    title,
                    ingredients
                })
            }
        );

        closeMealEditor();

        await loadMeals();

        await loadList("grocery");

        mealStatus("Dinner saved! Grocery list synchronized.");

    } catch (error) {
        mealStatus(error.message);
    } finally {
        submit.disabled = false;
    }
});

document.getElementById(
    "delete-meal"
).addEventListener("click", async () => {
    if (!activeMealDate) return;

    const button = document.getElementById("delete-meal");

    if (button.textContent !== "Confirm Delete") {
        button.textContent = "Confirm Delete";

        setTimeout(() => {
            button.textContent = "Delete Meal";
        }, 4000);

        return;
    }

    button.textContent = "Delete Meal";

    try {
        await mealRequest(
            `/api/meals/${activeMealDate}`,
            { method: "DELETE" }
        );

        closeMealEditor();

        await loadMeals();

        await loadList("grocery");

        mealStatus("Meal deleted. Grocery list synchronized.");

    } catch (error) {
        mealStatus(error.message);
    }
});

mealWidget.addEventListener("click", () => {
    mealPanel.showModal();
    loadMeals();
});

document.getElementById(
    "close-meal-panel"
).addEventListener("click", () => {
    closeMealEditor();
    mealPanel.close();
});

mealPanel.addEventListener("close", () => {
    closeMealEditor();
    loadMeals();
});

document.getElementById(
    "previous-meal-week"
).addEventListener("click", () => {
    closeMealEditor();
    mealWeek.setDate(mealWeek.getDate() - 7);
    loadMeals();
});

document.getElementById(
    "next-meal-week"
).addEventListener("click", () => {
    closeMealEditor();
    mealWeek.setDate(mealWeek.getDate() + 7);
    loadMeals();
});

document.getElementById(
    "current-meal-week"
).addEventListener("click", () => {
    closeMealEditor();

    mealWeek = new Date();

    mealWeek.setHours(0, 0, 0, 0);

    mealWeek.setDate(
        mealWeek.getDate() - mealWeek.getDay()
    );

    loadMeals();
});

loadMeals();
