const groceryEditFactors = {
    oz: 1,
    lb: 16,
    g: 1 / 28.349523125,
    kg: 1000 / 28.349523125,

    cup: 1,
    tbsp: 1 / 16,
    tsp: 1 / 48,
    ml: 1 / 236.5882365,
    l: 1000 / 236.5882365,
    "fl oz": 1 / 8
};

const groceryEditLabels = {
    oz: "Ounces",
    lb: "Pounds",
    g: "Grams",
    kg: "Kilograms",
    cup: "Cups",
    tbsp: "Tablespoons",
    tsp: "Teaspoons",
    ml: "Milliliters",
    l: "Liters",
    "fl oz": "Fluid ounces",
    each: "Individual items",
    clove: "Cloves",
    slice: "Slices",
    leaf: "Leaves"
};


function openGroceryEditor(item) {

    if (document.getElementById("grocery-edit-dialog")) {
        return;
    }

    const dialog = document.createElement("dialog");

    dialog.id = "grocery-edit-dialog";
    dialog.className = "grocery-edit-dialog";

    dialog.innerHTML = `
        <form class="grocery-edit-form">
            <h2>Edit Grocery Item</h2>
            <h3 class="edit-ingredient-name"></h3>

            <p class="edit-recipe-requirement"></p>

            <div class="grocery-edit-fields">
                <label>
                    Quantity
                    <input class="edit-quantity"
                           type="text"
                           inputmode="decimal"
                           autocomplete="off">
                </label>

                <label>
                    Measurement
                    <select class="edit-unit"></select>
                </label>
            </div>

            <div class="grocery-number-pad"></div>

            <p class="grocery-edit-error" role="alert"></p>

            <button type="button" class="edit-reset">
                Reset to Automatic
            </button>

            <div class="grocery-edit-actions">
                <button type="button" class="edit-cancel">
                    Cancel
                </button>

                <button type="submit" class="edit-save">
                    Save Changes
                </button>
            </div>
        </form>
    `;

    document.body.appendChild(dialog);

    const form = dialog.querySelector("form");
    const quantity = dialog.querySelector(".edit-quantity");
    const unit = dialog.querySelector(".edit-unit");
    const error = dialog.querySelector(".grocery-edit-error");

    dialog.querySelector(
        ".edit-ingredient-name"
    ).textContent = item.ingredient_name;

    dialog.querySelector(
        ".edit-recipe-requirement"
    ).textContent = `Automatic quantity: ${item.base_title}`;

    let initialUnit = item.shopping_unit || "each";
    let initialAmount = item.shopping_quantity;

    if (
        !item.override_active &&
        initialUnit === "oz" &&
        initialAmount >= 16
    ) {
        initialUnit = "lb";
        initialAmount /= 16;
    }

    quantity.value = initialAmount ?? "";

    for (const value of item.available_units) {

        const option = document.createElement("option");

        option.value = value;
        option.textContent =
            groceryEditLabels[value] || value;

        unit.appendChild(option);
    }

    unit.value = initialUnit;

    if (!unit.value) {
        unit.selectedIndex = 0;
    }

    let previousUnit = unit.value;

    unit.addEventListener("change", () => {

        const amount = Number(quantity.value);

        if (
            quantity.value.trim() &&
            Number.isFinite(amount)
        ) {

            const oldFactor =
                groceryEditFactors[previousUnit];

            const newFactor =
                groceryEditFactors[unit.value];

            if (
                oldFactor &&
                newFactor &&
                item.recipe_unit
            ) {
                quantity.value =
                    String(amount * oldFactor / newFactor);
            }
        }

        previousUnit = unit.value;
        error.textContent = "";
    });

    const keypad = dialog.querySelector(
        ".grocery-number-pad"
    );

    for (const key of [
        "1", "2", "3",
        "4", "5", "6",
        "7", "8", "9",
        ".", "0", "⌫"
    ]) {

        const button = document.createElement("button");

        button.type = "button";
        button.textContent = key;

        if (key === "⌫") {
            button.setAttribute("aria-label", "Backspace");
        }

        button.addEventListener("click", () => {

            if (key === "⌫") {

                quantity.value =
                    quantity.value.slice(0, -1);

            } else if (
                key !== "." ||
                !quantity.value.includes(".")
            ) {
                quantity.value += key;
            }

            error.textContent = "";
        });

        keypad.appendChild(button);
    }

    const clear = document.createElement("button");

    clear.type = "button";
    clear.textContent = "Clear";
    clear.className = "edit-clear-number";

    clear.addEventListener("click", () => {
        quantity.value = "";
        error.textContent = "";
    });

    keypad.appendChild(clear);

    let saving = false;

    async function save(data, endpoint = "quantity") {

        if (saving) return;

        saving = true;
        error.textContent = "";

        const controls = form.querySelectorAll(
            "button, input, select"
        );

        controls.forEach(control => {
            control.disabled = true;
        });

        try {

            const response = await fetch(
                `/api/groceries/${item.id}/${endpoint}`,
                {
                    method: "PATCH",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(data)
                }
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.error || "Unable to save quantity"
                );
            }

            dialog.close();

            await loadList("grocery");

        } catch (failure) {

            error.textContent = failure.message;

        } finally {

            saving = false;

            controls.forEach(control => {
                control.disabled = false;
            });
        }
    }

    form.addEventListener("submit", event => {

        event.preventDefault();

        const amount = Number(quantity.value);

        if (!Number.isFinite(amount) || amount <= 0) {

            error.textContent =
                "Enter a positive quantity.";

            return;
        }

        save({
            quantity: amount,
            unit: unit.value
        });
    });

    dialog.querySelector(".edit-reset")
        .addEventListener("click", () => {
            save({ reset: true });
        });

    dialog.querySelector(".edit-cancel")
        .addEventListener("click", () => {
            dialog.close();
        });

    dialog.addEventListener("cancel", event => {
        if (saving) event.preventDefault();
    });

    dialog.addEventListener("close", () => {
        dialog.remove();
    });


    const categorySection = document.createElement("div");

    categorySection.className = "grocery-category-edit";

    const categoryLabel = document.createElement("label");
    categoryLabel.textContent = "Shopping Category";

    const categorySelect = document.createElement("select");

    const automatic = document.createElement("option");

    automatic.value = "";
    automatic.textContent =
        `Automatic — ${item.automatic_category || item.category}`;

    categorySelect.appendChild(automatic);

    for (const category of item.available_categories) {

        if (category === "Completed") continue;

        const option = document.createElement("option");

        option.value = category;
        option.textContent = category;

        categorySelect.appendChild(option);
    }

    categorySelect.value = item.category_override || "";

    categoryLabel.appendChild(categorySelect);

    const categorySave = document.createElement("button");

    categorySave.type = "button";
    categorySave.className = "edit-save-category";
    categorySave.textContent = "Save Category";

    categorySave.addEventListener("click", () => {

        save({
            category: categorySelect.value || null
        }, "category");
    });

    categorySection.append(categoryLabel, categorySave);

    form.insertBefore(
        categorySection,
        form.querySelector(".grocery-edit-actions")
    );

    if (!item.available_units.length) {

        dialog.querySelector(".grocery-edit-fields")
            .style.display = "none";

        dialog.querySelector(".grocery-number-pad")
            .style.display = "none";

        dialog.querySelector(".edit-reset")
            .style.display = "none";

        dialog.querySelector(".edit-save")
            .style.display = "none";
    }


    if (item.ai_eligible) {

        const atlas = document.createElement("section");
        atlas.className = "grocery-atlas-section";

        const heading = document.createElement("h3");
        heading.textContent = "Atlas Ingredient Assistant";

        const explanation = document.createElement("p");
        explanation.textContent =
            "Unfamiliar ingredient. Ask Atlas for a suggestion.";

        const ask = document.createElement("button");
        ask.type = "button";
        ask.className = "atlas-ask-button";
        ask.textContent = "✦ Ask Atlas";

        const note = document.createElement("small");
        note.textContent =
            "Uses one AI request unless already cached.";

        const preview = document.createElement("div");
        preview.className = "atlas-suggestion-preview";

        const approve = document.createElement("button");
        approve.type = "button";
        approve.className = "atlas-approve-button";
        approve.textContent = "Approve and Remember";
        approve.hidden = true;

        async function identify(action) {

            if (saving) return;

            saving = true;
            error.textContent = "";

            const controls = Array.from(
                form.querySelectorAll("button, input, select")
            );

            const previousStates = controls.map(
                control => control.disabled
            );

            controls.forEach(control => {
                control.disabled = true;
            });

            ask.textContent = "Atlas is thinking...";

            try {

                const response = await fetch(
                    `/api/groceries/${item.id}/identify`,
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({ action })
                    }
                );

                const result = await response.json();

                if (!response.ok) {
                    throw new Error(
                        result.error || "Ingredient request failed"
                    );
                }

                if (action === "approve") {

                    dialog.close();
                    await loadList("grocery");
                    return;
                }

                preview.replaceChildren();

                for (const [label, field] of [
                    ["Category", "category"],
                    ["Description", "description"],
                    ["Measurement", "measurement"],
                    ["Packaging", "packaging"]
                ]) {

                    const title = document.createElement("strong");
                    title.textContent = label;

                    const value = document.createElement("p");
                    value.textContent =
                        result.suggestion[field];

                    preview.append(title, value);
                }

                const advisory = document.createElement("small");

                advisory.textContent =
                    "AI suggestion only. Approval remembers the category. "
                    + "Measurements remain unverified.";

                preview.appendChild(advisory);

                explanation.textContent = result.cached
                    ? "Saved suggestion — no additional API request."
                    : "Review Atlas's suggestion before approving.";

                approve.hidden = false;

            } catch (failure) {

                error.textContent = failure.message;

            } finally {

                saving = false;
                ask.textContent = "✦ Ask Atlas";

                controls.forEach((control, index) => {
                    control.disabled = previousStates[index];
                });
            }
        }

        ask.addEventListener("click", () => {
            identify("suggest");
        });

        approve.addEventListener("click", () => {
            identify("approve");
        });

        atlas.append(
            heading,
            explanation,
            ask,
            note,
            preview,
            approve
        );

        form.insertBefore(
            atlas,
            form.querySelector(".grocery-edit-actions")
        );
    }

    dialog.showModal();
}


function createGroceryEditButton(item) {

    const button = document.createElement("button");

    button.type = "button";
    button.className = "grocery-edit-button";
    button.textContent = "✎";

    button.setAttribute(
        "aria-label",
        `Edit ${item.title}`
    );

    button.addEventListener("click", () => {
        openGroceryEditor(item);
    });

    return button;
}
