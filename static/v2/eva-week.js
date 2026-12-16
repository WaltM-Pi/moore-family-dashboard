(() => {

    const hub = window.familyMealsV2;

    if (!hub) return;

    const container = document.querySelector("#mv-planner");

    if (!container) return;

    const panel = document.createElement("section");

    panel.className = "ev-week-panel";

    panel.innerHTML = `
        <div class="ev-week-header">
            <h2>✦ Plan your week with EVA</h2>
            <p class="muted">
                Seven dinners. Less planning. More family time.
            </p>
        </div>

        <div class="ev-week-options">

            <label>Servings
                <input id="ev-servings"
                       type="number"
                       min="1"
                       max="12"
                       value="3">
            </label>

            <label>Cuisine
                <select id="ev-cuisine">
                    <option>Any</option>
                    <option>American</option>
                    <option>Italian</option>
                    <option>Mexican</option>
                    <option>Asian</option>
                    <option>Mediterranean</option>
                    <option>Indian</option>
                    <option>German</option>
                </select>
            </label>

            <label>Protein
                <select id="ev-protein">
                    <option>Any</option>
                    <option>Beef</option>
                    <option>Turkey</option>
                    <option>Pork</option>
                    <option>Chicken</option>
                    <option>Seafood</option>
                    <option>Vegetarian</option>
                </select>
            </label>

            <label>Maximum meal time
                <select id="ev-minutes">
                    <option value="30">30 minutes</option>
                    <option value="45">45 minutes</option>
                    <option value="60" selected>60 minutes</option>
                    <option value="90">90 minutes</option>
                    <option value="240">Any time</option>
                </select>
            </label>

        </div>

        <button id="ev-generate"
                type="button"
                class="mv-primary">
            Generate weekly dinners
        </button>

        <button id="ev-discover"
                type="button"
                class="mv-secondary">
            Discover more dinner ideas
        </button>

        <p class="muted">
            Only empty dinner dates will be filled.
            Review recipes before saving.
        </p>

        <p id="ev-status" role="status"></p>

        <div id="ev-results"></div>

        <button id="ev-save"
                type="button"
                class="mv-primary"
                hidden>
            Save selected dinners
        </button>

    `;

    document.querySelector("#mv-featured")
        .after(panel);

    const find = selector =>
        panel.querySelector(selector);

    let drafts = [];
    let suggestions = [];
    let busy = false;
    let planStart = null;
    let settings = null;

    function element(tag, text = "", className = "") {

        const node = document.createElement(tag);

        node.textContent = text;
        node.className = className;

        return node;
    }

    function button(text, action) {

        const node = element(
            "button", text, "mv-secondary"
        );

        node.type = "button";
        node.onclick = action;

        return node;
    }

    function status(message) {

        find("#ev-status").textContent = message;
    }

    function lock(value) {

        busy = value;

        panel.querySelectorAll(
            "button, input, select"
        ).forEach(node => {

            if (value && !node.disabled) {

                node.dataset.evLocked = "1";
                node.disabled = true;

            } else if (
                !value && node.dataset.evLocked
            ) {

                node.disabled = false;
                delete node.dataset.evLocked;
            }
        });

        hub.setWeeklyBusy(value);
    }

    function filters() {

        const servings = Number(
            find("#ev-servings").value
        );

        if (
            !Number.isInteger(servings) ||
            servings < 1 ||
            servings > 12
        ) {

            throw new Error(
                "Choose between 1 and 12 servings."
            );
        }

        return {
            servings,
            cuisine: find("#ev-cuisine").value,
            protein: find("#ev-protein").value,
            minutes: Number(
                find("#ev-minutes").value
            )
        };
    }

    async function post(url, data) {

        return hub.request(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(data)
        });
    }

    function eligible(meal) {

        const cuisine =
            String(meal.cuisine || "").toLowerCase();

        const protein =
            String(meal.protein || "").toLowerCase();

        return (
            (
                settings.cuisine === "Any" ||
                cuisine.includes(
                    settings.cuisine.toLowerCase()
                )
            ) &&
            (
                settings.protein === "Any"
                    ? !/chicken|seafood|fish|salmon|shrimp/
                        .test(protein)
                    : protein.includes(
                        settings.protein.toLowerCase()
                    )
            ) &&
            meal.cooking_minutes <= settings.minutes
        );
    }

    function chooseSuggestion(excluded = []) {

        const used = new Set([
            ...excluded.map(
                title => title.trim().toLowerCase()
            ),
            ...drafts.flatMap(draft => [
                draft.idea?.title,
                draft.recipe?.title
            ]).filter(Boolean).map(
                title => title.trim().toLowerCase()
            )
        ]);

        const available = suggestions.filter(
            meal => eligible(meal) &&
                !used.has(meal.title.trim().toLowerCase())
        );

        if (!available.length) return null;

        const weighted = available.flatMap(
            meal => meal.favorite
                ? [meal, meal, meal]
                : [meal]
        );

        return weighted[
            Math.floor(Math.random() * weighted.length)
        ];
    }

    async function generateRecipe(idea) {

        const recipe = await post(
            "/api/meals/generate",
            {
                title: idea.title,
                servings: settings.servings
            }
        );

        if (
            !recipe.title ||
            !Array.isArray(recipe.ingredients) ||
            !Array.isArray(recipe.steps) ||
            !recipe.steps.length
        ) {

            throw new Error(
                "EVA returned an incomplete recipe."
            );
        }

        if (
            recipe.prep_time + recipe.cook_time >
            settings.minutes
        ) {

            throw new Error(
                "Recipe exceeds your requested time limit."
            );
        }

        return recipe;
    }

    function render() {

        const results = find("#ev-results");

        results.replaceChildren();

        for (const draft of drafts) {

            const card = element(
                "article", "", "ev-dinner"
            );

            const date = new Date(
                draft.date + "T12:00:00Z"
            ).toLocaleDateString("en-US", {
                weekday: "long",
                month: "short",
                day: "numeric",
                timeZone: "UTC"
            });

            card.appendChild(
                element("p", date, "ev-date")
            );

            if (draft.saved) {

                card.append(
                    element("h3", draft.recipe.title),
                    element("p", "✓ Saved to meal planner")
                );

                results.appendChild(card);

                continue;
            }

            if (draft.recipe) {

                const recipe = draft.recipe;

                const selection = element(
                    "label", "", "ev-selection"
                );

                const check =
                    document.createElement("input");

                check.type = "checkbox";
                check.checked = draft.selected;

                check.onchange = () => {

                    draft.selected = check.checked;

                    updateSaveButton();
                };

                selection.append(
                    check,
                    element("strong", recipe.title)
                );

                card.append(
                    selection,
                    element(
                        "p",
                        `${recipe.servings} servings · ` +
                        `${recipe.prep_time + recipe.cook_time} min`,
                        "muted"
                    )
                );

                const details =
                    document.createElement("details");

                details.appendChild(
                    element("summary", "Review full recipe")
                );

                details.appendChild(
                    element("h4", "Ingredients")
                );

                for (const ingredient of recipe.ingredients) {

                    details.appendChild(
                        element(
                            "p",
                            `${ingredient.name} — ${ingredient.quantity}`
                        )
                    );
                }

                details.appendChild(
                    element("h4", "Cooking instructions")
                );

                const steps = element("ol");

                for (const step of recipe.steps) {

                    steps.appendChild(
                        element("li", step)
                    );
                }

                details.appendChild(steps);

                if (recipe.notes) {

                    details.append(
                        element("h4", "Recipe notes"),
                        element("p", recipe.notes)
                    );
                }

                card.appendChild(details);

            } else {

                card.appendChild(
                    element(
                        "h3",
                        draft.idea?.title || "Dinner not generated"
                    )
                );
            }

            if (draft.error) {

                card.appendChild(
                    element(
                        "p", draft.error, "mv-error"
                    )
                );
            }

            card.appendChild(
                button(
                    "↻ Try another dinner",
                    () => regenerate(draft)
                )
            );

            if (draft.idea) {

                const photo = element(
                    "div", "", "ev-photo"
                );

                card.append(
                    button(
                        "View meal photo",
                        () => showPhoto(draft.idea, photo)
                    ),
                    photo
                );
            }

            results.appendChild(card);
        }

        updateSaveButton();

        if (busy) lock(true);
    }

    function updateSaveButton() {

        const count = drafts.filter(
            draft => draft.recipe &&
                draft.selected &&
                !draft.saved
        ).length;

        const save = find("#ev-save");

        save.hidden = !count;

        save.textContent =
            `Save ${count} selected dinner${count === 1 ? "" : "s"}`;
    }

    async function regenerate(draft) {

        if (busy || draft.saved) return;

        lock(true);

        try {

            const idea = chooseSuggestion();

            if (!idea) {

                throw new Error(
                    "No more matching ideas. Discover additional meals."
                );
            }

            status(`EVA is preparing ${idea.title}...`);

            const recipe = await generateRecipe(idea);

            draft.idea = idea;
            draft.recipe = recipe;
            draft.selected = true;
            draft.error = "";

            status("Replacement dinner ready for review.");

        } catch (error) {

            draft.error = error.message;
            status(error.message);

        } finally {

            render();
            lock(false);
        }
    }

    async function showPhoto(idea, container) {

        if (container.dataset.loading === "1") return;

        container.dataset.loading = "1";
        container.textContent = "Finding photograph...";

        try {

            if (!Number.isInteger(idea.id)) {
                throw new Error("Invalid meal reference.");
            }

            let response = await fetch(
                `/static/meal-images/meal-${idea.id}.json`,
                {cache: "no-store"}
            );

            let photo;

            if (response.ok) {

                photo = await response.json();

            } else {

                const result = await post(
                    `/api/discovery/meals/${idea.id}/photo`,
                    {}
                );

                photo = result.photo;
            }

            if (
                !photo ||
                photo.image_path !==
                    `/static/meal-images/meal-${idea.id}.webp`
            ) {

                throw new Error(
                    "No suitable photograph available."
                );
            }

            const image = document.createElement("img");

            image.src = photo.image_path;
            image.alt =
                `Illustrative photograph of ${idea.title}`;

            const credit = element(
                "small",
                `Photo: ${photo.artist || "Unknown"} · ` +
                `${photo.license} · Resized to WebP · `
            );

            for (const [label, url] of [
                ["License", photo.license_url],
                ["Source", photo.source_url]
            ]) {

                if (
                    typeof url === "string" &&
                    url.startsWith("https://")
                ) {

                    const link = element("a", label);

                    link.href = url;
                    link.target = "_blank";
                    link.rel = "noopener noreferrer";

                    credit.append(link, " · ");
                }
            }

            credit.append("Illustrative photograph");

            image.onerror = () => {

                container.textContent =
                    "Photograph unavailable.";
            };

            container.replaceChildren(image, credit);

        } catch (error) {

            container.textContent =
                "No suitable photograph available.";

        } finally {

            delete container.dataset.loading;
        }
    }

    find("#ev-discover").onclick = async () => {

        if (busy || hub.isEditing()) return;

        lock(true);

        try {

            const preferences = filters();

            status("EVA is discovering new dinner ideas...");

            const result = await post(
                "/api/discovery/generate",
                preferences
            );

            suggestions = await hub.request(
                "/api/discovery/meals"
            );

            status(
                `${result.added} new dinner ideas added.`
            );

        } catch (error) {

            status(error.message);

        } finally {

            lock(false);
        }
    };

    find("#ev-generate").onclick = async () => {

        if (busy || hub.isEditing()) return;

        if (
            drafts.some(draft =>
                draft.recipe && !draft.saved
            ) &&
            !window.confirm(
                "Discard your unsaved weekly recipe drafts?"
            )
        ) return;

        lock(true);

        try {

            settings = filters();

            planStart = hub.getWeekStart();

            const existing = await hub.request(
                `/api/meals?start=${planStart}`
            );

            suggestions = await hub.request(
                "/api/discovery/meals"
            );

            const occupied = new Set(
                existing.map(meal => meal.meal_date)
            );

            const excluded = existing.map(
                meal => meal.title
            );

            drafts = [];

            const dates = Array.from(
                {length: 7},
                (_, i) => hub.shiftDate(planStart, i)
            ).filter(date =>
                date >= hub.todayKey() &&
                !occupied.has(date)
            );

            if (!dates.length) {

                status(
                    "There are no empty upcoming dinner dates this week."
                );

                render();

                return;
            }

            for (const date of dates) {

                const idea = chooseSuggestion(excluded);

                const draft = {
                    date,
                    idea,
                    recipe: null,
                    selected: false,
                    saved: false,
                    error: ""
                };

                drafts.push(draft);

                if (!idea) {

                    draft.error =
                        "Not enough matching dinner ideas.";

                    render();

                    continue;
                }

                status(
                    `Preparing ${drafts.length} of ${dates.length}: ` +
                    idea.title
                );

                try {

                    draft.recipe =
                        await generateRecipe(idea);

                    draft.selected = true;

                } catch (error) {

                    draft.error = error.message;
                }

                render();
            }

            status(
                "Generation finished. Review and select your dinners."
            );

        } catch (error) {

            status(error.message);

        } finally {

            render();
            lock(false);
        }
    };

    find("#ev-save").onclick = async () => {

        if (busy || hub.isEditing()) return;

        lock(true);

        let saved = 0;

        try {

            for (const draft of drafts) {

                if (
                    !draft.recipe ||
                    !draft.selected ||
                    draft.saved
                ) continue;

                const recipe = draft.recipe;

                try {

                    await hub.request(
                        `/api/meals/${draft.date}`,
                        {
                            method: "PUT",
                            headers: {
                                "Content-Type": "application/json"
                            },
                            body: JSON.stringify({
                                title: recipe.title,
                                ingredients: recipe.ingredients,
                                create_only: true,
                                recipe_details: {
                                    servings: recipe.servings,
                                    prep_time: recipe.prep_time,
                                    cook_time: recipe.cook_time,
                                    steps: recipe.steps,
                                    notes: recipe.notes
                                }
                            })
                        }
                    );

                    draft.saved = true;
                    draft.error = "";
                    saved++;

                } catch (error) {

                    draft.error = error.message;
                }

                render();
            }

            await hub.refresh();

            status(
                `${saved} dinners saved. ` +
                "Any unsuccessful dinners remain available for review."
            );

        } finally {

            render();
            lock(false);
        }
    };

    window.familyEvaWeek = {

        canChangeWeek() {

            if (busy) return false;

            if (!drafts.some(draft =>
                draft.recipe && !draft.saved
            )) return true;

            return window.confirm(
                "Discard unsaved weekly meal drafts?"
            );
        },

        clear() {

            drafts = [];
            status("");
            render();
        }
    };

    console.log("EVA weekly meal planner initialized.");

})();
