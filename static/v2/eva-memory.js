(() => {

    const page = document.querySelector('[data-page="eva"]');

    if (!page) return;

    const panel = document.createElement("section");

    panel.className = "ev-memory-panel";
    panel.hidden = true;

    panel.innerHTML = `
        <h2>Household memory</h2>

        <p class="muted">
            Review and manage what EVA remembers.
            Memories are shared household information.
            Relevant memories may be sent to cloud AI.
            Never save passwords or other secrets.
        </p>

        <p id="em-status" role="status"></p>

        <form id="em-form">

            <label>Category
                <select id="em-category"></select>
            </label>

            <label>Memory
                <textarea id="em-content"
                          rows="3"
                          maxlength="500"
                          required
                          placeholder="Something EVA should remember..."></textarea>
            </label>

            <button class="ev-primary" type="submit">
                Save memory
            </button>

            <button class="ev-secondary"
                    id="em-cancel"
                    type="button"
                    hidden>
                Cancel editing
            </button>

        </form>

        <div id="em-list"></div>
    `;

    const toolbar = page.querySelector(".ev-toolbar");

    if (!toolbar) return;

    const toggle = document.createElement("button");

    toggle.type = "button";
    toggle.textContent = "Memory";

    toolbar.appendChild(toggle);

    toolbar.after(panel);

    const find = selector =>
        panel.querySelector(selector);

    const form = find("#em-form");
    const content = find("#em-content");
    const category = find("#em-category");
    const list = find("#em-list");

    let editing = null;
    let busy = false;

    const categories = [
        "General",
        "Food",
        "Cooking",
        "Shopping",
        "Family",
        "Household",
        "Routine",
        "Communication"
    ];

    for (const name of categories) {

        const option = document.createElement("option");

        option.value = name;
        option.textContent = name;

        category.appendChild(option);
    }

    function el(tag, text, className = "") {

        const node = document.createElement(tag);

        node.textContent = text;
        node.className = className;

        return node;
    }

    function button(text, handler) {

        const node = el(
            "button", text, "ev-secondary"
        );

        node.type = "button";
        node.onclick = handler;

        return node;
    }

    function report(message) {

        find("#em-status").textContent = message;
    }

    function lock(value) {

        busy = value;

        panel.querySelectorAll(
            "button, input, textarea, select"
        ).forEach(node => {

            node.disabled = value;
        });
    }

    async function api(
        suffix = "", method = "GET", payload
    ) {

        const options = {
            method,
            cache: "no-store"
        };

        if (payload !== undefined) {

            options.headers = {
                "Content-Type": "application/json"
            };

            options.body = JSON.stringify(payload);
        }

        const response = await fetch(
            "/api/eva/memories" + suffix,
            options
        );

        const result = await response.json();

        if (!response.ok) {

            throw new Error(
                result.error || `HTTP ${response.status}`
            );
        }

        return result;
    }

    function resetEditor() {

        editing = null;
        content.value = "";
        category.value = "General";

        form.querySelector(
            '[type="submit"]'
        ).textContent = "Save memory";

        find("#em-cancel").hidden = true;
    }

    async function perform(action) {

        if (busy) return;

        lock(true);

        try {

            await action();

        } catch (error) {

            report(error.message);

        } finally {

            lock(false);
        }
    }

    function render(items) {

        list.replaceChildren();

        list.appendChild(
            el("h3", `${items.length} saved memories`)
        );

        if (!items.length) {

            list.appendChild(
                el("p", "No memories saved yet.", "muted")
            );
        }

        for (const item of items) {

            const row = el(
                "article", "", "em-row"
            );

            const actions = el(
                "div", "", "em-actions"
            );

            const remove = button("Delete", () => {

                if (busy) return;

                actions.replaceChildren(
                    el("p", "Remove this memory permanently?"),

                    button("Yes, delete", () =>
                        perform(async () => {

                            await api(
                                `/${item.id}`,
                                "DELETE"
                            );

                            if (editing === item.id) {
                                resetEditor();
                            }

                            await load();

                            report("Memory removed.");
                        })
                    ),

                    button("Cancel", () =>
                        perform(load)
                    )
                );
            });

            actions.append(

                button("Edit", () => {

                    if (busy) return;

                    editing = item.id;
                    content.value = item.content;
                    category.value = item.category;

                    form.querySelector(
                        '[type="submit"]'
                    ).textContent = "Save changes";

                    find("#em-cancel").hidden = false;

                    form.scrollIntoView({
                        behavior: "smooth",
                        block: "nearest"
                    });

                    content.focus();
                }),

                remove
            );

            row.append(
                el("small", item.category, "muted"),
                el("p", item.content),
                actions
            );

            list.appendChild(row);
        }
    }

    async function load() {

        const items = await api();

        if (!Array.isArray(items)) {
            throw new Error("Invalid memory response");
        }

        render(items);
    }

    form.onsubmit = event => {

        event.preventDefault();

        const value = content.value.trim();

        if (!value || busy) return;

        const id = editing;

        perform(async () => {

            await api(
                id === null ? "" : `/${id}`,
                id === null ? "POST" : "PUT",
                {
                    content: value,
                    category: category.value
                }
            );

            resetEditor();

            await load();

            report("Memory saved.");
        });
    };

    find("#em-cancel").onclick = resetEditor;

    toggle.onclick = () => {

        panel.hidden = !panel.hidden;

        toggle.textContent = panel.hidden
            ? "Memory"
            : "Hide memory";

        if (!panel.hidden) {

            perform(load);
        }
    };

    window.evaMemoryV2 = {
        refresh: () => {

            if (!panel.hidden && !busy) {
                perform(load);
            }
        }
    };

})();
