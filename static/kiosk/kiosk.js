(() => {
    "use strict";

    const header = document.querySelector(".app-header");
    const brand = header.querySelector(".brand");
    const content = document.getElementById("app-content");

    const calendar = document.querySelector(
        '[data-page="calendar"]'
    );

    const clock = document.createElement("div");
    clock.className = "kiosk-clock";

    const time = document.createElement("span");
    time.className = "kiosk-time";

    const date = document.createElement("span");
    date.className = "kiosk-date";

    clock.append(time, date);
    header.prepend(clock);

    const weather = document.createElement("div");
    weather.className = "kiosk-weather";

    const temperature = document.createElement("span");
    temperature.className = "kiosk-temperature";
    temperature.textContent = "--°F";

    const details = document.createElement("div");
    details.className = "kiosk-weather-detail";
    details.textContent = "Loading weather...";

    weather.append(temperature, details);
    header.insertBefore(weather, brand);

    function updateClock() {
        const now = new Date();

        time.textContent = now.toLocaleTimeString("en-US", {
            hour: "numeric",
            minute: "2-digit",
            timeZone: "America/New_York"
        });

        date.textContent = now.toLocaleDateString("en-US", {
            weekday: "long",
            month: "long",
            day: "numeric",
            timeZone: "America/New_York"
        });
    }

    async function updateWeather() {
        try {
            const response = await fetch("/api/weather", {
                cache: "no-store"
            });

            if (!response.ok) throw new Error("Weather");

            const data = await response.json();

            if (data.temperature_2m == null ||
                !Number.isFinite(Number(data.temperature_2m))) {
                throw new Error("Invalid temperature");
            }

            temperature.textContent =
                `${Math.round(data.temperature_2m)}°F`;

            details.replaceChildren();

            const city = document.createElement("div");
            city.textContent = "Columbia, SC";

            const feels = document.createElement("div");
            feels.textContent =
                data.apparent_temperature == null
                ? "Local weather"
                : `Feels like ${Math.round(
                    data.apparent_temperature
                )}°F`;

            details.append(city, feels);

        } catch {
            temperature.textContent = "--°F";
            details.textContent = "Weather unavailable";
        }
    }

    updateClock();
    updateWeather();

    setInterval(updateClock, 1000);
    setInterval(updateWeather, 300000);

    const agenda = calendar.querySelector(".overview-section");
    const editor = calendar.querySelector("#cal-editor");

    const overlay = document.createElement("div");
    overlay.className = "kiosk-agenda-overlay";
    overlay.hidden = true;

    const dialog = document.createElement("div");
    dialog.className = "kiosk-agenda-dialog";
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", "Daily calendar agenda");

    const heading = document.createElement("div");
    heading.className = "kiosk-dialog-heading";

    const label = document.createElement("strong");
    label.textContent = "Daily agenda";

    const close = document.createElement("button");
    close.type = "button";
    close.textContent = "×";
    close.setAttribute("aria-label", "Close agenda");

    heading.append(label, close);
    dialog.append(heading, agenda, editor);
    overlay.appendChild(dialog);
    calendar.appendChild(overlay);

    function openAgenda() {
        overlay.hidden = false;
        close.focus();
    }

    function closeAgenda() {
        if (!editor.hidden) return;
        overlay.hidden = true;
    }

    close.onclick = closeAgenda;

    overlay.onclick = event => {
        if (event.target === overlay) closeAgenda();
    };

    document.addEventListener(
        "kiosk:day-selected",
        openAgenda
    );

    const editorObserver = new MutationObserver(() => {
        if (!editor.hidden) openAgenda();
    });

    editorObserver.observe(editor, {
        attributes: true,
        attributeFilter: ["hidden"]
    });

    const controls = calendar.querySelector(".cal-controls");

    const add = document.createElement("button");
    add.type = "button";
    add.textContent = "+ Event";
    add.onclick = () => {
        openAgenda();
        calendar.querySelector("#cal-add").click();
    };

    controls.appendChild(add);

    function syncLayout() {
        content.classList.toggle(
            "calendar-active",
            !calendar.hidden
        );
    }

    new MutationObserver(syncLayout).observe(calendar, {
        attributes: true,
        attributeFilter: ["hidden"]
    });

    document.querySelector(
        '#app-navigation [data-tab="calendar"]'
    ).click();

    syncLayout();

    console.log("Moore calendar-first kiosk initialized.");
})();

(() => {
    "use strict";

    const calendar = document.querySelector(
        '[data-page="calendar"]'
    );

    const toolbar = calendar.querySelector(".cal-toolbar");
    const controls = calendar.querySelector(".cal-controls");

    const header = document.createElement("div");
    header.className = "kiosk-calendar-header";

    toolbar.before(header);
    header.append(toolbar, controls);

    const today = document.getElementById("cal-today");
    today.textContent = "Today";

    const eva = document.getElementById("eva-button");
    eva.textContent = "✦ EVA";

    console.log("Kiosk visual refinements initialized.");
})();
