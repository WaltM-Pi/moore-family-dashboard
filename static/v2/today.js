(() => {

    const page = document.querySelector(
        '[data-page="today"]'
    );

    if (!page) return;

    const sections = page.querySelectorAll(
        ".overview-section"
    );

    const weather = page.querySelector(
        ".weather-summary"
    );

    function element(tag, text, className = "") {
        const node = document.createElement(tag);
        node.textContent = text;
        node.className = className;
        return node;
    }

    function sectionContent(section, title) {
        section.replaceChildren(
            element("h2", title)
        );

        const content = element("div", "", "today-content");

        section.appendChild(content);

        return content;
    }

    function openTab(tab) {
        document.querySelector(
            `#app-navigation [data-tab="${tab}"]`
        )?.click();
    }

    function dateKey(offset = 0) {

        const parts = new Intl.DateTimeFormat(
            "en-US",
            {
                year: "numeric",
                month: "2-digit",
                day: "2-digit",
                timeZone: "America/New_York"
            }
        ).formatToParts(new Date());

        const get = type =>
            Number(parts.find(p => p.type === type).value);

        const date = new Date(Date.UTC(
            get("year"),
            get("month") - 1,
            get("day") + offset
        ));

        return date.toISOString().slice(0, 10);
    }

    async function request(url, options = {}) {

        const response = await fetch(url, {
            cache: "no-store",
            ...options
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        return response.json();
    }

    function message(container, text) {
        container.replaceChildren(
            element("p", text, "muted")
        );
    }

    function action(container, label, tab) {

        const button = element(
            "button", label, "today-action"
        );

        button.type = "button";
        button.onclick = () => openTab(tab);

        container.appendChild(button);
    }

    const schedule = sectionContent(
        sections[0], "Today's schedule"
    );

    const tasks = sectionContent(
        sections[1], "Household tasks"
    );

    const dinner = sectionContent(
        sections[2], "Tonight's dinner"
    );

    const groceries = sectionContent(
        sections[3], "Grocery list"
    );

    const tomorrowSection = element(
        "section", "", "overview-section"
    );

    sections[4].before(tomorrowSection);

    const tomorrow = sectionContent(
        tomorrowSection, "Tomorrow"
    );

    function formatTime(value) {

        if (!value) return "All day";

        const [hours, minutes] = value.split(":").map(Number);

        if (!Number.isFinite(hours) ||
            !Number.isFinite(minutes)) return value;

        return `${hours % 12 || 12}:${String(minutes)
            .padStart(2, "0")} ${hours < 12 ? "AM" : "PM"}`;
    }

    const categoryColors = {
        Appointment: "#3679bc",
        Family: "#39866b",
        Work: "#64748b",
        Birthday: "#c77d97",
        Anniversary: "#8065a7",
        Holiday: "#ba7951",
        Other: "#64748b"
    };

    function renderEvents(container, items, emptyText) {

        container.replaceChildren();

        if (!items.length) {
            message(container, emptyText);
            return;
        }

        items.sort((a, b) =>
            (a.time || "").localeCompare(b.time || "")
        );

        for (const event of items) {

            const row = element("div", "", "today-event");

            row.style.borderLeftColor =
                categoryColors[event.category] || "#64748b";

            const detail = element("div", "", "today-event-detail");

            detail.append(
                element("strong",
                    event.display_title || event.title),
                element("span", event.category || "Event", "muted")
            );

            row.append(
                element("span",
                    formatTime(event.time), "today-event-time"),
                detail
            );

            container.appendChild(row);
        }
    }

    async function loadWeather() {

        try {

            const data = await request("/api/weather");

            if (data.temperature_2m == null ||
                !Number.isFinite(Number(data.temperature_2m))) {
                throw new Error("Weather unavailable");
            }

            weather.replaceChildren(
                element("span", "COLUMBIA, SC"),
                element("h2",
                    `${Math.round(data.temperature_2m)}°F`)
            );

            if (data.apparent_temperature != null) {
                weather.appendChild(
                    element("p",
                        `Feels like ${Math.round(
                            data.apparent_temperature
                        )}°F`)
                );
            }

            const details = element(
                "div", "", "today-weather-details"
            );

            for (const [value, label] of [
                [data.relative_humidity_2m, "% humidity"],
                [data.wind_speed_10m, " mph wind"]
            ]) {
                if (value != null) {
                    details.appendChild(
                        element("span", `${value}${label}`)
                    );
                }
            }

            weather.appendChild(details);

        } catch {

            weather.replaceChildren(
                element("span", "LOCAL WEATHER"),
                element("h2", "Weather unavailable"),
                element("p", "We'll retry automatically.")
            );
        }
    }

    async function loadEvents() {

        try {

            const todayKey = dateKey();
            const tomorrowKey = dateKey(1);

            const events = await request(
                `/api/events?start=${todayKey}&end=${tomorrowKey}`
            );

            renderEvents(
                schedule,
                events.filter(e => e.date === todayKey),
                "No scheduled events today."
            );

            renderEvents(
                tomorrow,
                events.filter(e => e.date === tomorrowKey),
                "Nothing scheduled tomorrow."
            );

            action(schedule, "Open calendar", "calendar");

        } catch {

            message(schedule, "Unable to load today's events.");
            message(tomorrow, "Unable to load tomorrow's events.");
        }
    }

    let taskBusy = false;

    async function loadTasks() {

        if (taskBusy) return;

        try {

            const items = await request("/api/lists/todo");

            if (taskBusy) return;

            const completed = items.filter(
                item => Number(item.completed) === 1
            ).length;

            const total = items.length;

            tasks.replaceChildren();

            tasks.appendChild(
                element("p",
                    `${completed} of ${total} complete`,
                    "muted")
            );

            const track = element(
                "div", "", "today-progress"
            );

            const fill = element("div");

            fill.style.width =
                `${total ? completed / total * 100 : 0}%`;

            track.appendChild(fill);
            tasks.appendChild(track);

            if (!total) {

                tasks.appendChild(
                    element("p", "No tasks added yet.", "muted")
                );
            }

            for (const item of items.slice(0, 5)) {

                const row = element(
                    "label", "", "today-task"
                );

                const checkbox = document.createElement("input");

                checkbox.type = "checkbox";
                checkbox.checked = Number(item.completed) === 1;

                const label = element("span", item.title);

                row.classList.toggle(
                    "completed", checkbox.checked
                );

                checkbox.onchange = async () => {

                    if (taskBusy) {
                        checkbox.checked = !checkbox.checked;
                        return;
                    }

                    const desired = checkbox.checked;

                    taskBusy = true;

                    tasks.querySelectorAll("input")
                        .forEach(input => input.disabled = true);

                    try {

                        await request(
                            `/api/lists/todo/${item.id}`,
                            {
                                method: "PATCH",
                                headers: {
                                    "Content-Type": "application/json"
                                },
                                body: JSON.stringify({
                                    completed: desired
                                })
                            }
                        );

                    } catch {

                        checkbox.checked = !desired;
                        alert("Unable to update task. Please try again.");

                    } finally {

                        taskBusy = false;

                        tasks.querySelectorAll("input")
                            .forEach(input => input.disabled = false);

                        await loadTasks();
                    }
                };

                row.append(checkbox, label);
                tasks.appendChild(row);
            }

            action(tasks, "View all tasks", "tasks");

        } catch {

            message(tasks, "Unable to load household tasks.");
        }
    }

    async function loadDinner() {

        try {

            const todayKey = dateKey();

            const meals = await request(
                `/api/meals?start=${todayKey}`
            );

            const meal = meals.find(
                item => item.meal_date === todayKey
            );

            dinner.replaceChildren();

            if (!meal) {

                dinner.appendChild(
                    element("p", "No dinner planned today.", "muted")
                );

            } else {

                dinner.append(
                    element("strong", meal.title, "today-meal-title"),
                    element("p",
                        `${(meal.ingredients || []).length} ingredients`,
                        "muted")
                );
            }

            action(dinner, "Open meal planner", "meals");

        } catch {

            message(dinner, "Unable to load tonight's dinner.");
        }
    }

    async function loadGroceries() {

        try {

            const items = await request("/api/lists/grocery");

            const outstanding = items.filter(
                item => Number(item.completed) === 0
            );

            groceries.replaceChildren(
                element("strong",
                    `${outstanding.length} items remaining`,
                    "today-meal-title")
            );

            groceries.appendChild(
                element("p",
                    outstanding.length
                        ? `${items.length - outstanding.length} purchased`
                        : "You're all caught up!",
                    "muted")
            );

            action(groceries, "Open grocery list", "groceries");

        } catch {

            message(groceries, "Unable to load grocery list.");
        }
    }

    let refreshing = false;

    async function refresh() {

        if (refreshing || document.hidden || page.hidden) {
            return;
        }

        refreshing = true;

        try {

            await Promise.allSettled([
                loadWeather(),
                loadEvents(),
                loadTasks(),
                loadDinner(),
                loadGroceries()
            ]);

        } finally {

            refreshing = false;
        }
    }

    for (const container of [
        schedule, tasks, dinner, groceries, tomorrow
    ]) {
        message(container, "Loading...");
    }

    document.querySelector(
        '#app-navigation [data-tab="today"]'
    )?.addEventListener("click", refresh);

    document.addEventListener("visibilitychange", refresh);

    refresh();

    setInterval(refresh, 60000);

    console.log("Family Hub V2 Today initialized.");

})();
