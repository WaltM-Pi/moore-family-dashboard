(() => {

    const page = document.querySelector(
        '[data-page="groceries"]'
    );

    if (!page) return;

    const API = "/api/lists/grocery";

    const units = {
        each: "Each",
        lb: "Pounds",
        oz: "Ounces",
        g: "Grams",
        kg: "Kilograms",
        cup: "Cups",
        tbsp: "Tablespoons",
        tsp: "Teaspoons",
        ml: "Milliliters",
        l: "Liters",
        "fl oz": "Fluid ounces",
        clove: "Cloves",
        slice: "Slices",
        leaf: "Leaves"
    };

    let items = [];
    let filter = "all";
    let busy = false;
    let editing = null;
    let version = 0;
    let loaded = false;
    let offline = true;
    let flushingQueue = false;

    const queue = window.groceryQueueV2;

    function pendingEntries() {

        try {
            return queue.read();
        } catch (error) {
            return [];
        }
    }

    function displayedCompleted(item) {

        try {
            return queue.displayCompleted(item);
        } catch (error) {
            return completed(item);
        }
    }

    function queueStatus() {

        const entries = pendingEntries();

        const pending = entries.filter(
            entry => !entry.conflict
        );

        const conflicts = entries.filter(
            entry => entry.conflict
        );

        const area = find("#gv-pending");

        area.replaceChildren();

        if (pending.length) {

            area.appendChild(
                el("p",
                    `${pending.length} purchase change(s) awaiting synchronization.`
                )
            );
        }

        for (const entry of conflicts) {

            const row = el(
                "section", "", "gv-conflict"
            );

            row.append(
                el("strong", entry.title),
                el("p",
                    entry.reason ||
                    "This item changed on another device."
                ),
                el("p",
                    entry.completed
                        ? "Your offline request: mark purchased."
                        : "Your offline request: mark not purchased."
                ),
                button(
                    "Discard offline change",
                    async () => {

                        if (busy || flushingQueue) return;

                        try {
                            queue.remove(entry.id);
                            render();

                            if (!offline) {
                                await load({quiet: true});
                            }
                        } catch (error) {
                            status(error.message, true);
                        }
                    }
                )
            );

            area.appendChild(row);
        }

        area.hidden = entries.length === 0;
    }

    async function flushQueue() {

        if (
            offline ||
            busy ||
            flushingQueue ||
            editing !== null
        ) return;

        if (!pendingEntries().some(
            entry => !entry.conflict
        )) return;

        flushingQueue = true;

        ++version;
        lock(true);

        try {

            for (const entry of pendingEntries()) {

                if (entry.conflict) continue;

                let response;

                try {

                    response = await fetch(
                        `${API}/${entry.id}`,
                        {
                            method: "PATCH",
                            cache: "no-store",
                            headers: {
                                "Content-Type": "application/json"
                            },
                            body: JSON.stringify({
                                completed: entry.completed,
                                expected_revision: entry.revision
                            }),
                            signal: AbortSignal.timeout(10000)
                        }
                    );

                } catch (error) {

                    offline = true;

                    break;
                }

                if (response.ok) {

                    queue.remove(entry.id);

                } else if (
                    response.status === 409 ||
                    response.status === 404
                ) {

                    const result = await response.json()
                        .catch(() => ({}));

                    queue.conflict(
                        entry.id,
                        result.error ||
                        "The server's grocery record changed."
                    );

                } else {

                    status(
                        "Purchase synchronization interrupted. Pending changes retained.",
                        true
                    );

                    break;
                }
            }

            await load({quiet: true});

        } catch (error) {

            status(error.message, true);

        } finally {

            flushingQueue = false;

            lock(false);

            render();
        }
    }

    const SNAPSHOT_KEY = "moore-v2-grocery-snapshot";

    function saveSnapshot() {

        try {

            localStorage.setItem(
                SNAPSHOT_KEY,
                JSON.stringify({
                    items,
                    savedAt: new Date().toISOString()
                })
            );

        } catch (error) {

            console.warn("Grocery snapshot unavailable.");
        }
    }

    function restoreSnapshot() {

        try {

            const snapshot = JSON.parse(
                localStorage.getItem(SNAPSHOT_KEY) || "null"
            );

            if (
                !snapshot ||
                !Array.isArray(snapshot.items)
            ) return false;

            items = snapshot.items;
            loaded = true;

            return true;

        } catch (error) {

            return false;
        }
    }

    function updateConnection() {

        const connection = find("#gv-connection");

        connection.textContent = offline
            ? "Offline — purchases will be queued"
            : "Connected to Family Hub";

        connection.classList.toggle(
            "gv-disconnected",
            offline
        );

        page.querySelectorAll(
            "#gv-add input, #gv-add select, #gv-add button, " +
            ".gv-more, " +
            "#gv-clear-purchased, #gv-confirm-clear, " +
            "#gv-history-button"
        ).forEach(control => {

            if (offline && !control.disabled) {

                control.dataset.gvOffline = "1";
                control.disabled = true;

            } else if (
                !offline && control.dataset.gvOffline
            ) {

                control.disabled = false;
                delete control.dataset.gvOffline;
            }
        });

        if (!offline) {

            find("#gv-clear-purchased").disabled =
                !items.some(completed) ||
                busy ||
                pendingEntries().length > 0;
        }
    }

    page.innerHTML = `
        <h1>Groceries</h1>
        <p class="muted">Your shared shopping list.</p>

        <p id="gv-connection"
           class="gv-connection"
           role="status">Connecting to Family Hub...</p>

        <section id="gv-pending"
                 class="gv-pending"
                 hidden></section>

        <section class="gv-progress">
            <p class="gv-eyebrow">SHOPPING PROGRESS</p>

            <div class="gv-progress-heading">
                <strong id="gv-count">0 of 0 items</strong>
                <strong id="gv-percent">0%</strong>
            </div>

            <div class="gv-track">
                <div id="gv-progress-bar"></div>
            </div>

            <p id="gv-remaining"></p>
        </section>

        <form id="gv-add" class="gv-add">

            <label for="gv-title">Quick add</label>

            <div class="gv-add-fields">

                <input id="gv-title"
                       placeholder="Add a grocery item..."
                       maxlength="200"
                       autocomplete="off"
                       required>

                <button type="submit"
                        class="gv-primary">
                    + Add
                </button>

            </div>

            <div class="gv-quantity-fields">

                <div>
                    <label for="gv-quantity">Quantity</label>

                    <div class="gv-stepper">

                        <button type="button"
                                id="gv-minus"
                                aria-label="Decrease quantity">−</button>

                        <input id="gv-quantity"
                               type="number"
                               inputmode="decimal"
                               min="0.000001"
                               max="1000000"
                               step="any"
                               value="1"
                               required>

                        <button type="button"
                                id="gv-plus"
                                aria-label="Increase quantity">+</button>

                    </div>
                </div>

                <div>
                    <label for="gv-unit">Measurement</label>
                    <select id="gv-unit"></select>
                </div>

            </div>
        </form>

        <div class="gv-toolbar">

            <div class="gv-filters">
                <button type="button"
                        data-gv-filter="all"
                        aria-pressed="true">All items</button>

                <button type="button"
                        data-gv-filter="remaining"
                        aria-pressed="false">To buy</button>

                <button type="button"
                        data-gv-filter="purchased"
                        aria-pressed="false">Purchased</button>
            </div>

            <button type="button"
                    id="gv-refresh"
                    class="gv-secondary"
                    aria-label="Refresh groceries">↻</button>

        </div>

        <p id="gv-status" role="status"></p>

        <section id="gv-editor" hidden></section>

        <div id="gv-list"></div>

        <section class="gv-management">

            <h2>Shopping management</h2>

            <button type="button"
                    id="gv-clear-purchased"
                    class="gv-secondary">
                Clear purchased items
            </button>

            <div id="gv-clear-confirmation" hidden>

                <p>
                    Archive all currently purchased groceries?
                    Unpurchased groceries will remain on your list.
                </p>

                <button type="button"
                        id="gv-confirm-clear"
                        class="gv-primary">
                    Archive purchased items
                </button>

                <button type="button"
                        id="gv-cancel-clear"
                        class="gv-secondary">
                    Cancel
                </button>

            </div>

            <button type="button"
                    id="gv-history-button"
                    class="gv-secondary">
                View shopping history
            </button>

            <section id="gv-history" hidden></section>

        </section>

        <p id="gv-sync" class="gv-sync"></p>
    `;

    const find = selector => page.querySelector(selector);

    function el(tag, text = "", cls = "") {

        const node = document.createElement(tag);

        node.textContent = text;
        node.className = cls;

        return node;
    }

    function button(text, action, cls = "gv-secondary") {

        const node = el("button", text, cls);

        node.type = "button";
        node.onclick = action;

        return node;
    }

    function option(value, label) {

        const node = el("option", label);
        node.value = value;

        return node;
    }

    for (const [value, label] of Object.entries(units)) {

        find("#gv-unit").appendChild(
            option(value, label)
        );
    }

    function status(message, error = false) {

        const node = find("#gv-status");

        node.textContent = message;
        node.classList.toggle("gv-error", error);
    }

    async function request(url, options = {}) {

        const response = await fetch(url, {
            cache: "no-store",
            ...options
        });

        const data = await response.json().catch(
            () => ({})
        );

        if (!response.ok) {

            throw new Error(
                data.error ||
                `Request failed (${response.status})`
            );
        }

        return data;
    }

    function jsonRequest(url, method, data) {

        return request(url, {
            method,
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(data)
        });
    }

    function completed(item) {

        return item.completed === 1 ||
               item.completed === true;
    }

    function quantity(value) {

        const amount = Number(value);

        if (
            !Number.isFinite(amount) ||
            amount <= 0 ||
            amount > 1000000
        ) {

            throw new Error(
                "Enter a valid positive quantity."
            );
        }

        return amount;
    }

    function lock(value) {

        busy = value;

        page.querySelectorAll(
            "button, input, select"
        ).forEach(node => {

            if (value && !node.disabled) {

                node.dataset.gvLocked = "1";
                node.disabled = true;

            } else if (
                !value && node.dataset.gvLocked
            ) {

                node.disabled = false;
                delete node.dataset.gvLocked;
            }
        });

        if (!value) updateConnection();
    }

    async function load({quiet = false} = {}) {

        if (editing !== null) return false;

        const id = ++version;

        try {

            const result = await request(API);

            if (id !== version) return false;

            if (!Array.isArray(result)) {

                throw new Error(
                    "Invalid grocery response."
                );
            }

            items = result;
            loaded = true;
            offline = false;

            saveSnapshot();

            render();

            updateConnection();

            find("#gv-sync").textContent =
                "Last synchronized: " +
                new Date().toLocaleTimeString(
                    "en-US",
                    {
                        hour: "numeric",
                        minute: "2-digit"
                    }
                );

            if (!quiet) status("");

            if (!busy && !flushingQueue) {

                void flushQueue();
            }

            return true;

        } catch (error) {

            if (id !== version) return false;

            offline = true;

            if (!loaded) restoreSnapshot();

            if (loaded) render();

            updateConnection();

            find("#gv-sync").textContent =
                "Connection unavailable. Showing last synchronized data.";

            status(error.message, true);

            if (!loaded) {

                find("#gv-list").textContent =
                    "Unable to load your groceries.";
            }

            return false;
        }
    }

    async function mutate(action, message) {

        if (busy) return;

        if (offline) {

            status("Reconnect before changing groceries.", true);

            return;
        }

        ++version;
        lock(true);

        status("");

        try {

            await action();

            closeEditor();

            const refreshed = await load({
                quiet: true
            });

            status(
                refreshed
                    ? message
                    : message + " Refresh the list to verify.",
                !refreshed
            );

        } catch (error) {

            status(error.message, true);

            if (editing === null) {

                await load({quiet: true});
            }

        } finally {

            lock(false);
        }
    }

    function render() {

        const purchased = items.filter(
            displayedCompleted
        ).length;

        queueStatus();

        const remaining = items.length - purchased;

        find("#gv-clear-purchased").disabled =
            purchased === 0;

        if (purchased === 0) {

            find("#gv-clear-confirmation").hidden = true;
        }

        const percent = items.length
            ? Math.round(purchased / items.length * 100)
            : 0;

        find("#gv-count").textContent =
            `${purchased} of ${items.length} items`;

        find("#gv-percent").textContent =
            `${percent}%`;

        find("#gv-progress-bar").style.width =
            `${percent}%`;

        find("#gv-remaining").textContent =
            items.length
                ? `${remaining} items left to shop`
                : "Ready for your next shopping trip.";

        const list = find("#gv-list");

        list.replaceChildren();

        const visible = items.filter(item => {

            if (filter === "purchased") {
                return displayedCompleted(item);
            }

            if (filter === "remaining") {
                return !displayedCompleted(item);
            }

            return true;
        });

        if (!visible.length) {

            const empty = el(
                "section", "", "gv-empty"
            );

            empty.append(
                el("h2",
                    !items.length
                        ? "Your shopping list is empty"
                        : filter === "remaining"
                            ? "Shopping complete!"
                            : "No purchased items yet"
                ),
                el("p",
                    !items.length
                        ? "Add groceries above or transfer ingredients from your meal planner."
                        : "Your shared grocery list is up to date.",
                    "muted"
                )
            );

            list.appendChild(empty);

            if (busy) lock(true);

        updateConnection();

            return;
        }

        const groups = new Map();

        for (const item of visible) {

            const category = displayedCompleted(item)
                ? "Purchased"
                : item.category || "Other";

            if (!groups.has(category)) {
                groups.set(category, []);
            }

            groups.get(category).push(item);
        }

        const sorted = [...groups.entries()].sort(
            ([a], [b]) =>
                a === "Purchased" ? 1 :
                b === "Purchased" ? -1 : 0
        );

        for (const [category, group] of sorted) {

            const section = el(
                "section", "", "gv-category"
            );

            const heading = el(
                "div", "", "gv-category-heading"
            );

            heading.append(
                el("h2", category),
                el("span", String(group.length))
            );

            section.appendChild(heading);

            for (const item of group) {

                const row = el(
                    "div", "", "gv-item"
                );

                row.classList.toggle(
                    "gv-purchased",
                    displayedCompleted(item)
                );

                const check =
                    document.createElement("input");

                check.type = "checkbox";
                check.checked = displayedCompleted(item);

                check.setAttribute(
                    "aria-label",
                    `Mark ${item.title} as ${
                        check.checked
                            ? "not purchased"
                            : "purchased"
                    }`
                );

                check.onchange = () => {

                    if (
                        busy ||
                        flushingQueue ||
                        editing !== null
                    ) {

                        check.checked = displayedCompleted(item);
                        return;
                    }

                    const value = check.checked;

                    try {

                        queue.enqueue(item, value);

                        render();

                        if (offline) {

                            status(
                                "Purchase change saved on this device."
                            );

                        } else {

                            void flushQueue();
                        }

                    } catch (error) {

                        check.checked =
                            displayedCompleted(item);

                        status(error.message, true);
                    }
                };

                const info = el(
                    "div", "", "gv-item-info"
                );

                info.appendChild(
                    el("strong", item.title)
                );

                const pending = pendingEntries().find(
                    entry => entry.id === item.id
                );

                if (pending) {

                    info.appendChild(
                        el("small",
                            pending.conflict
                                ? "Synchronization conflict"
                                : "Pending synchronization",
                            "gv-pending-label")
                    );
                }

                if (
                    pending?.conflict ||
                    !Number.isSafeInteger(item.revision)
                ) {

                    check.disabled = true;
                }

                if (item.override_active) {

                    info.appendChild(
                        el("small",
                            "Custom quantity",
                            "muted")
                    );
                }

                const edit = button(
                    "⋯",
                    () => openEditor(item),
                    "gv-more"
                );

                edit.setAttribute(
                    "aria-label",
                    `Manage ${item.title}`
                );

                row.append(check, info, edit);

                section.appendChild(row);
            }

            list.appendChild(section);
        }

        if (busy) lock(true);

        updateConnection();
    }

    function closeEditor() {

        editing = null;

        find("#gv-editor").hidden = true;
        find("#gv-editor").replaceChildren();
    }

    function openEditor(item) {

        if (busy || offline) return;

        ++version;

        editing = item.id;

        const editor = find("#gv-editor");

        editor.replaceChildren();

        editor.append(
            el("p", "GROCERY DETAILS", "gv-eyebrow"),
            el("h2", item.ingredient_name || item.title)
        );

        if (!completed(item)) {

            if (
                Array.isArray(item.available_units) &&
                item.available_units.length
            ) {

                editor.appendChild(
                    el("p",
                        `Automatic quantity: ${item.base_title}`,
                        "muted")
                );

                const fields = el(
                    "div", "", "gv-quantity-fields"
                );

                const amountLabel = el("label", "Quantity");

                const amount =
                    document.createElement("input");

                amount.type = "number";
                amount.inputMode = "decimal";
                amount.step = "any";
                amount.min = "0.000001";

                const measurementLabel =
                    el("label", "Measurement");

                const unit =
                    document.createElement("select");

                for (const value of item.available_units) {

                    unit.appendChild(
                        option(value, units[value] || value)
                    );
                }

                let initialUnit =
                    item.shopping_unit || "each";

                let initialAmount =
                    item.shopping_quantity;

                if (
                    !item.override_active &&
                    initialUnit === "oz" &&
                    initialAmount >= 16 &&
                    item.available_units.includes("lb")
                ) {

                    initialUnit = "lb";
                    initialAmount /= 16;
                }

                amount.value = initialAmount ?? "";
                unit.value = initialUnit;

                if (!unit.value) unit.selectedIndex = 0;

                let previous = unit.value;

                const weight = {
                    oz: 1, lb: 16,
                    g: 1 / 28.349523125,
                    kg: 1000 / 28.349523125
                };

                const volume = {
                    cup: 1, tbsp: 1/16, tsp: 1/48,
                    ml: 1/236.5882365,
                    l: 1000/236.5882365,
                    "fl oz": 1/8
                };

                unit.onchange = () => {

                    const group = [weight, volume].find(
                        values =>
                            values[previous] &&
                            values[unit.value]
                    );

                    const value = Number(amount.value);

                    if (
                        group &&
                        item.recipe_unit &&
                        Number.isFinite(value) &&
                        value > 0
                    ) {

                        amount.value = String(
                            Number(
                                (value * group[previous] /
                                    group[unit.value])
                                    .toPrecision(12)
                            )
                        );
                    }

                    previous = unit.value;
                };

                amountLabel.appendChild(amount);

                measurementLabel.appendChild(unit);

                fields.append(
                    amountLabel,
                    measurementLabel
                );

                editor.append(
                    fields,
                    button(
                        "Save quantity",
                        () => {

                            try {

                                const value =
                                    quantity(amount.value);

                                mutate(
                                    () => jsonRequest(
                                        `/api/groceries/${item.id}/quantity`,
                                        "PATCH",
                                        {
                                            quantity: value,
                                            unit: unit.value
                                        }
                                    ),
                                    "Grocery quantity updated."
                                );

                            } catch (error) {

                                status(error.message, true);
                            }
                        },
                        "gv-primary"
                    ),
                    button(
                        "Reset to automatic quantity",
                        () => mutate(
                            () => jsonRequest(
                                `/api/groceries/${item.id}/quantity`,
                                "PATCH",
                                {reset: true}
                            ),
                            "Automatic quantity restored."
                        )
                    )
                );
            }

            if (Array.isArray(item.available_categories)) {

                const categoryLabel =
                    el("label", "Shopping category");

                const category =
                    document.createElement("select");

                category.appendChild(
                    option(
                        "",
                        `Automatic — ${
                            item.automatic_category ||
                            item.category ||
                            "Other"
                        }`
                    )
                );

                for (const value of item.available_categories) {

                    if (value !== "Completed") {

                        category.appendChild(
                            option(value, value)
                        );
                    }
                }

                category.value =
                    item.category_override || "";

                categoryLabel.appendChild(category);

                editor.append(
                    categoryLabel,
                    button(
                        "Save category",
                        () => mutate(
                            () => jsonRequest(
                                `/api/groceries/${item.id}/category`,
                                "PATCH",
                                {
                                    category:
                                        category.value || null
                                }
                            ),
                            "Shopping category updated."
                        )
                    )
                );
            }

            if (item.ai_eligible) {

                addEvaControls(editor, item);
            }
        }

        const removal = el(
            "section", "", "gv-removal"
        );

        const confirmation = el("div");

        confirmation.hidden = true;

        const remove = button(
            "Remove item",
            () => {

                confirmation.hidden = false;
                remove.hidden = true;
            },
            "gv-danger"
        );

        confirmation.append(
            el("p",
                "Remove this grocery item? Existing recipe requirements will be handled by the grocery system."
            ),
            button(
                "Confirm removal",
                () => mutate(
                    () => request(
                        `${API}/${item.id}`,
                        {method: "DELETE"}
                    ),
                    "Grocery item removed."
                ),
                "gv-danger"
            ),
            button(
                "Keep item",
                () => {

                    confirmation.hidden = true;
                    remove.hidden = false;
                }
            )
        );

        removal.append(remove, confirmation);

        editor.append(
            removal,
            button(
                "Close details",
                async () => {

                    closeEditor();

                    await load({quiet: true});
                }
            )
        );

        editor.hidden = false;

        editor.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
    }

    function addEvaControls(editor, item) {

        const section = el(
            "section", "", "gv-eva"
        );

        const preview = el("div");

        const approve = button(
            "Approve and remember",
            () => mutate(
                () => jsonRequest(
                    `/api/groceries/${item.id}/identify`,
                    "POST",
                    {action: "approve"}
                ),
                "EVA's category suggestion saved."
            ),
            "gv-primary"
        );

        approve.hidden = true;

        const ask = button(
            "✦ Ask EVA",
            async () => {

                if (busy) return;

                lock(true);

                status("EVA is identifying the ingredient...");

                approve.hidden = true;

                try {

                    const result = await jsonRequest(
                        `/api/groceries/${item.id}/identify`,
                        "POST",
                        {action: "suggest"}
                    );

                    preview.replaceChildren();

                    for (const [label, field] of [
                        ["Category", "category"],
                        ["Description", "description"],
                        ["Measurement", "measurement"],
                        ["Packaging", "packaging"]
                    ]) {

                        preview.append(
                            el("strong", label),
                            el("p",
                                String(
                                    result.suggestion?.[field] ||
                                    "Not available"
                                )
                            )
                        );
                    }

                    if (!result.suggestion) {

                        throw new Error(
                            "EVA returned no ingredient suggestion."
                        );
                    }

                    preview.appendChild(
                        el("small",
                            "AI suggestion. Approval remembers the category; measurements remain unverified."
                        )
                    );

                    approve.hidden = false;

                    status(
                        result.cached
                            ? "Previously saved suggestion loaded."
                            : "Review EVA's suggestion."
                    );

                } catch (error) {

                    status(error.message, true);

                } finally {

                    lock(false);
                }
            }
        );

        section.append(
            el("h3", "EVA Ingredient Assistant"),
            el("p",
                "Identify unfamiliar ingredients. Uses an AI request unless already cached.",
                "muted"),
            ask,
            preview,
            approve
        );

        editor.appendChild(section);
    }

    find("#gv-add").onsubmit = async event => {

        event.preventDefault();

        if (busy || editing !== null) return;

        const title = find("#gv-title").value.trim();

        if (!title) return;

        try {

            const amount = quantity(
                find("#gv-quantity").value
            );

            const unit = find("#gv-unit").value;

            await mutate(
                async () => {

                    const result = await jsonRequest(
                        API,
                        "POST",
                        {title, quantity: amount, unit}
                    );

                    find("#gv-title").value = "";
                    find("#gv-quantity").value = "1";
                    find("#gv-unit").value = "each";

                    return result;
                },
                "Grocery list updated."
            );

        } catch (error) {

            status(error.message, true);
        }
    };

    find("#gv-minus").onclick = () => {

        const input = find("#gv-quantity");

        input.value = String(
            Math.max(1, Number(input.value || 1) - 1)
        );
    };

    find("#gv-plus").onclick = () => {

        const input = find("#gv-quantity");

        input.value = String(
            Math.min(
                1000000,
                Number(input.value || 0) + 1
            )
        );
    };

    page.querySelectorAll("[data-gv-filter]")
        .forEach(control => {

            control.onclick = () => {

                if (busy || editing !== null) return;

                filter = control.dataset.gvFilter;

                page.querySelectorAll("[data-gv-filter]")
                    .forEach(tab => {

                        tab.setAttribute(
                            "aria-pressed",
                            String(tab.dataset.gvFilter === filter)
                        );
                    });

                render();
            };
        });

    find("#gv-clear-purchased").onclick = () => {

        if (busy || editing !== null) return;

        find("#gv-clear-confirmation").hidden = false;
    };

    find("#gv-cancel-clear").onclick = () => {

        find("#gv-clear-confirmation").hidden = true;
    };

    find("#gv-confirm-clear").onclick = async () => {

        if (busy || editing !== null) return;

        await mutate(
            async () => {

                await jsonRequest(
                    "/api/groceries/clear",
                    "POST",
                    {mode: "completed"}
                );

                find("#gv-clear-confirmation").hidden = true;

                find("#gv-history").hidden = true;

                find("#gv-history-button").textContent =
                    "View shopping history";
            },
            "Purchased groceries archived."
        );
    };

    let historyVersion = 0;

    find("#gv-history-button").onclick = async () => {

        if (busy || editing !== null) return;

        const history = find("#gv-history");

        const control = find("#gv-history-button");

        const id = ++historyVersion;

        if (!history.hidden) {

            history.hidden = true;

            control.textContent = "View shopping history";

            return;
        }

        history.hidden = false;

        history.textContent = "Loading shopping history...";

        control.textContent = "Hide shopping history";

        try {

            const records = await request(
                "/api/groceries/history"
            );

            if (id !== historyVersion || history.hidden) return;

            if (!Array.isArray(records)) {

                throw new Error("Invalid history response.");
            }

            history.replaceChildren();

            history.append(
                el("h3", "Recently archived groceries"),
                el("p",
                    "Your most recent 100 archived shopping items.",
                    "muted")
            );

            if (!records.length) {

                history.appendChild(
                    el("p", "No archived groceries yet.")
                );

                return;
            }

            for (const record of records) {

                const row = el(
                    "div", "", "gv-history-row"
                );

                const timestamp = new Date(
                    String(record.archived_at)
                        .replace(" ", "T") + "Z"
                );

                const time = Number.isNaN(
                    timestamp.getTime()
                )
                    ? record.archived_at
                    : timestamp.toLocaleString(
                        "en-US",
                        {
                            month: "short",
                            day: "numeric",
                            year: "numeric",
                            hour: "numeric",
                            minute: "2-digit"
                        }
                    );

                row.append(
                    el("strong", record.title),
                    el("small", time, "muted")
                );

                history.appendChild(row);
            }

        } catch (error) {

            if (id === historyVersion) {

                history.textContent =
                    "Unable to load history: " + error.message;
            }
        }
    };

    find("#gv-refresh").onclick = () => {

        if (!busy && editing === null) load();
    };

    document.querySelector(
        '#app-navigation [data-tab="groceries"]'
    )?.addEventListener("click", () => {

        if (!busy && editing === null) {

            load({quiet: true});
        }
    });

    document.addEventListener(
        "visibilitychange", () => {

            if (
                !document.hidden &&
                !page.hidden &&
                !busy &&
                editing === null
            ) {

                load({quiet: true});
            }
        }
    );

    setInterval(() => {

        if (
            !document.hidden &&
            !page.hidden &&
            !busy &&
            editing === null
        ) {

            load({quiet: true});
        }

    }, 15000);

    window.addEventListener("online", () => {

        if (!busy && editing === null && !page.hidden) {

            load({quiet: true});
        }
    });

    window.addEventListener("offline", () => {

        offline = true;

        updateConnection();

        status(
            "Connection lost. Your last grocery list is available.",
            true
        );
    });

    restoreSnapshot();

    if (loaded) render();

    updateConnection();

    window.familyGroceriesV2 = {
        refresh: () => {

            if (!busy && editing === null) {

                return load({quiet: true});
            }
        }
    };

    console.log("Family Hub V2 Groceries initialized.");

})();
