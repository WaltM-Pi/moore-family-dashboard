// ========================================
// COMPACT DASHBOARD WIDGETS
// ========================================

const panelConfiguration = [
    {
        type: "todo",
        title: "To-do List",
        empty: "No outstanding tasks."
    },
    {
        type: "grocery",
        title: "Grocery List",
        empty: "No outstanding groceries."
    }
];


// ========================================
// CREATE EXPANDABLE PANELS
// ========================================

panelConfiguration.forEach(config => {

    const type = config.type;
    const originalCard = document.querySelector(`.card.${type}`);

    const preview = document.createElement("button");

    preview.type = "button";
    preview.className = `card ${type} compact-widget`;

    preview.innerHTML = `
        <div class="compact-heading">
            <h2>${config.title}</h2>
            <span class="expand-icon">⤢</span>
        </div>

        <p id="${type}-preview-count"
           class="preview-count">Loading...</p>

        <div id="${type}-preview-items"
             class="preview-items"></div>

        <span class="preview-link">View full list →</span>
    `;

    originalCard.before(preview);

    const panel = document.createElement("dialog");

    panel.id = `${type}-panel`;
    panel.className = `widget-panel ${type}-panel`;

    panel.innerHTML = `
        <div class="panel-header">
            <h2>${config.title}</h2>

            <button type="button"
                    class="panel-close"
                    autofocus>
                Close ×
            </button>
        </div>
    `;

    panel.appendChild(originalCard);

    document.body.appendChild(panel);

    preview.addEventListener("click", () => {
        panel.showModal();
        loadList(type);
    });

    panel.querySelector(".panel-close")
        .addEventListener("click", () => {
            hideKeyboard();
            panel.close();
        });

    panel.addEventListener("close", () => {
        if (keyboardTarget && panel.contains(keyboardTarget)) {
            hideKeyboard();
        }

        loadList(type);
    });
});


// ========================================
// UPDATE COMPACT LIST PREVIEWS
// ========================================

function updateListPreview(listType, items) {

    const container = document.getElementById(
        `${listType}-preview-items`
    );

    const count = document.getElementById(
        `${listType}-preview-count`
    );

    if (!container || !count) return;

    const outstanding = items.filter(
        item => Number(item.completed) === 0
    );

    container.replaceChildren();

    count.textContent =
        `${outstanding.length} remaining`;

    if (outstanding.length === 0) {

        const message = document.createElement("p");

        message.className = "preview-empty";

        message.textContent = listType === "todo"
            ? "All caught up!"
            : "Shopping list complete!";

        container.appendChild(message);

        return;
    }

    outstanding.slice(0, 3).forEach(item => {

        const row = document.createElement("div");

        row.className = "preview-row";

        const marker = document.createElement("span");

        marker.className = "preview-marker";
        marker.textContent = "○";

        const title = document.createElement("span");

        title.className = "preview-item-title";
        title.textContent = item.title;

        row.appendChild(marker);
        row.appendChild(title);

        container.appendChild(row);
    });

    if (outstanding.length > 3) {

        const remaining = document.createElement("p");

        remaining.className = "preview-more";

        remaining.textContent =
            `+ ${outstanding.length - 3} more`;

        container.appendChild(remaining);
    }
}


// ========================================
// INITIALIZE PREVIEWS
// ========================================

panelConfiguration.forEach(config => {
    loadList(config.type);
});
