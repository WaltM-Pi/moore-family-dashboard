(() => {

    const page = document.querySelector(
        '[data-page="calendar"]'
    );

    if (!page) return;

    const categories = {
        Family: "#39866b",
        Work: "#64748b",
        Appointment: "#3679bc",
        Birthday: "#c77d97",
        Anniversary: "#8065a7",
        Federal: "#ba7951",
        Observance: "#b38a38",
        Other: "#94a3b8"
    };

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

    function key(year, month, day) {
        return `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
    }

    function parse(value) {
        const [y, m, d] = value.split("-").map(Number);
        return new Date(y, m - 1, d, 12);
    }

    function formatDate(value) {
        return parse(value).toLocaleDateString("en-US", {
            weekday: "long",
            month: "long",
            day: "numeric",
            year: "numeric"
        });
    }

    function formatTime(value) {
        if (!value) return "All day";

        const [h, m] = value.split(":").map(Number);

        return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
    }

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

    async function request(url, options = {}) {
        const response = await fetch(url, {
            cache: "no-store",
            ...options
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Request failed.");
        }

        return data;
    }

    let selected = todayKey();
    let year = parse(selected).getFullYear();
    let month = parse(selected).getMonth();

    let events = [];
    let requestId = 0;
    let loading = false;
    let busy = false;
    let failed = false;

    page.innerHTML = `
        <div class="cal-heading">
            <h1>Calendar</h1>
            <button type="button"
                    id="cal-add"
                    class="cal-primary">
                + Event
            </button>
        </div>

        <p class="muted">Your family schedule.</p>

        <div class="cal-toolbar">
            <button id="cal-prev"
                    type="button"
                    aria-label="Previous month">‹</button>

            <h2 id="cal-month"></h2>

            <button id="cal-next"
                    type="button"
                    aria-label="Next month">›</button>
        </div>

        <div class="cal-weekdays">
            <span>Sun</span>
            <span>Mon</span>
            <span>Tue</span>
            <span>Wed</span>
            <span>Thu</span>
            <span>Fri</span>
            <span>Sat</span>
        </div>

        <div id="cal-grid" class="cal-grid"></div>

        <div class="cal-controls">
            <button id="cal-today" type="button">
                Return to today
            </button>

            <button id="cal-settings" type="button">
                Holidays
            </button>
        </div>

        <p id="cal-status"
           class="muted"
           role="status"></p>

        <div id="cal-editor" hidden></div>

        <section class="overview-section">
            <h2 id="cal-agenda-date"></h2>
            <div id="cal-agenda"></div>
        </section>
    `;

    const find = selector => page.querySelector(selector);

    const grid = find("#cal-grid");
    const agenda = find("#cal-agenda");
    const editor = find("#cal-editor");
    const status = find("#cal-status");

    function closeEditor() {
        if (busy) return;
        editor.hidden = true;
        editor.replaceChildren();
    }

    function renderGrid() {

        find("#cal-month").textContent =
            new Date(year, month, 1).toLocaleDateString(
                "en-US", {
                    month: "long",
                    year: "numeric"
                }
            );

        grid.replaceChildren();

        const firstDay = new Date(year, month, 1).getDay();

        const days = new Date(
            year, month + 1, 0
        ).getDate();

        for (let i = 0; i < firstDay; i++) {
            const previous = new Date(
                year, month, i - firstDay + 1
            );

            const cell = el(
                "div", "", "kiosk-outside-day"
            );

            cell.appendChild(el(
                "span",
                String(previous.getDate()),
                "cal-day-number"
            ));

            grid.appendChild(cell);
        }

        const today = todayKey();

        for (let day = 1; day <= days; day++) {

            const date = key(year, month, day);

            const dayEvents = events.filter(
                event => event.date === date
            );

            const cell = button("", () => {

                if (busy) return;

                selected = date;

                closeEditor();
                renderGrid();
                renderAgenda();

                document.dispatchEvent(
                    new CustomEvent("kiosk:day-selected")
                );

            }, "cal-day");

            cell.classList.toggle(
                "selected", date === selected
            );

            cell.classList.toggle(
                "current-day", date === today
            );

            cell.setAttribute(
                "aria-pressed", String(date === selected)
            );

            cell.setAttribute(
                "aria-label",
                `${formatDate(date)}, ${dayEvents.length} events`
            );

            cell.appendChild(
                el("span", String(day), "cal-day-number")
            );

            const dots = el("div", "", "cal-dots");

            for (const event of dayEvents.slice(0, 3)) {

                const dot = el("span", "", "cal-dot");

                dot.style.backgroundColor =
                    categories[event.category] || "#94a3b8";


                const title = el(
                    "span",
                    event.display_title || event.title,
                    "kiosk-event-title"
                );

                title.style.backgroundColor =
                    categories[event.category] || "#64748b";

                dots.appendChild(title);

            }

            if (dayEvents.length > 3) {
                dots.appendChild(el("span", "+", "cal-more"));
            }

            cell.appendChild(dots);
            grid.appendChild(cell);
        }

        const remaining =
            (7 - grid.children.length % 7) % 7;

        for (let i = 1; i <= remaining; i++) {
            const cell = el(
                "div", "", "kiosk-outside-day"
            );

            cell.appendChild(el(
                "span", String(i), "cal-day-number"
            ));

            grid.appendChild(cell);
        }
    }

    function renderAgenda() {

        find("#cal-agenda-date").textContent =
            formatDate(selected);

        agenda.replaceChildren();

        if (loading || failed) {
            agenda.appendChild(
                el("p",
                    loading ? "Loading events..." :
                    "Calendar unavailable. Try again.",
                    "muted")
            );
            return;
        }

        const items = events.filter(
            event => event.date === selected
        );

        if (!items.length) {

            agenda.appendChild(
                el("p", "No scheduled events.", "muted")
            );

        } else {

            for (const event of items) {

                const row = button(
                    "",
                    () => openDetails(event),
                    "cal-event"
                );

                row.style.borderLeftColor =
                    categories[event.category] || "#94a3b8";

                const info = el("div", "", "cal-event-info");

                info.append(
                    el("span",
                        `${formatTime(event.time)} · ${event.category}`,
                        "muted"),
                    el("strong",
                        event.display_title || event.title)
                );

                if (event.recurrence &&
                    event.recurrence !== "none" &&
                    !event.read_only) {

                    info.appendChild(
                        el("small",
                            `Repeats ${event.recurrence}`,
                            "muted")
                    );
                }

                row.append(info, el("span", "›"));

                agenda.appendChild(row);
            }
        }

        agenda.appendChild(
            button("+ Add event", openEditor, "cal-secondary")
        );
    }

    async function loadMonth(clear = false) {

        const id = ++requestId;

        if (clear) events = [];

        loading = true;
        failed = false;

        status.textContent = "Updating calendar...";

        renderGrid();
        renderAgenda();

        const start = key(year, month, 1);

        const end = key(
            year, month,
            new Date(year, month + 1, 0).getDate()
        );

        try {

            const data = await request(
                `/api/events?start=${start}&end=${end}`
            );

            if (id !== requestId) return;

            events = data;
            status.textContent = "";

        } catch (error) {

            if (id !== requestId) return;

            failed = true;
            status.textContent =
                "Unable to load calendar. " + error.message;

        } finally {

            if (id === requestId) {
                loading = false;
                renderGrid();
                renderAgenda();
            }
        }
    }

    function changeMonth(offset) {

        if (busy) return;

        const next = new Date(year, month + offset, 1);

        if (next.getFullYear() < 1900 ||
            next.getFullYear() > 9999) return;

        year = next.getFullYear();
        month = next.getMonth();

        const today = todayKey();

        selected = today.startsWith(
            key(year, month, 1).slice(0, 7)
        ) ? today : key(year, month, 1);

        closeEditor();
        loadMonth(true);
    }

    find("#cal-prev").onclick = () => changeMonth(-1);
    find("#cal-next").onclick = () => changeMonth(1);

    find("#cal-today").onclick = () => {

        if (busy) return;

        selected = todayKey();
        year = parse(selected).getFullYear();
        month = parse(selected).getMonth();

        closeEditor();
        loadMonth(true);
    };

    find("#cal-add").onclick = openEditor;

    function showEditor() {
        editor.hidden = false;
        editor.scrollIntoView({
            block: "nearest",
            behavior: "smooth"
        });
    }

    function openEditor() {

        if (busy) return;

        editor.innerHTML = `
            <h2>New event</h2>

            <form id="cal-form">
                <label for="cal-title">Event name</label>
                <input id="cal-title"
                       maxlength="200"
                       required
                       placeholder="Event name">

                <label for="cal-date">Date</label>
                <input id="cal-date"
                       type="date"
                       required>

                <label class="cal-all-day">
                    <span>
                        <strong>All-day event</strong>
                        <small>No specific start time</small>
                    </span>

                    <input id="cal-all-day"
                           type="checkbox"
                           role="switch"
                           checked>
                </label>

                <div id="cal-time-controls" hidden>
                    <label for="cal-time">Event time</label>
                    <input id="cal-time" type="time" disabled>
                </div>

                <label for="cal-category">Category</label>
                <select id="cal-category">
                    <option>Family</option>
                    <option>Work</option>
                    <option>Appointment</option>
                    <option>Birthday</option>
                    <option>Anniversary</option>
                    <option>Other</option>
                </select>

                <label for="cal-repeat">Repeat</label>
                <select id="cal-repeat">
                    <option value="none">Does not repeat</option>
                    <option value="weekly">Every week</option>
                    <option value="monthly">Every month</option>
                    <option value="yearly">Every year</option>
                </select>

                <div id="cal-milestone" hidden>
                    <label id="cal-year-label"
                           for="cal-year">Starting year</label>

                    <input id="cal-year"
                           type="number"
                           inputmode="numeric"
                           min="1"
                           step="1"
                           placeholder="Optional">
                </div>

                <p id="cal-form-error"
                   class="cal-error"
                   role="alert"></p>

                <div class="cal-form-actions">
                    <button type="button"
                            id="cal-cancel"
                            class="cal-secondary">
                        Cancel
                    </button>

                    <button type="submit"
                            class="cal-primary">
                        Save event
                    </button>
                </div>
            </form>
        `;

        find("#cal-date").value = selected;

        const category = find("#cal-category");
        const repeat = find("#cal-repeat");
        const milestone = find("#cal-year");

        const allDay = find("#cal-all-day");
        const timeInput = find("#cal-time");

        function updateAllDay() {

            find("#cal-time-controls").hidden =
                allDay.checked;

            timeInput.disabled = allDay.checked;
            timeInput.required = !allDay.checked;

            if (allDay.checked) {
                timeInput.value = "";
            }
        }

        allDay.onchange = updateAllDay;
        updateAllDay();

        function updateMilestone() {

            const visible =
                ["Birthday", "Anniversary"].includes(
                    category.value
                ) &&
                ["none", "yearly"].includes(repeat.value);

            find("#cal-milestone").hidden = !visible;

            milestone.disabled = !visible;

            milestone.max =
                find("#cal-date").value.slice(0, 4);

            if (!visible) milestone.value = "";

            find("#cal-year-label").textContent =
                category.value === "Birthday"
                    ? "Birth year (optional)"
                    : "Anniversary year (optional)";
        }

        category.onchange = () => {

            if (["Birthday", "Anniversary"].includes(
                category.value
            )) {
                allDay.checked = true;
            }

            if (category.value === "Appointment") {
                allDay.checked = false;
            }

            updateAllDay();

            repeat.value =
                ["Birthday", "Anniversary"].includes(
                    category.value
                ) ? "yearly" : "none";

            updateMilestone();
        };

        repeat.onchange = updateMilestone;
        find("#cal-date").onchange = updateMilestone;

        updateMilestone();

        find("#cal-cancel").onclick = closeEditor;

        find("#cal-form").onsubmit = async event => {

            event.preventDefault();

            if (busy) return;

            const data = {
                title: find("#cal-title").value.trim(),
                date: find("#cal-date").value,
                time: allDay.checked ? "" : timeInput.value,
                category: category.value,
                recurrence: repeat.value,
                milestone_year:
                    milestone.disabled || !milestone.value
                        ? null
                        : Number(milestone.value)
            };

            if (!data.title) {
                find("#cal-form-error").textContent =
                    "Enter an event name.";
                return;
            }

            busy = true;

            const controls = [
                ...editor.querySelectorAll(
                    "button, input, select"
                )
            ].filter(node => !node.disabled);

            controls.forEach(node => node.disabled = true);

            try {

                await request("/api/events", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(data)
                });

                selected = data.date;
                year = parse(selected).getFullYear();
                month = parse(selected).getMonth();

                busy = false;
                closeEditor();

                await loadMonth(true);

            } catch (error) {

                find("#cal-form-error").textContent =
                    error.message;

            } finally {

                busy = false;

                controls.forEach(
                    node => node.disabled = false
                );
            }
        };

        showEditor();
    }

    function openDetails(event) {

        if (busy) return;

        editor.replaceChildren(
            el("h2", event.display_title || event.title),
            el("p", formatDate(event.date), "muted"),
            el("p",
                `${formatTime(event.time)} · ${event.category}`)
        );

        if (event.read_only) {

            editor.appendChild(
                el("p",
                    "Automatically managed holiday.",
                    "muted")
            );

        } else {

            editor.appendChild(
                el("p",
                    `Repeat: ${event.recurrence || "none"}`,
                    "muted")
            );

            if (event.recurrence &&
                event.recurrence !== "none") {

                editor.appendChild(
                    button(
                        "Delete this occurrence",
                        () => confirmDelete(event, true),
                        "cal-danger"
                    )
                );

                editor.appendChild(
                    button(
                        "Delete entire series",
                        () => confirmDelete(event, false),
                        "cal-danger"
                    )
                );

            } else {

                editor.appendChild(
                    button(
                        "Delete event",
                        () => confirmDelete(event, false),
                        "cal-danger"
                    )
                );
            }
        }

        editor.appendChild(
            button("Close details", closeEditor, "cal-secondary")
        );

        showEditor();
    }

    function confirmDelete(event, occurrenceOnly) {

        if (busy) return;

        editor.replaceChildren(
            el("h2", "Confirm deletion"),
            el("p", event.display_title || event.title),
            el("p",
                occurrenceOnly
                    ? `Remove only ${formatDate(event.date)}?`
                    : event.recurrence !== "none"
                        ? "Remove this entire recurring series?"
                        : "Remove this event permanently?",
                "muted")
        );

        const errorBox = el("p", "", "cal-error");

        const confirm = button(
            "Confirm deletion",
            async () => {

                if (busy) return;

                busy = true;
                confirm.disabled = true;
                cancel.disabled = true;

                const suffix = occurrenceOnly
                    ? `?occurrence=${encodeURIComponent(event.date)}`
                    : "";

                try {

                    await request(
                        `/api/events/${event.id}${suffix}`,
                        { method: "DELETE" }
                    );

                    busy = false;
                    closeEditor();

                    await loadMonth(true);

                } catch (error) {

                    errorBox.textContent = error.message;

                } finally {

                    busy = false;
                    confirm.disabled = false;
                    cancel.disabled = false;
                }
            },
            "cal-danger"
        );

        const cancel = button(
            "Cancel",
            () => openDetails(event),
            "cal-secondary"
        );

        editor.append(errorBox, confirm, cancel);

        showEditor();
    }

    find("#cal-settings").onclick = async () => {

        if (busy) return;

        busy = true;

        editor.replaceChildren(
            el("h2", "Calendar settings"),
            el("p", "Loading settings...", "muted")
        );

        showEditor();

        try {

            const settings = await request(
                "/api/calendar/settings"
            );

            editor.innerHTML = `
                <h2>Calendar settings</h2>
                <p class="muted">
                    These settings apply to the shared family calendar.
                </p>

                <label class="cal-check">
                    <input type="checkbox" id="cal-federal">
                    Federal holidays
                </label>

                <label class="cal-check">
                    <input type="checkbox" id="cal-observances">
                    Seasonal and cultural observances
                </label>

                <p id="cal-settings-error"
                   class="cal-error"></p>

                <div class="cal-form-actions">
                    <button type="button"
                            class="cal-secondary"
                            id="cal-settings-cancel">
                        Cancel
                    </button>

                    <button type="button"
                            class="cal-primary"
                            id="cal-settings-save">
                        Save settings
                    </button>
                </div>
            `;

            find("#cal-federal").checked =
                settings.show_federal;

            find("#cal-observances").checked =
                settings.show_observances;

            find("#cal-settings-cancel").onclick =
                closeEditor;

            find("#cal-settings-save").onclick =
                async () => {

                    if (busy) return;

                    busy = true;

                    const controls = [
                        ...editor.querySelectorAll("button, input")
                    ];

                    controls.forEach(
                        node => node.disabled = true
                    );

                    try {

                        await request("/api/calendar/settings", {
                            method: "PATCH",
                            headers: {
                                "Content-Type": "application/json"
                            },
                            body: JSON.stringify({
                                show_federal:
                                    find("#cal-federal").checked,
                                show_observances:
                                    find("#cal-observances").checked
                            })
                        });

                        busy = false;
                        closeEditor();

                        await loadMonth(true);

                    } catch (error) {

                        find("#cal-settings-error").textContent =
                            error.message;

                    } finally {

                        busy = false;

                        controls.forEach(
                            node => node.disabled = false
                        );
                    }
                };

        } catch (error) {

            editor.replaceChildren(
                el("p", error.message, "cal-error"),
                button("Close", closeEditor, "cal-secondary")
            );

        } finally {
            busy = false;
        }
    };

    document.querySelector(
        '#app-navigation [data-tab="calendar"]'
    ).addEventListener("click", () => {
        if (!busy) loadMonth();
    });

    document.addEventListener("visibilitychange", () => {
        if (!document.hidden && !page.hidden && !busy) {
            loadMonth();
        }
    });

    setInterval(() => {
        if (!page.hidden &&
            !document.hidden &&
            !busy &&
            !loading &&
            editor.hidden) {

            loadMonth();
        }
    }, 60000);

    renderGrid();
    renderAgenda();

    console.log("Family Hub V2 Calendar initialized.");


    /* Kiosk automatic synchronization and date rollover */

    let kioskLastToday = todayKey();
    let kioskRefreshRunning = false;

    async function kioskCalendarRefresh() {

        if (
            kioskRefreshRunning ||
            busy ||
            loading ||
            !editor.hidden ||
            document.hidden ||
            page.hidden ||
            document.querySelector(
                ".kiosk-agenda-overlay:not([hidden])"
            )
        ) {
            return;
        }

        kioskRefreshRunning = true;

        try {

            const currentToday = todayKey();

            if (currentToday !== kioskLastToday) {

                const previousToday = kioskLastToday;
                kioskLastToday = currentToday;

                if (selected === previousToday) {

                    selected = currentToday;

                    const date = parse(currentToday);

                    year = date.getFullYear();
                    month = date.getMonth();
                }
            }

            const start = key(year, month, 1);

            const end = key(
                year,
                month,
                new Date(year, month + 1, 0).getDate()
            );

            const snapshotYear = year;
            const snapshotMonth = month;
            const snapshotRequest = requestId;

            const data = await request(
                `/api/events?start=${start}&end=${end}`
            );

            if (
                year !== snapshotYear ||
                month !== snapshotMonth ||
                requestId !== snapshotRequest ||
                busy ||
                loading ||
                page.hidden ||
                !editor.hidden ||
                document.querySelector(
                    ".kiosk-agenda-overlay:not([hidden])"
                )
            ) {
                return;
            }

            if (!Array.isArray(data)) {
                throw new Error("Invalid calendar response");
            }

            events = data;
            failed = false;
            status.textContent = "";

            renderGrid();
            renderAgenda();

        } catch (error) {

            console.warn(
                "Kiosk calendar refresh failed:",
                error
            );

        } finally {

            kioskRefreshRunning = false;
        }
    }

    setInterval(kioskCalendarRefresh, 30000);

    document.addEventListener(
        "visibilitychange",
        kioskCalendarRefresh
    );

    console.log("Kiosk automatic synchronization enabled.");

})();
