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
    let taskLoading = false;
    let taskError = "";

    function completionMember() {

        try {

            const member = localStorage.getItem(
                "moore-v2-household-member"
            );

            return ["Walter", "Lily"].includes(member)
                ? member
                : null;

        } catch {

            return null;
        }
    }

    async function loadTasks() {

        if (taskBusy || taskLoading) return;

        taskLoading = true;

        try {

            const [todos, chores] = await Promise.all([
                request("/api/lists/todo"),
                request("/api/chores/today")
            ]);

            if (
                !Array.isArray(todos) ||
                !Array.isArray(chores)
            ) {

                throw new Error("Invalid task response");
            }

            const items = [
                ...todos.map(item => ({
                    ...item,
                    kind: "todo",
                    done: Boolean(item.completed)
                })),

                ...chores.filter(item =>
                    ["pending", "completed"].includes(item.status)
                ).map(item => ({
                    ...item,
                    kind: "chore",
                    done: item.status === "completed"
                }))
            ];

            const outstanding = items.filter(
                item => !item.done
            );

            const completed =
                items.length - outstanding.length;

            const minutes = outstanding.filter(
                item => item.kind === "chore"
            ).reduce(
                (sum, item) => sum + item.estimated_minutes,
                0
            );

            const hours = Math.floor(minutes / 60);

            const duration = hours
                ? `${hours}h ${minutes % 60}m`
                : `${minutes} min`;

            function priority(item) {

                if (item.overdue) return 0;

                if (item.kind === "todo") return 1;

                if (item.reminder_time) return 2;

                if (item.frequency !== "daily") return 3;

                return 4;
            }

            outstanding.sort(
                (a, b) =>
                    priority(a) - priority(b) ||
                    (a.reminder_time || "")
                        .localeCompare(b.reminder_time || "")
            );

            tasks.replaceChildren();

            tasks.append(
                element("p",
                    `${completed} of ${items.length} complete`,
                    "muted"
                ),
                element("p",
                    `${duration} of scheduled chores remaining`,
                    "muted"
                )
            );

            const track = element(
                "div", "", "today-progress"
            );

            const fill = element("div");

            fill.style.width =
                `${items.length
                    ? completed / items.length * 100
                    : 0}%`;

            track.appendChild(fill);

            tasks.appendChild(track);

            const feedback = element(
                "p", taskError, "today-task-feedback"
            );

            feedback.setAttribute("role", "status");

            if (taskError) {
                tasks.appendChild(feedback);
            }

            if (!outstanding.length) {

                tasks.appendChild(
                    element("p",
                        "You're all caught up!",
                        "muted"
                    )
                );
            }

            for (const item of outstanding.slice(0, 5)) {

                const row = element(
                    "label", "", "today-task"
                );

                const checkbox =
                    document.createElement("input");

                checkbox.type = "checkbox";

                checkbox.checked = false;

                const info = element(
                    "div", "", "today-task-detail"
                );

                info.appendChild(
                    element("span", item.title)
                );

                if (item.kind === "chore") {

                    const details = [
                        `${item.estimated_minutes} min`,
                        item.assigned_to
                    ];

                    if (item.overdue) {
                        details.push("Overdue");
                    }

                    if (item.reminder_time) {

                        details.push(
                            `Reminder ${formatTime(item.reminder_time)}`
                        );
                    }

                    info.appendChild(
                        element("small",
                            details.join(" · "),
                            "muted"
                        )
                    );

                } else {

                    info.appendChild(
                        element("small",
                            "One-time task",
                            "muted"
                        )
                    );
                }

                checkbox.onchange = async () => {

                    if (taskBusy || taskLoading) {

                        checkbox.checked = false;

                        return;
                    }

                    taskBusy = true;
                    taskError = "";

                    tasks.querySelectorAll("input")
                        .forEach(input => input.disabled = true);

                    try {

                        const isChore =
                            item.kind === "chore";

                        await request(
                            isChore
                                ? `/api/chores/occurrences/${item.id}`
                                : `/api/lists/todo/${item.id}`,
                            {
                                method: "PATCH",
                                headers: {
                                    "Content-Type": "application/json"
                                },
                                body: JSON.stringify(
                                    isChore
                                        ? {
                                            status: "completed",
                                            completed_by: completionMember()
                                        }
                                        : {completed: true}
                                )
                            }
                        );

                    } catch {

                        checkbox.checked = false;

                        taskError =
                            "Unable to confirm completion. Refresh to verify.";

                    } finally {

                        taskBusy = false;

                        tasks.querySelectorAll("input")
                            .forEach(input => input.disabled = false);

                        await loadTasks();
                    }
                };

                row.append(checkbox, info);

                tasks.appendChild(row);
            }

            if (outstanding.length > 5) {

                tasks.appendChild(
                    element("p",
                        `${outstanding.length - 5} additional outstanding responsibilities`,
                        "muted"
                    )
                );
            }

            action(tasks, "View all tasks", "tasks");

        } catch {

            message(
                tasks,
                "Unable to synchronize household tasks."
            );

            action(tasks, "View all tasks", "tasks");

        } finally {

            taskLoading = false;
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
