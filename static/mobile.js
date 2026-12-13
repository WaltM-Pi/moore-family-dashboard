// ========================================
// MOORE FAMILY HUB - MOBILE NAVIGATION
// ========================================

(() => {

    const kioskMode =
        new URLSearchParams(window.location.search)
            .get("kiosk") === "1";

    const mobileScreen = window.matchMedia(
        "(max-width: 767px)"
    );

    const icons = {

        home: `
            <path d="M3 10L12 3l9 7"/>
            <path d="M5 9v12h14V9"/>
            <path d="M9 21v-8h6v8"/>
        `,

        calendar: `
            <rect x="3" y="5" width="18"
                  height="16" rx="2"/>
            <path d="M16 3v4M8 3v4M3 11h18"/>
        `,

        meals: `
            <path d="M4 3v7a3 3 0 006 0V3"/>
            <path d="M7 3v18"/>
            <path d="M20 3c-4 0-5 4-5 9h5v9"/>
        `,

        shop: `
            <path d="M2 3h3l3 12h11l3-9H6"/>
            <circle cx="9" cy="20" r="1"/>
            <circle cx="19" cy="20" r="1"/>
        `,

        tasks: `
            <rect x="4" y="3" width="16"
                  height="18" rx="2"/>
            <path d="M8 8l1 1 3-3M14 8h3"/>
            <path d="M8 15l1 1 3-3M14 15h3"/>
        `
    };

    const navigation = document.createElement("nav");

    navigation.className = "family-mobile-nav";
    navigation.setAttribute(
        "aria-label", "Mobile navigation"
    );

    const tabs = [
        ["home", "Home"],
        ["calendar", "Calendar"],
        ["meals", "Meals"],
        ["shop", "Shop"],
        ["tasks", "Tasks"]
    ];

    function setActive(tab) {

        navigation.querySelectorAll("button")
            .forEach(button => {

                const active =
                    button.dataset.tab === tab;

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
    }

    function openPanel(type) {

        const panel = document.getElementById(
            `${type}-panel`
        );

        if (!panel) return false;

        if (!panel.open) {
            panel.showModal();
        }

        loadList(type);

        return true;
    }

    function navigate(tab) {

        if (tab === "home") {

            window.scrollTo({
                top: 0,
                behavior: "smooth"
            });

        } else if (tab === "calendar") {

            document.querySelector(".card.calendar")
                ?.scrollIntoView({
                    behavior: "smooth",
                    block: "start"
                });

        } else if (tab === "shop") {

            if (!openPanel("grocery")) return;

        } else if (tab === "tasks") {

            if (!openPanel("todo")) return;

        } else if (tab === "meals") {

            const panel =
                document.getElementById("meal-panel");

            if (!panel) return;

            if (!panel.open) {
                panel.showModal();
            }

            loadMeals();
        }

        setActive(tab);
    }

    for (const [id, label] of tabs) {

        const button = document.createElement("button");

        button.type = "button";
        button.dataset.tab = id;

        button.innerHTML = `
            <svg viewBox="0 0 24 24"
                 fill="none"
                 stroke="currentColor"
                 stroke-width="1.8"
                 stroke-linecap="round"
                 stroke-linejoin="round"
                 aria-hidden="true">
                ${icons[id]}
            </svg>
            <span>${label}</span>
        `;

        button.addEventListener(
            "click", () => navigate(id)
        );

        navigation.appendChild(button);
    }

    document.body.appendChild(navigation);

    function applyMobileMode() {

        const enabled =
            mobileScreen.matches && !kioskMode;

        document.body.classList.toggle(
            "family-mobile", enabled
        );

        navigation.hidden = !enabled;

        if (typeof generateCalendar === "function") {
            generateCalendar();
        }
    }

    for (const type of ["grocery", "todo"]) {

        const panel = document.getElementById(
            `${type}-panel`
        );

        panel?.addEventListener("close", () => {
            setActive("home");
        });
    }

    mobileScreen.addEventListener(
        "change", applyMobileMode
    );

    document.getElementById("meal-panel")
        ?.addEventListener("close", () => {
            setActive("home");
        });

    setActive("home");
    applyMobileMode();

    console.log("Family Hub mobile navigation ready.");

})();
