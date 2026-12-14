// ========================================
// MOORE FAMILY HUB - ATLAS ASSISTANT
// ========================================

(() => {

    const launcher = document.createElement("button");

    launcher.type = "button";
    launcher.id = "atlas-launcher";
    launcher.textContent = "✦ Atlas";
    launcher.setAttribute("aria-label", "Open Atlas assistant");

    const panel = document.createElement("dialog");

    panel.id = "atlas-panel";
    panel.setAttribute("aria-labelledby", "atlas-title");

    panel.innerHTML = `
        <div class="atlas-header">

            <div class="atlas-avatar">✦</div>

            <div class="atlas-heading">
                <h2 id="atlas-title">Atlas</h2>
                <p>Moore Family Hub Assistant</p>
            </div>

            <button type="button"
                    id="atlas-close"
                    aria-label="Close Atlas">×</button>

        </div>

        <div class="atlas-mode">
            <span class="atlas-status-dot"></span>
            Hybrid intelligence · Local + AI
        </div>

        <div id="atlas-messages"
             role="log"
             aria-live="polite"
             aria-label="Conversation"></div>

        <div class="atlas-quick-actions">

            <button type="button"
                    data-question="What's for dinner tonight?">
                Tonight's dinner
            </button>

            <button type="button"
                    data-question="What's on my grocery list?">
                Groceries
            </button>

            <button type="button"
                    data-question="What's on my calendar today?">
                Today's events
            </button>

            <button type="button"
                    data-question="Show my tasks">
                My tasks
            </button>

        </div>

        <form id="atlas-form">

            <input id="atlas-input"
                   type="text"
                   maxlength="1000"
                   autocomplete="off"
                   aria-label="Message Atlas"
                   placeholder="Ask Atlas anything..."
                   required>

            <button id="atlas-send" type="submit">
                Send
            </button>

        </form>

        <div class="atlas-footer">
            Cloud AI may incur API charges
        </div>
    `;

    document.body.appendChild(panel);

    document.querySelector(".header")
        .appendChild(launcher);

    const messages = panel.querySelector("#atlas-messages");

    const input = panel.querySelector("#atlas-input");

    const form = panel.querySelector("#atlas-form");

    const send = panel.querySelector("#atlas-send");

    const quickButtons = panel.querySelectorAll(
        "[data-question]"
    );

    let conversation = [];
    let busy = false;
    let activeRequest = null;
    let requestVersion = 0;

    function addMessage(role, message) {

        const bubble = document.createElement("div");

        bubble.className = `atlas-message atlas-${role}`;

        const label = document.createElement("span");

        label.className = "atlas-message-label";

        label.textContent =
            role === "user" ? "You" : "Atlas";

        const content = document.createElement("div");

        content.textContent = message;

        bubble.append(label, content);

        messages.appendChild(bubble);

        while (messages.children.length > 60) {
            messages.firstElementChild.remove();
        }

        messages.scrollTop = messages.scrollHeight;

        return bubble;
    }

    function setBusy(value) {

        busy = value;

        send.disabled = value;

        send.textContent = value ? "Wait..." : "Send";

        quickButtons.forEach(button => {
            button.disabled = value;
        });
    }


    async function executeAction(action, version) {

        const routes = new Map([
            ["grocery", "/api/lists/grocery"],
            ["todo", "/api/lists/todo"],
            ["event", "/api/events"]
        ]);

        const route = routes.get(action.kind);

        if (
            !route ||
            typeof action.description !== "string" ||
            !action.payload
        ) {
            throw new Error("Invalid action");
        }

        const accepted = await familyConfirm(
            action.description,
            {
                title: "Atlas - Confirm Action",
                confirmText: "Yes, add it",
                type: "info"
            }
        );

        if (version !== requestVersion || !panel.open) {
            return;
        }

        if (!accepted) {
            addMessage("assistant", "Action cancelled.");
            return;
        }

        const response = await fetch(route, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(action.payload)
        });

        const result = await response.json();

        if (!response.ok) {

            addMessage(
                "assistant",
                result.error || "The action was not saved."
            );

            return;
        }

        addMessage(
            "assistant",
            action.payload.title + " was saved successfully."
        );

        try {

            if (
                action.kind === "grocery" ||
                action.kind === "todo"
            ) {
                if (typeof loadList === "function") {
                    await loadList(action.kind);
                }
            }

        } catch (error) {

            console.warn("Atlas display refresh failed.");
        }

        if (action.kind === "event") {

            addMessage(
                "assistant",
                "Refresh your dashboard to see the new event."
            );
        }
    }

    async function askAtlas(message) {

        message = message.trim();

        if (!message || busy || !panel.open) return;

        const version = ++requestVersion;

        const controller = new AbortController();

        activeRequest = controller;

        setBusy(true);

        addMessage("user", message);

        input.value = "";

        const pending = addMessage(
            "assistant",
            "Thinking..."
        );

        const timeout = setTimeout(
            () => controller.abort(),
            45000
        );

        try {

            const response = await fetch(
                "/api/atlas/chat",
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    cache: "no-store",

                    signal: controller.signal,

                    body: JSON.stringify({
                        message,
                        history: conversation.slice(-10)
                    })
                }
            );

            const result = await response.json();

            if (!response.ok) {

                throw new Error(
                    result.error || "Atlas is unavailable."
                );
            }

            if (typeof result.reply !== "string") {

                throw new Error("Invalid assistant response.");
            }

            if (
                version !== requestVersion ||
                !panel.open
            ) return;

            pending.remove();

            const bubble = addMessage(
                "assistant",
                result.reply
            );

            const label = bubble.querySelector(
                ".atlas-message-label"
            );

            label.textContent =
                result.ai_requests > 0
                    ? "Atlas · Cloud AI"
                    : "Atlas · Local";

            conversation.push(
                {role: "user", content: message},
                {
                    role: "assistant",
                    content: result.reply.slice(0, 3000)
                }
            );

            conversation = conversation.slice(-10);

            if (result.action) {
                await executeAction(
                    result.action,
                    version
                );
            }


        } catch (error) {

            if (
                version !== requestVersion ||
                !panel.open
            ) return;

            pending.remove();

            addMessage(
                "assistant",
                "I couldn't complete that request. "
                + "Please check your connection and try again."
            );

        } finally {

            clearTimeout(timeout);

            if (version === requestVersion) {

                activeRequest = null;

                setBusy(false);
            }
        }
    }

    launcher.addEventListener("click", () => {

        if (!panel.open) {
            panel.showModal();
        }
    });

    panel.querySelector("#atlas-close")
        .addEventListener("click", () => {
            panel.close();
        });

    panel.addEventListener("close", () => {

        requestVersion++;

        activeRequest?.abort();

        activeRequest = null;

        conversation = [];
        messages.replaceChildren();

        input.value = "";

        setBusy(false);

        addMessage(
            "assistant",
            "Hi! I'm Atlas, your family assistant. "
            + "Ask me about dinner, groceries, "
            + "your calendar or outstanding tasks."
        );
    });

    form.addEventListener("submit", event => {

        event.preventDefault();

        askAtlas(input.value);
    });

    quickButtons.forEach(button => {

        button.addEventListener("click", () => {

            askAtlas(button.dataset.question);
        });
    });

    addMessage(
        "assistant",
        "Hi! I'm Atlas, your family assistant. "
        + "Ask me about dinner, groceries, "
        + "your calendar or outstanding tasks."
    );

    console.log("Atlas assistant ready.");

})();
