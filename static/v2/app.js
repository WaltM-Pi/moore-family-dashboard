(() => {

    const icons = {
        today: '<path d="M3 10l9-7 9 7M5 9v12h14V9M9 21v-8h6v8"/>',

        calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4M16 3v4M3 11h18"/>',

        meals: '<path d="M4 3v7a3 3 0 006 0V3M7 3v18M20 3c-4 0-5 4-5 9h5v9"/>',

        groceries: '<path d="M2 3h3l3 12h11l3-9H6"/><circle cx="9" cy="20" r="1"/><circle cx="19" cy="20" r="1"/>',

        tasks: '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8l1 1 3-3M14 8h3M8 15l1 1 3-3M14 15h3"/>',

        bell: '<path d="M18 8a6 6 0 00-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/>',

        settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M5 5l3 3M16 16l3 3M19 5l-3 3M8 16l-3 3"/>'
    };

    function icon(name) {
        return `<svg viewBox="0 0 24 24"
                     aria-hidden="true">
                    ${icons[name]}
                </svg>`;
    }

    const tabs = [
        ["today", "Today"],
        ["calendar", "Calendar"],
        ["meals", "Meals"],
        ["groceries", "Groceries"],
        ["tasks", "Tasks"]
    ];

    const navigation =
        document.getElementById("app-navigation");

    const content =
        document.getElementById("app-content");

    function navigate(page) {

        document.querySelectorAll(".app-page")
            .forEach(section => {
                section.hidden =
                    section.dataset.page !== page;
            });

        navigation.querySelectorAll("button")
            .forEach(button => {

                const active =
                    button.dataset.tab === page;

                button.classList.toggle(
                    "active", active
                );

                if (active) {
                    button.setAttribute(
                        "aria-current", "page"
                    );
                } else {
                    button.removeAttribute(
                        "aria-current"
                    );
                }
            });

        content.scrollTop = 0;
    }

    for (const [id, label] of tabs) {

        const button =
            document.createElement("button");

        button.type = "button";
        button.dataset.tab = id;

        button.innerHTML =
            icon(id) + `<span>${label}</span>`;

        button.addEventListener(
            "click", () => navigate(id)
        );

        navigation.appendChild(button);
    }

    const bell =
        document.getElementById("notification-button");

    bell.innerHTML = icon("bell");
    bell.onclick = () => navigate("notifications");

    const settings =
        document.getElementById("settings-button");

    settings.innerHTML = icon("settings");
    settings.onclick = () => navigate("settings");

    document.getElementById("eva-button")
        .onclick = () => navigate("eva");

    document.getElementById("eva-today-button")
        .onclick = () => navigate("eva");

    function updateDate() {

        const now = new Date();

        document.getElementById("today-date")
            .textContent = now.toLocaleDateString(
                "en-US",
                {
                    weekday: "long",
                    month: "long",
                    day: "numeric",
                    timeZone: "America/New_York"
                }
            );

        const hour = Number(
            new Intl.DateTimeFormat("en-US", {
                hour: "numeric",
                hourCycle: "h23",
                timeZone: "America/New_York"
            }).format(now)
        );

        document.getElementById("greeting")
            .textContent =
                hour < 12 ? "Good morning." :
                hour < 18 ? "Good afternoon." :
                "Good evening.";
    }

    updateDate();
    setInterval(updateDate, 60000);

    const color =
        document.getElementById("accent-color");

    const mode =
        document.getElementById("display-mode");

    function read(key, fallback) {
        try {
            return localStorage.getItem(key) || fallback;
        } catch {
            return fallback;
        }
    }

    function save(key, value) {
        try {
            localStorage.setItem(key, value);
        } catch {
            // Continue if storage is unavailable.
        }
    }

    const systemDark = window.matchMedia(
        "(prefers-color-scheme: dark)"
    );

    function applyTheme() {

        const accent = color.value;

        document.documentElement.style.setProperty(
            "--accent", accent
        );

        const rgb = [
            accent.slice(1, 3),
            accent.slice(3, 5),
            accent.slice(5, 7)
        ].map(value => {
            const channel = parseInt(value, 16) / 255;
            return channel <= 0.04045
                ? channel / 12.92
                : ((channel + 0.055) / 1.055) ** 2.4;
        });

        const luminance =
            0.2126 * rgb[0] +
            0.7152 * rgb[1] +
            0.0722 * rgb[2];

        document.documentElement.style.setProperty(
            "--accent-text",
            luminance > 0.179 ? "#000000" : "#ffffff"
        );

        const dark =
            mode.value === "dark" ||
            (mode.value === "system" && systemDark.matches);

        document.documentElement.dataset.theme =
            dark ? "dark" : "light";

        save("moore-v2-accent", color.value);
        save("moore-v2-mode", mode.value);
    }

    color.value = read("moore-v2-accent", "#172b43");
    mode.value = read("moore-v2-mode", "system");

    if (!mode.value) mode.value = "system";

    color.addEventListener("input", applyTheme);
    mode.addEventListener("change", applyTheme);

    systemDark.addEventListener("change", applyTheme);

    const presets = [
        ["Midnight Blue", "#172b43"],
        ["Lavender", "#8065a7"],
        ["Sage Green", "#56826a"],
        ["Dusty Rose", "#c77d97"],
        ["Warm Neutral", "#ba7951"],
        ["Graphite", "#64748b"]
    ];

    for (const [name, hex] of presets) {

        const button =
            document.createElement("button");

        button.className = "theme-swatch";
        button.style.backgroundColor = hex;
        button.title = name;
        button.setAttribute("aria-label", name);

        button.onclick = () => {
            color.value = hex;
            applyTheme();
        };

        document.getElementById("theme-presets")
            .appendChild(button);
    }

    document.getElementById("reset-theme")
        .onclick = () => {
            color.value = "#172b43";
            mode.value = "system";
            applyTheme();
        };

    applyTheme();
    navigate("today");

})();


/* Synchronize browser system colors with the active theme. */

(() => {

    function syncSystemColors() {

        const surface = getComputedStyle(
            document.body
        ).getPropertyValue("--surface").trim();

        if (!surface || !CSS.supports("color", surface)) {
            return;
        }

        let meta = document.querySelector(
            'meta[name="theme-color"]'
        );

        if (!meta) {
            meta = document.createElement("meta");
            meta.name = "theme-color";
            document.head.appendChild(meta);
        }

        meta.content = surface;
    }

    const observer = new MutationObserver(
        syncSystemColors
    );

    for (const target of [
        document.documentElement,
        document.body
    ]) {
        observer.observe(target, {
            attributes: true,
            attributeFilter: [
                "class", "style", "data-theme"
            ]
        });
    }

    window.matchMedia(
        "(prefers-color-scheme: dark)"
    ).addEventListener("change", syncSystemColors);

    window.addEventListener(
        "pageshow", syncSystemColors
    );

    syncSystemColors();

})();
