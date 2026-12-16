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

    function setBusy(value) {

        busy = value;

        page.querySelectorAll(
            "#mv-planner button, #mv-planner input"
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
                button("View ingredients", () => {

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
                        el("p",
                            "Meal creation is coming in the next stage.",
                            "muted")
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

        if (busy) return;

        start = shiftDate(start, offset * 7);

        expanded.clear();
        loadWeek();
    }

    find("#mv-prev").onclick = () => changeWeek(-1);
    find("#mv-next").onclick = () => changeWeek(1);

    find("#mv-current").onclick = () => {

        if (busy) return;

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
        request,
        todayKey,
        shiftDate,
        weekStart
    };

    console.log("Family Hub V2 Meals initialized.");

})();
