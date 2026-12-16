(() => {

    const page = document.querySelector(
        '[data-page="notifications"]'
    );

    if (!page) return;

    const categories = [
        ["milestones", "Birthdays & anniversaries"],
        ["calendar", "Calendar & appointments"],
        ["waste", "Trash & recycling"],
        ["chores", "Household chores"],
        ["daily_briefing", "Daily household briefing"],
        ["dinner", "Dinner reminders"]
    ];

    page.innerHTML = `
        <h1>Notifications</h1>

        <p class="muted">
            Personalize reminders on this device.
        </p>

        <section class="nv-panel">
            <strong id="nv-device">Checking device...</strong>
            <p id="nv-status" role="status"></p>

            <label>Device name
                <input id="nv-name"
                       maxlength="80"
                       placeholder="My phone">
            </label>

            <button id="nv-enable">Enable notifications</button>
            <button id="nv-test" disabled>
                Send test notification
            </button>
            <button id="nv-disable" disabled>
                Disable notifications
            </button>
        </section>

        <form id="nv-form" class="nv-panel" hidden>
            <h2>Notification preferences</h2>

            <div id="nv-categories"></div>

            <label id="nv-briefing-time">
                Daily briefing time
                <input name="briefing_time" type="time" required>
            </label>

            <label id="nv-dinner-time">
                Dinner reminder time
                <input name="dinner_time" type="time" required>
            </label>

            <h2>Quiet hours</h2>

            <label class="nv-switch">
                Silence automatic reminders
                <input name="quiet_enabled" type="checkbox">
            </label>

            <div id="nv-quiet-times">
                <label>From
                    <input name="quiet_start" type="time" required>
                </label>

                <label>Until
                    <input name="quiet_end" type="time" required>
                </label>
            </div>

            <p class="muted">
                All reminder times use Eastern Time.
                Manual test notifications bypass quiet hours.
            </p>

            <button type="submit">Save preferences</button>
        </form>
    `;

    const find = selector => page.querySelector(selector);
    const form = find("#nv-form");
    const fields = form.elements;

    let registration = null;
    let subscription = null;
    let busy = false;
    let dirty = false;

    for (const [key, title] of categories) {

        const label = document.createElement("label");

        label.className = "nv-switch";

        const text = document.createElement("span");

        text.textContent = title;

        const check = document.createElement("input");

        check.type = "checkbox";
        check.name = key;

        label.append(text, check);

        find("#nv-categories").appendChild(label);
    }

    function report(message) {

        find("#nv-status").textContent = message;
    }

    function showTimes() {

        find("#nv-briefing-time").hidden =
            !fields.daily_briefing.checked;

        find("#nv-dinner-time").hidden =
            !fields.dinner.checked;

        find("#nv-quiet-times").hidden =
            !fields.quiet_enabled.checked;
    }

    function updateButtons() {

        find("#nv-enable").disabled =
            busy || !registration;

        find("#nv-test").disabled =
            busy || !subscription;

        find("#nv-disable").disabled =
            busy || !subscription;

        form.querySelectorAll("input, button")
            .forEach(control => {
                control.disabled = busy;
            });
    }

    async function api(route, data) {

        const response = await fetch(
            `/api/notifications/${route}`,
            {
                method: "POST",
                cache: "no-store",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(data)
            }
        );

        const result = await response.json()
            .catch(() => ({}));

        if (!response.ok) {

            throw new Error(
                result.error || `HTTP ${response.status}`
            );
        }

        return result;
    }

    function subscriptionData() {

        if (!subscription) {
            throw new Error("Enable notifications first.");
        }

        return subscription.toJSON();
    }

    function decodeKey(key) {

        const base64 = (
            key + "=".repeat((4 - key.length % 4) % 4)
        ).replace(/-/g, "+").replace(/_/g, "/");

        return Uint8Array.from(
            atob(base64),
            character => character.charCodeAt(0)
        );
    }

    async function loadPreferences() {

        const result = await api(
            "preferences",
            {subscription: subscriptionData()}
        );

        find("#nv-device").textContent =
            result.device_name;

        find("#nv-name").value =
            result.device_name;

        for (const [key, value] of Object.entries(
            result.preferences
        )) {

            const field = fields[key];

            if (!field) continue;

            if (field.type === "checkbox") {

                field.checked = Boolean(value);

            } else {

                field.value = value;
            }
        }

        dirty = false;
        form.hidden = false;

        showTimes();

        report("Notifications enabled.");
    }

    async function initialize() {

        if (busy || dirty) return;

        busy = true;

        updateButtons();

        try {

            if (
                !window.isSecureContext ||
                !("serviceWorker" in navigator) ||
                !("PushManager" in window) ||
                !("Notification" in window)
            ) {

                throw new Error(
                    "Open the secure HTTPS Hub. On iPhone, " +
                    "use the installed Home Screen app."
                );
            }

            registration =
                await navigator.serviceWorker.register(
                    "/service-worker.js",
                    {scope: "/"}
                );

            registration =
                await navigator.serviceWorker.ready;

            subscription =
                await registration.pushManager.getSubscription();

            if (subscription) {

                await loadPreferences();

            } else {

                form.hidden = true;

                find("#nv-device").textContent =
                    "Notifications not enabled";

                report("Enable notifications on this device.");
            }

        } catch (error) {

            form.hidden = true;
            report(error.message);

        } finally {

            busy = false;

            updateButtons();
        }
    }

    async function perform(action) {

        if (busy) return;

        busy = true;

        updateButtons();

        try {

            await action();

        } catch (error) {

            report(error.message);

        } finally {

            busy = false;

            updateButtons();
        }
    }

    find("#nv-enable").onclick = () => perform(
        async () => {

            const permission =
                await Notification.requestPermission();

            if (permission !== "granted") {

                throw new Error(
                    "Notification permission was not granted."
                );
            }

            if (!subscription) {

                const response = await fetch(
                    "/api/notifications/public-key",
                    {cache: "no-store"}
                );

                if (!response.ok) {

                    throw new Error(
                        "Notification configuration unavailable."
                    );
                }

                const config = await response.json();

                subscription =
                    await registration.pushManager.subscribe({
                        userVisibleOnly: true,
                        applicationServerKey:
                            decodeKey(config.publicKey)
                    });
            }

            await api("subscribe", {
                subscription: subscriptionData(),
                device_name:
                    find("#nv-name").value.trim()
                    || "Family device"
            });

            await loadPreferences();
        }
    );

    find("#nv-test").onclick = () => perform(
        async () => {

            await api("test", {
                subscription: subscriptionData()
            });

            report(
                "Test notification accepted by the push service."
            );
        }
    );

    find("#nv-disable").onclick = () => {

        if (!confirm(
            "Disable notifications on this device?"
        )) return;

        perform(async () => {

            await api("unsubscribe", {
                subscription: subscriptionData()
            });

            await subscription.unsubscribe();

            subscription = null;
            dirty = false;
            form.hidden = true;

            find("#nv-device").textContent =
                "Notifications disabled";

            report("Notifications disabled.");
        });
    };

    form.onchange = () => {

        dirty = true;

        showTimes();

        report("Unsaved notification preferences.");
    };

    form.onsubmit = event => {

        event.preventDefault();

        const preferences = {};

        for (const [key] of categories) {

            preferences[key] = fields[key].checked;
        }

        preferences.quiet_enabled =
            fields.quiet_enabled.checked;

        for (const key of [
            "quiet_start",
            "quiet_end",
            "briefing_time",
            "dinner_time"
        ]) {

            preferences[key] = fields[key].value;
        }

        perform(async () => {

            await api("save-preferences", {
                subscription: subscriptionData(),
                preferences
            });

            await loadPreferences();

            report("Notification preferences saved.");
        });
    };

    document.getElementById("notification-button")
        ?.addEventListener("click", initialize);

    if (!page.hidden) initialize();

})();
