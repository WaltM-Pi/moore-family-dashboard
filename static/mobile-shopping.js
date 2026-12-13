// ========================================
// MOORE FAMILY HUB - MOBILE SHOPPING MODE
// ========================================

(() => {

    const panel = document.getElementById("grocery-panel");
    const list = document.getElementById("grocery-items");

    if (!panel || !list) return;

    const form = panel.querySelector(".list-form");

    function readPreference(key, fallback) {
        try {
            return localStorage.getItem(key) ?? fallback;
        } catch {
            return fallback;
        }
    }

    function savePreference(key, value) {
        try {
            localStorage.setItem(key, value);
        } catch {
            // Continue if browser storage is unavailable.
        }
    }

    // ========================================
    // SHOPPING CONTROLS
    // ========================================

    const controls = document.createElement("div");

    controls.className = "mobile-shopping-controls";

    controls.innerHTML = `
        <div class="mobile-shopping-progress">
            <span class="mobile-shopping-label">
                Shopping Progress
            </span>

            <div class="mobile-shopping-summary">
                <strong id="mobile-shopping-remaining">
                    Loading...
                </strong>

                <span id="mobile-shopping-percent">0%</span>
            </div>

            <div class="mobile-shopping-track"
                 role="progressbar"
                 aria-label="Shopping progress"
                 aria-valuemin="0"
                 aria-valuemax="100"
                 aria-valuenow="0">

                <div id="mobile-shopping-fill"></div>

            </div>

            <span id="mobile-shopping-count"></span>
        </div>

        <input
            type="search"
            id="mobile-grocery-search"
            placeholder="Search groceries..."
            aria-label="Search groceries"
            autocomplete="off">

        <label class="mobile-hide-purchased">
            <input
                type="checkbox"
                id="mobile-hide-purchased">
            <span>Hide purchased items</span>
        </label>

        <p id="mobile-shopping-empty"
           role="status"
           hidden>
        </p>
    `;

    list.before(controls);

    const search = controls.querySelector(
        "#mobile-grocery-search"
    );

    const hidePurchased = controls.querySelector(
        "#mobile-hide-purchased"
    );

    hidePurchased.checked =
        readPreference("moore-hide-purchased", "true")
        === "true";

    // ========================================
    // COLLAPSIBLE GROCERY ENTRY
    // ========================================

    if (form) {

        const toggle = document.createElement("button");

        toggle.type = "button";
        toggle.className = "mobile-grocery-form-toggle";

        toggle.setAttribute("aria-expanded", "false");

        toggle.textContent = "+ Add Grocery Item";

        form.before(toggle);

        panel.classList.add("mobile-form-collapsed");

        toggle.addEventListener("click", () => {

            const collapsed = panel.classList.toggle(
                "mobile-form-collapsed"
            );

            toggle.textContent = collapsed
                ? "+ Add Grocery Item"
                : "− Hide Grocery Entry";

            toggle.setAttribute(
                "aria-expanded",
                String(!collapsed)
            );

        });
    }

    // ========================================
    // SHOPPING PROGRESS
    // ========================================

    function updateShoppingProgress() {

        const rows = Array.from(
            list.querySelectorAll(".list-item")
        );

        const completed = rows.filter(
            row => row.classList.contains("completed")
        ).length;

        const total = rows.length;
        const remaining = total - completed;

        const percentage = total
            ? Math.round(completed / total * 100)
            : 0;

        controls.querySelector(
            "#mobile-shopping-remaining"
        ).textContent = `${remaining} remaining`;

        controls.querySelector(
            "#mobile-shopping-percent"
        ).textContent = `${percentage}%`;

        controls.querySelector(
            "#mobile-shopping-count"
        ).textContent =
            `${completed} of ${total} items purchased`;

        controls.querySelector(
            "#mobile-shopping-fill"
        ).style.width = `${percentage}%`;

        controls.querySelector(
            ".mobile-shopping-track"
        ).setAttribute("aria-valuenow", percentage);
    }

    // ========================================
    // SEARCH AND PURCHASE FILTERS
    // ========================================

    function applyShoppingFilters() {

        const mobile = document.body.classList.contains(
            "family-mobile"
        );

        const query = mobile
            ? search.value.trim().toLowerCase()
            : "";

        const rows = Array.from(
            list.querySelectorAll(".list-item")
        );

        let visibleCount = 0;

        rows.forEach(row => {

            const title = row.querySelector(
                ".list-item-title"
            )?.textContent.toLowerCase() ?? "";

            const purchased = row.classList.contains(
                "completed"
            );

            const filtered = mobile && (
                !title.includes(query) ||
                (hidePurchased.checked && purchased)
            );

            row.classList.toggle(
                "mobile-shopping-filtered",
                filtered
            );

            if (!filtered) visibleCount++;
        });

        list.querySelectorAll(
            ".grocery-category"
        ).forEach(category => {

            const matching = category.querySelectorAll(
                ".list-item:not(.mobile-shopping-filtered)"
            );

            category.classList.toggle(
                "mobile-shopping-filtered",
                mobile && matching.length === 0
            );

            if (mobile && query && matching.length) {
                category.open = true;
            }

        });

        const empty = controls.querySelector(
            "#mobile-shopping-empty"
        );

        empty.hidden = rows.length === 0 ||
            visibleCount !== 0;

        empty.textContent = query
            ? "No matching groceries."
            : "All caught up! No outstanding groceries.";

        updateShoppingProgress();
    }

    // ========================================
    // EVENT LISTENERS
    // ========================================

    search.addEventListener(
        "input",
        applyShoppingFilters
    );

    hidePurchased.addEventListener("change", () => {

        savePreference(
            "moore-hide-purchased",
            String(hidePurchased.checked)
        );

        applyShoppingFilters();
    });

    // Reapply filters whenever the existing
    // grocery renderer replaces list contents.

    const observer = new MutationObserver(
        applyShoppingFilters
    );

    observer.observe(list, {
        childList: true,
        subtree: true
    });

    const modeObserver = new MutationObserver(
        applyShoppingFilters
    );

    modeObserver.observe(document.body, {
        attributes: true,
        attributeFilter: ["class"]
    });

    applyShoppingFilters();

    console.log("Mobile shopping mode initialized.");

})();
