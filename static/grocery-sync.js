// ========================================
// MOORE FAMILY HUB - LIVE GROCERY SYNC
// ========================================

(() => {

    const panel = document.getElementById("grocery-panel");
    const list = document.getElementById("grocery-items");

    if (!panel || !list) return;

    const POLL_INTERVAL = 5000;
    const REQUEST_TIMEOUT = 8000;

    let syncing = false;
    let lastSnapshot = null;
    let lastSuccess = null;
    let failures = 0;
    let revision = 0;
    let lastInteraction = 0;

    // CONNECTION STATUS

    const status = document.createElement("div");

    status.className = "grocery-sync-status";
    status.setAttribute("role", "status");

    status.innerHTML = `
        <span class="grocery-sync-dot"></span>
        <div>
            <strong class="grocery-sync-label">
                Connecting...
            </strong>
            <small class="grocery-sync-detail"></small>
        </div>
    `;

    panel.querySelector(".panel-header").after(status);

    function setStatus(state, message) {

        status.dataset.state = state;

        status.querySelector(
            ".grocery-sync-label"
        ).textContent = message;

        status.querySelector(
            ".grocery-sync-detail"
        ).textContent = lastSuccess
            ? "Last checked: " +
                lastSuccess.toLocaleTimeString()
            : "Waiting for server";
    }

    function snapshot(items) {
        return JSON.stringify(items);
    }

    // INTERACTION SAFEGUARDS

    function busy() {

        if (!panel.open || document.hidden) {
            return true;
        }

        if (
            typeof dashboardRefreshing !== "undefined" &&
            dashboardRefreshing
        ) {
            return true;
        }

        if (
            document.querySelector(
                "dialog[open]:not(#grocery-panel)"
            )
        ) {
            return true;
        }

        if (
            document.querySelector(".keyboard-open")
        ) {
            return true;
        }

        if (
            panel.querySelector(
                ".list-form :disabled, " +
                ".list-item :disabled, " +
                ".grocery-cleanup-confirmation:not([hidden])"
            )
        ) {
            return true;
        }

        const active = document.activeElement;

        if (
            active &&
            panel.contains(active) &&
            active.matches(
                "input:not([type=checkbox]), select, textarea"
            )
        ) {
            return true;
        }

        return Date.now() - lastInteraction < 1500;
    }

    for (const event of [
        "pointerdown",
        "keydown",
        "input",
        "change",
        "submit"
    ]) {

        panel.addEventListener(event, () => {
            lastInteraction = Date.now();
            revision++;
        }, true);
    }

    // RECORD SUCCESSFUL EXISTING LIST LOADS

    window.recordGrocerySnapshot = function(items) {

        revision++;

        lastSnapshot = snapshot(items);
        lastSuccess = new Date();
        failures = 0;

        setStatus("synced", "Synced");
    };

    window.reportGroceryLoadFailure = function() {

        revision++;

        failures++;

        setStatus(
            "offline",
            "Unable to reach server"
        );

        return lastSnapshot !== null;
    };

    // LIVE POLLING

    async function synchronizeGroceries() {

        if (syncing || busy()) return;

        syncing = true;

        const startingRevision = revision;

        const controller = new AbortController();

        const timeout = setTimeout(
            () => controller.abort(),
            REQUEST_TIMEOUT
        );

        setStatus("syncing", "Synchronizing...");

        try {

            const response = await fetch(
                "/api/lists/grocery",
                {
                    cache: "no-store",
                    signal: controller.signal
                }
            );

            if (!response.ok) {
                throw new Error("Server request failed");
            }

            const items = await response.json();

            if (!Array.isArray(items)) {
                throw new Error("Invalid grocery response");
            }

            // Discard stale responses if the user
            // interacted while the request was running.

            if (
                busy() ||
                revision !== startingRevision
            ) {
                setStatus(
                    "paused",
                    "Sync paused"
                );
                return;
            }

            const incoming = snapshot(items);

            if (incoming !== lastSnapshot) {

                const scrollPosition = panel.scrollTop;

                renderList("grocery", items);

                if (
                    typeof updateListPreview === "function"
                ) {
                    updateListPreview("grocery", items);
                }

                panel.scrollTop = scrollPosition;
            }

            window.recordGrocerySnapshot(items);

        } catch (error) {

            if (revision !== startingRevision) return;

            failures++;

            setStatus(
                failures >= 3 ? "offline" : "interrupted",
                failures >= 3
                    ? "Server offline"
                    : "Connection interrupted"
            );

            console.warn("Grocery sync:", error.message);

        } finally {

            clearTimeout(timeout);
            syncing = false;
        }
    }

    setInterval(
        synchronizeGroceries,
        POLL_INTERVAL
    );

    window.addEventListener("online", () => {

        setStatus("syncing", "Reconnecting...");

        synchronizeGroceries();
    });

    window.addEventListener("offline", () => {

        revision++;

        setStatus("offline", "Network offline");
    });

    document.addEventListener(
        "visibilitychange",
        () => {

            if (!document.hidden) {
                synchronizeGroceries();
            }
        }
    );

    console.log("Live grocery synchronization initialized.");

})();
