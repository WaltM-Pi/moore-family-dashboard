(() => {

    const page = document.querySelector('[data-page="tasks"]');

    if (!page) return;

    const API = "/api/chores";
    const TODO = "/api/lists/todo";

    let chores = [];
    let rescheduled = [];
    let editingOccurrence = null;
    let todos = [];
    let templates = [];
    let history = [];

    let view = "today";
    let busy = false;
    let loading = false;
    let editingRoutine = false;

    const expandedRoutines = new Set();

    let lastRoutineDay = null;

    function currentWeekday() {

        const weekday = new Intl.DateTimeFormat(
            "en-US",
            {
                weekday: "long",
                timeZone: "America/New_York"
            }
        ).format(new Date());

        return days.indexOf(weekday);
    }

    let householdMember = "Either";

    try {

        const saved = localStorage.getItem(
            "moore-v2-household-member"
        );

        if (["Walter", "Lily"].includes(saved)) {

            householdMember = saved;
        }

    } catch {}


    const days = [
        "Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"
    ];

    page.innerHTML = `
        <div class="tv-heading">
            <h1>Tasks</h1>
            <p>Manage your household together.</p>
        </div>

        <section class="tv-progress">
            <small>HOUSEHOLD PROGRESS</small>
            <h2 id="tv-count">Loading...</h2>
            <div class="tv-track">
                <div id="tv-fill"></div>
            </div>
            <p id="tv-estimate"></p>
        </section>

        <nav class="tv-tabs">
            <button data-tv-view="today">Today</button>
            <button data-tv-view="routine">Routine</button>
            <button data-tv-view="history">History</button>
        </nav>

        <p id="tv-status" role="status"></p>

        <form id="tv-add" class="tv-add">
            <input
                id="tv-title"
                placeholder="Add a one-time task..."
                maxlength="200"
                required
            >
            <button type="submit">Add</button>
        </form>

        <div id="tv-member" class="tv-member">
            <label for="tv-completed-by">Completing chores as</label>
            <select id="tv-completed-by">
                <option value="Either">Not specified</option>
                <option>Walter</option>
                <option>Lily</option>
            </select>
        </div>

        <button type="button"
                id="tv-new-routine"
                class="tv-secondary"
                hidden>
            + Add recurring chore
        </button>

        <section id="tv-editor" hidden></section>

        <section id="tv-content"></section>

        <button id="tv-refresh" class="tv-secondary">
            Refresh tasks
        </button>
    `;

    const find = selector => page.querySelector(selector);

    function el(tag, text = "", className = "") {

        const node = document.createElement(tag);

        node.textContent = text;
        node.className = className;

        return node;
    }

    function button(label, callback, className = "") {

        const control = el("button", label, className);

        control.type = "button";
        control.onclick = callback;

        return control;
    }

    async function request(url, method = "GET", data) {

        const options = {
            method,
            cache: "no-store"
        };

        if (data !== undefined) {

            options.headers = {
                "Content-Type": "application/json"
            };

            options.body = JSON.stringify(data);
        }

        const response = await fetch(url, options);

        const result = await response.json()
            .catch(() => ({}));

        if (!response.ok) {

            throw new Error(
                result.error || `HTTP ${response.status}`
            );
        }

        return result;
    }

    function status(message, error = false) {

        const area = find("#tv-status");

        area.textContent = message;

        area.classList.toggle("tv-error", error);
    }

    function lock(value) {

        busy = value;

        page.querySelectorAll("button, input, select")
            .forEach(control => {

                if (value && !control.disabled) {

                    control.dataset.tvLocked = "1";
                    control.disabled = true;

                } else if (
                    !value && control.dataset.tvLocked
                ) {

                    control.disabled = false;
                    delete control.dataset.tvLocked;
                }
            });
    }

    async function mutate(action, message) {

        if (busy || loading) return;

        lock(true);

        try {

            await action();

            const refreshed = await load(true);

            status(refreshed
                ? message
                : "Saved. Refresh to verify the latest records.",
                !refreshed
            );

        } catch (error) {

            status(error.message, true);

            await load(true);

        } finally {

            lock(false);
        }
    }

    function section(
        container, title, items, renderer,
        groupKey = title
    ) {

        if (!items.length) return;

        if (view === "routine") {

            const group = el(
                "details", "", "tv-group tv-routine-group"
            );

            group.dataset.routineKey = groupKey;

            group.open = expandedRoutines.has(groupKey);

            const heading = el(
                "summary", "", "tv-routine-summary"
            );

            heading.append(
                el("strong", title),
                el("span",
                    `${items.length} chores`,
                    "tv-routine-count"
                ),
                el("span", "", "tv-routine-arrow")
            );

            group.appendChild(heading);

            group.addEventListener("toggle", () => {

                if (!group.isConnected) return;

                if (group.open) {
                    expandedRoutines.add(groupKey);
                } else {
                    expandedRoutines.delete(groupKey);
                }
            });

            for (const item of items) {
                group.appendChild(renderer(item));
            }

            container.appendChild(group);

            return;
        }

        const group = el("section", "", "tv-group");

        group.appendChild(el("h2", title));

        for (const item of items) {
            group.appendChild(renderer(item));
        }

        container.appendChild(group);
    }

    function updateProgress() {

        const activeChores = chores.filter(
            item => item.status !== "skipped"
                && item.status !== "missed"
        );

        const completed =
            activeChores.filter(
                item => item.status === "completed"
            ).length +
            todos.filter(
                item => Boolean(item.completed)
            ).length;

        const total = activeChores.length + todos.length;

        const minutes = chores.filter(
            item => item.status === "pending"
        ).reduce(
            (sum, item) => sum + item.estimated_minutes,
            0
        );

        find("#tv-count").textContent =
            `${completed} of ${total} complete`;

        find("#tv-fill").style.width =
            `${total ? completed / total * 100 : 0}%`;

        const hours = Math.floor(minutes / 60);

        const duration = hours
            ? `${hours}h ${minutes % 60}m`
            : `${minutes} minutes`;

        find("#tv-estimate").textContent =
            `${total - completed} remaining | ${duration} of scheduled chores`;
    }

    function closeRoutineEditor() {

        editingRoutine = false;

        find("#tv-editor").replaceChildren();

        find("#tv-editor").hidden = true;
    }

    function openRoutineEditor(item = null) {

        if (busy || loading || editingRoutine) return;

        editingRoutine = true;

        const editor = find("#tv-editor");

        editor.hidden = false;

        editor.replaceChildren(
            window.createChoreEditorV2(
                item,

                async data => {

                    await mutate(
                        async () => {

                            await request(
                                item
                                    ? `${API}/templates/${item.id}`
                                    : `${API}/templates`,
                                item ? "PUT" : "POST",
                                data
                            );

                            closeRoutineEditor();
                        },
                        item
                            ? "Routine updated."
                            : "Recurring chore added."
                    );
                },

                closeRoutineEditor
            )
        );

        editor.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
    }

    function householdDate(offset = 0) {

        const parts = new Intl.DateTimeFormat(
            "en-US",
            {
                year: "numeric",
                month: "2-digit",
                day: "2-digit",
                timeZone: "America/New_York"
            }
        ).formatToParts(new Date());

        const get = type => Number(
            parts.find(part => part.type === type).value
        );

        return new Date(Date.UTC(
            get("year"),
            get("month") - 1,
            get("day") + offset
        )).toISOString().slice(0, 10);
    }

    function rescheduleControls(item) {

        const container = el(
            "div", "", "tv-reschedule"
        );

        const editor = el(
            "div", "", "tv-reschedule-editor"
        );

        editor.hidden = true;

        const label = el(
            "label", "New scheduled date"
        );

        const input = document.createElement("input");

        input.type = "date";
        input.min = householdDate();
        input.max = householdDate(366);

        input.value =
            item.rescheduled_date || householdDate(1);

        label.appendChild(input);

        const close = () => {

            editor.hidden = true;
            editingOccurrence = null;
        };

        async function save(date) {

            if (busy || loading || !date) return;

            await mutate(
                async () => {

                    await request(
                        `${API}/occurrences/${item.id}/reschedule`,
                        "PATCH",
                        {date}
                    );

                    close();
                },
                "Chore rescheduled."
            );
        }

        editor.append(
            label,
            button(
                "Move to tomorrow",
                () => save(householdDate(1)),
                "tv-secondary"
            ),
            button(
                "Save selected date",
                () => save(input.value),
                "tv-secondary"
            ),
            button(
                "Cancel",
                close,
                "tv-text-button"
            )
        );

        container.append(
            button(
                "Reschedule",
                () => {

                    if (
                        busy ||
                        loading ||
                        editingOccurrence !== null
                    ) return;

                    editingOccurrence = item.id;
                    editor.hidden = false;
                },
                "tv-text-button"
            ),
            editor
        );

        return container;
    }

    function rescheduledRow(item) {

        const row = el("article", "", "tv-row");
        const info = el("div", "", "tv-detail");

        info.append(
            el("strong", item.title),
            el("small",
                `Moved from ${item.due_date} to ${item.rescheduled_date}`
            ),
            el("small",
                `${item.estimated_minutes} min · ${item.assigned_to}`
            ),
            rescheduleControls(item)
        );

        row.appendChild(info);

        return row;
    }

    function choreRow(item) {

        const row = el("article", "", "tv-row");

        const check = document.createElement("input");

        check.type = "checkbox";

        check.checked = item.status === "completed";

        check.setAttribute("aria-label", item.title);

        check.onchange = () => {

            if (busy || loading) {

                check.checked =
                    item.status === "completed";

                return;
            }

            const desired = check.checked;

            mutate(
                () => request(
                    `${API}/occurrences/${item.id}`,
                    "PATCH",
                    {
                        status: desired
                            ? "completed"
                            : "pending",
                        completed_by:
                            householdMember === "Either"
                                ? null
                                : householdMember
                    }
                ),
                desired ? "Chore completed." : "Chore reopened."
            );
        };

        const info = el("div", "", "tv-detail");

        const title = el("strong", item.title);

        if (item.status === "completed") {
            title.classList.add("tv-done");
        }

        const details = [
            item.category,
            `${item.estimated_minutes} min`,
            item.assigned_to
        ];

        if (item.maintenance_check) {
            details.push("Inspection only");
        }

        if (item.overdue) {
            details.push(`Overdue since ${item.effective_date || item.due_date}`);
        }

        if (item.rescheduled_date) {
            details.push(`Moved from ${item.due_date}`);
        }

        if (item.reminder_time) {
            details.push(`Reminder ${item.reminder_time}`);
        }

        info.append(
            title,
            el("small", details.join(" · "))
        );

        if (item.status === "skipped") {

            check.disabled = true;

            info.appendChild(el("small", "Skipped"));

            info.appendChild(button(
                "Reopen",
                () => mutate(
                    () => request(
                        `${API}/occurrences/${item.id}`,
                        "PATCH",
                        {status: "pending"}
                    ),
                    "Chore reopened."
                ),
                "tv-text-button"
            ));

        } else if (item.status === "pending") {

            if (item.frequency !== "daily") {
                info.appendChild(rescheduleControls(item));
            }

            info.appendChild(button(
                "Skip this occurrence",
                () => mutate(
                    () => request(
                        `${API}/occurrences/${item.id}`,
                        "PATCH",
                        {status: "skipped"}
                    ),
                    "Chore skipped."
                ),
                "tv-text-button"
            ));
        }

        row.append(check, info);

        return row;
    }

    function todoRow(item) {

        const row = el("article", "", "tv-row");

        const check = document.createElement("input");

        check.type = "checkbox";
        check.checked = Boolean(item.completed);

        check.setAttribute("aria-label", item.title);

        check.onchange = () => {

            if (busy || loading) {

                check.checked = Boolean(item.completed);

                return;
            }

            const desired = check.checked;

            mutate(
                () => request(
                    `${TODO}/${item.id}`,
                    "PATCH",
                    {completed: desired}
                ),
                "Task updated."
            );
        };

        const info = el("div", "", "tv-detail");

        const title = el("strong", item.title);

        if (item.completed) {
            title.classList.add("tv-done");
        }

        info.append(
            title,
            el("small", "One-time task")
        );

        const confirmation = el("div");

        confirmation.hidden = true;

        confirmation.append(
            el("p", "Remove this task permanently?"),
            button("Remove", () => mutate(
                () => request(
                    `${TODO}/${item.id}`,
                    "DELETE"
                ),
                "Task removed."
            )),
            button("Cancel", () => {
                confirmation.hidden = true;
            })
        );

        info.append(
            button("Remove task", () => {
                confirmation.hidden = false;
            }, "tv-text-button"),
            confirmation
        );

        row.append(check, info);

        return row;
    }

    function templateRow(item) {

        const row = el("article", "", "tv-row");

        const info = el("div", "", "tv-detail");

        let schedule = item.frequency;

        if (item.frequency === "weekly") {

            schedule = `Every ${days[item.weekday]}`;

        } else if (item.frequency === "monthly") {

            schedule = `Monthly · Day ${item.month_day}`;

        } else if (item.frequency === "quarterly") {

            schedule =
                `Quarterly · Month ${item.quarter_month}, ` +
                `day ${item.month_day}`;
        }

        const details = [
            schedule,
            `${item.estimated_minutes} min`,
            item.assigned_to
        ];

        if (item.maintenance_check) {
            details.push("Inspection only");
        }

        if (item.reminder_time) {
            details.push(`Reminder ${item.reminder_time}`);
        }

        if (!item.enabled) {
            details.push("Disabled");
        }

        info.append(
            el("strong", item.title),
            el("small", details.join(" · "))
        );

        info.appendChild(button(
            "Edit routine",
            () => openRoutineEditor(item),
            "tv-text-button"
        ));

        row.appendChild(info);

        return row;
    }

    function historyRow(item) {

        const row = el("article", "", "tv-row");

        const info = el("div", "", "tv-detail");

        info.append(
            el("strong", item.title),
            el("small",
                `${item.due_date} · ${item.status}`
            )
        );

        if (item.completed_at) {

            const when = new Date(item.completed_at);

            info.appendChild(el("small",
                `Completed ${when.toLocaleString(
                    "en-US",
                    {timeZone: "America/New_York"}
                )}` +
                (item.completed_by
                    ? ` by ${item.completed_by}`
                    : "")
            ));
        }

        row.appendChild(info);

        return row;
    }

    function render() {

        updateProgress();

        const content = find("#tv-content");

        content.replaceChildren();

        find("#tv-add").hidden = view !== "today";

        find("#tv-member").hidden = view !== "today";

        find("#tv-new-routine").hidden = view !== "routine";

        page.querySelectorAll("[data-tv-view]")
            .forEach(control => {

                const active =
                    control.dataset.tvView === view;

                control.classList.toggle("active", active);

                control.setAttribute(
                    "aria-pressed",
                    String(active)
                );
            });

        if (view === "today") {

            section(
                content, "Overdue chores",
                chores.filter(item => item.overdue),
                choreRow
            );

            section(
                content, "Today's chores",
                chores.filter(item =>
                    !item.overdue &&
                    item.status === "pending"
                ),
                choreRow
            );

            section(
                content, "One-time tasks",
                todos.filter(item => !item.completed),
                todoRow
            );

            section(
                content, "Upcoming rescheduled chores",
                rescheduled,
                rescheduledRow
            );

            section(
                content, "Completed chores",
                chores.filter(item =>
                    item.status === "completed"
                ),
                choreRow
            );

            section(
                content, "Completed tasks",
                todos.filter(item => item.completed),
                todoRow
            );

            section(
                content, "Skipped today",
                chores.filter(item =>
                    item.status === "skipped"
                ),
                choreRow
            );

        } else if (view === "routine") {

            const today = currentWeekday();

            if (lastRoutineDay !== today) {

                if (lastRoutineDay !== null) {
                    expandedRoutines.delete(
                        days[lastRoutineDay]
                    );
                }

                expandedRoutines.add(days[today]);

                lastRoutineDay = today;
            }

            const toolbar = el(
                "div", "", "tv-routine-toolbar"
            );

            toolbar.append(
                el("small",
                    `${templates.length} recurring routines`
                ),

                button("Expand all", () => {

                    content.querySelectorAll(
                        ".tv-routine-group"
                    ).forEach(group => {

                        expandedRoutines.add(
                            group.dataset.routineKey
                        );

                        group.open = true;
                    });

                }, "tv-text-button"),

                button("Collapse all", () => {

                    expandedRoutines.clear();

                    content.querySelectorAll(
                        ".tv-routine-group"
                    ).forEach(group => {
                        group.open = false;
                    });

                }, "tv-text-button")
            );

            content.appendChild(toolbar);

            section(
                content, "Every day",
                templates.filter(item =>
                    item.frequency === "daily"
                ),
                templateRow
            );

            for (let offset = 0; offset < 7; offset++) {

                const weekday = (today + offset) % 7;

                const day = days[weekday];

                const label = offset === 0
                    ? `${day} — Today`
                    : offset === 1
                        ? `${day} — Tomorrow`
                        : day;

                section(
                    content,
                    label,
                    templates.filter(item =>
                        item.frequency === "weekly" &&
                        item.weekday === weekday
                    ),
                    templateRow,
                    day
                );
            }

            section(
                content, "Monthly",
                templates.filter(item =>
                    item.frequency === "monthly"
                ),
                templateRow
            );

            section(
                content, "Quarterly",
                templates.filter(item =>
                    item.frequency === "quarterly"
                ),
                templateRow
            );

        } else {

            section(
                content, "Recent chore history",
                history,
                historyRow
            );
        }

        if (!content.children.length) {

            content.appendChild(el(
                "p", "Nothing to display.", "muted"
            ));
        }
    }

    async function load(internal = false) {

        if (
            loading ||
            ((busy || editingRoutine || editingOccurrence !== null) && !internal)
        ) return false;

        loading = true;

        try {

            const result = await Promise.all([
                request(`${API}/today`),
                request(TODO),
                request(`${API}/rescheduled`),
                view === "routine"
                    ? request(`${API}/templates`)
                    : Promise.resolve(templates),
                view === "history"
                    ? request(`${API}/history`)
                    : Promise.resolve(history)
            ]);

            if (!result.every(Array.isArray)) {

                throw new Error("Invalid task response.");
            }

            [chores, todos, rescheduled, templates, history] = result;

            editingOccurrence = null;

            render();

            return true;

        } catch (error) {

            status(
                `Unable to synchronize tasks: ${error.message}`,
                true
            );

            return false;

        } finally {

            loading = false;
        }
    }

    find("#tv-add").onsubmit = async event => {

        event.preventDefault();

        const input = find("#tv-title");

        const title = input.value.trim();

        if (!title || busy || loading) return;

        await mutate(
            async () => {

                await request(TODO, "POST", {title});

                input.value = "";
            },
            "Task added."
        );
    };

    page.querySelectorAll("[data-tv-view]")
        .forEach(control => {

            control.onclick = async () => {

                if (busy || loading) return;

                if (editingRoutine || editingOccurrence !== null) {

                    status(
                        "Save or cancel your open editor first.",
                        true
                    );

                    return;
                }

                view = control.dataset.tvView;

                status("");

                render();

                await load();
            };
        });

    find("#tv-completed-by").value = householdMember;

    find("#tv-completed-by").onchange = () => {

        householdMember = find("#tv-completed-by").value;

        try {

            localStorage.setItem(
                "moore-v2-household-member",
                householdMember
            );

        } catch {}
    };

    find("#tv-new-routine").onclick =
        () => openRoutineEditor();

    find("#tv-refresh").onclick = () => load();

    document.querySelector(
        '#app-navigation [data-tab="tasks"]'
    )?.addEventListener("click", () => load());

    document.addEventListener(
        "visibilitychange",
        () => {

            if (!document.hidden && !page.hidden) {
                load();
            }
        }
    );

    setInterval(() => {

        if (
            !document.hidden &&
            !page.hidden &&
            !page.contains(document.activeElement)
        ) {

            load();
        }

    }, 15000);

    window.familyTasksV2 = {
        refresh: () => load()
    };

    if (!page.hidden) load();

})();
