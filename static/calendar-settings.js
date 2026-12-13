(function () {

    const todayButton = document.getElementById(
        "today-button"
    );

    if (!todayButton) return;

    const button = document.createElement("button");

    button.type = "button";
    button.className = "calendar-settings-button";
    button.textContent = "⚙";
    button.title = "Calendar Settings";

    button.setAttribute(
        "aria-label", "Calendar Settings"
    );

    const toolbar = document.querySelector(
        ".calendar-navigation"
    );

    if (toolbar) {
        toolbar.append(todayButton, button);
    } else {
        todayButton.after(button);
    }

    const dialog = document.createElement("dialog");

    dialog.className = "calendar-settings-dialog";

    dialog.innerHTML = `
        <form class="calendar-settings-form">

            <h2>Calendar Settings</h2>

            <p>Choose which holidays appear on your calendar.</p>

            <label class="calendar-setting-option">
                <input type="checkbox" id="show-federal">
                <span>
                    <strong>Federal Holidays</strong>
                    <small>Christmas, Thanksgiving, Independence Day and others.</small>
                </span>
            </label>

            <label class="calendar-setting-option">
                <input type="checkbox" id="show-observances">
                <span>
                    <strong>Seasonal & Cultural Observances</strong>
                    <small>Halloween, Valentine's Day, Mother's Day and others.</small>
                </span>
            </label>

            <p class="calendar-settings-note">
                Your personal events will always remain visible.
            </p>

            <p class="calendar-settings-error" role="alert"></p>

            <div class="calendar-settings-actions">
                <button type="button" class="settings-cancel">
                    Cancel
                </button>

                <button type="submit" class="settings-save">
                    Save Settings
                </button>
            </div>

        </form>
    `;

    document.body.appendChild(dialog);

    const form = dialog.querySelector("form");
    const federal = dialog.querySelector("#show-federal");

    const observances = dialog.querySelector(
        "#show-observances"
    );

    const save = dialog.querySelector(".settings-save");
    const cancel = dialog.querySelector(".settings-cancel");

    const error = dialog.querySelector(
        ".calendar-settings-error"
    );

    let busy = false;
    let loaded = false;

    function updateControls() {

        federal.disabled = busy || !loaded;
        observances.disabled = busy || !loaded;

        save.disabled = busy || !loaded;
        cancel.disabled = busy;
    }

    button.addEventListener("click", async () => {

        if (dialog.open) return;

        loaded = false;
        busy = true;
        error.textContent = "";

        updateControls();
        dialog.showModal();

        try {

            const response = await fetch(
                "/api/calendar/settings",
                { cache: "no-store" }
            );

            if (!response.ok) {
                throw new Error(
                    "Unable to load calendar settings."
                );
            }

            const settings = await response.json();

            federal.checked = settings.show_federal;
            observances.checked = settings.show_observances;

            loaded = true;

        } catch (failure) {

            error.textContent = failure.message;

        } finally {

            busy = false;
            updateControls();
        }
    });

    form.addEventListener("submit", async event => {

        event.preventDefault();

        if (busy || !loaded) return;

        busy = true;
        error.textContent = "";
        updateControls();

        try {

            const response = await fetch(
                "/api/calendar/settings",
                {
                    method: "PATCH",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        show_federal: federal.checked,
                        show_observances: observances.checked
                    })
                }
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.error || "Unable to save settings."
                );
            }

            dialog.close();

            await loadEvents();

        } catch (failure) {

            error.textContent = failure.message;

        } finally {

            busy = false;
            updateControls();
        }
    });

    cancel.addEventListener("click", () => {
        dialog.close();
    });

    dialog.addEventListener("cancel", event => {
        if (busy) event.preventDefault();
    });

})();
