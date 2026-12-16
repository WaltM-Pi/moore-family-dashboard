(() => {

    const page = document.querySelector('[data-page="eva"]');

    if (!page) return;

    page.innerHTML = `
        <div class="ev-heading">
            <div class="ev-avatar">✦</div>
            <div>
                <h1>EVA</h1>
                <p class="muted">Everyday Virtual Assistant</p>
            </div>
        </div>

        <div class="ev-toolbar">
            <span class="muted">Local + Cloud Intelligence</span>
            <button id="ev-clear" type="button">New chat</button>
        </div>

        <div class="ev-quick" id="ev-quick"></div>

        <div id="ev-messages"
             role="log"
             aria-live="polite"></div>

        <form id="ev-form">
            <textarea id="ev-input"
                      rows="2"
                      maxlength="1000"
                      placeholder="Ask EVA anything..."
                      aria-label="Message EVA"
                      required></textarea>

            <button id="ev-send" type="submit">Send</button>
        </form>

        <p class="ev-footer">
            Cloud intelligence may incur API charges.
            Changes require your approval.
        </p>
    `;

    const find = selector => page.querySelector(selector);

    const messages = find("#ev-messages");
    const input = find("#ev-input");
    const send = find("#ev-send");

    let conversation = [];
    let busy = false;
    let pendingApproval = false;

    function el(tag, text = "", className = "") {

        const node = document.createElement(tag);

        node.textContent = text;
        node.className = className;

        return node;
    }

    function button(text, handler, className = "") {

        const node = el("button", text, className);

        node.type = "button";
        node.onclick = handler;

        return node;
    }

    function scrollConversation() {

        const content =
            document.getElementById("app-content");

        if (!page.hidden && content) {

            content.scrollTop = content.scrollHeight;
        }
    }

    function addMessage(role, text, source = "") {

        const bubble = el(
            "article", "",
            `ev-message ev-${role}`
        );

        const label = el(
            "small",
            role === "user"
                ? "You"
                : source
                    ? `EVA · ${source}`
                    : "EVA",
            "ev-label"
        );

        const body = el(
            "div", text, "ev-message-body"
        );

        bubble.append(label, body);
        messages.appendChild(bubble);

        scrollConversation();

        return bubble;
    }

    function remember(role, content) {

        conversation.push({
            role,
            content: String(content).slice(0, 3000)
        });

        conversation = conversation.slice(-10);
    }

    function updateControls() {

        send.disabled = busy || pendingApproval;

        send.textContent = busy ? "Wait..." : "Send";

        input.disabled = busy || pendingApproval;

        find("#ev-clear").disabled =
            busy || pendingApproval;

        find("#ev-quick").querySelectorAll("button")
            .forEach(node => {

                node.disabled = busy || pendingApproval;
            });
    }

    async function api(route, payload) {

        const controller = new AbortController();

        const timeout = setTimeout(
            () => controller.abort(),
            route === "/api/atlas/chat" ? 480000 : 45000
        );

        try {

            const response = await fetch(
                route,
                {
                    method: "POST",
                    cache: "no-store",
                    signal: controller.signal,
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(payload)
                }
            );

            const result = await response.json();

            if (!response.ok) {

                const error = new Error(
                    result.error || `HTTP ${response.status}`
                );

                error.status = response.status;

                throw error;
            }

            return result;

        } finally {

            clearTimeout(timeout);
        }
    }

    function describeAction(action) {

        const p = action.payload;

        if (action.kind === "grocery") {

            return `${p.quantity} ${p.unit} · Grocery`;
        }

        if (action.kind === "event") {

            return `${p.date} · ${p.time || "All day"} · Calendar`;
        }

        if (action.kind === "todo") {

            return "One-time household task";
        }

        if (
            action.kind === "recipe_schedule" ||
            action.kind === "generated_meal"
        ) {

            return `${p.meal_date} · ${p.servings} servings · ` +
                (p.generate_groceries
                    ? "Dinner + groceries"
                    : "Dinner only");
        }

        if (action.kind === "memory_save") {
            return "Save household memory";
        }

        if (action.kind === "memory_forget") {
            return "Remove household memory";
        }

        throw new Error("Unsupported action");
    }

    function showApproval(bubble, actions, proposalToken) {

        pendingApproval = true;

        const panel = el(
            "section", "", "ev-approval"
        );

        panel.appendChild(
            el("h3", "Proposed changes")
        );

        const checks = [];

        for (const action of actions) {

            const row = el(
                "label", "", "ev-action-row"
            );

            const check =
                document.createElement("input");

            check.type = "checkbox";
            check.checked = true;

            const info = el(
                "div", "", "ev-action-detail"
            );

            info.append(
                el("strong", action.payload.title),
                el("small", describeAction(action))
            );

            row.append(check, info);
            panel.appendChild(row);

            if (
                action.kind === "generated_meal" &&
                action.payload.recipe
            ) {

                const recipe = action.payload.recipe;

                const details = el(
                    "details", "", "ev-recipe-preview"
                );

                details.append(
                    el("summary", "Review full recipe"),
                    el(
                        "p",
                        `${recipe.servings} servings · ` +
                        `${recipe.prep_time + recipe.cook_time} minutes`
                    ),
                    el("h4", "Ingredients")
                );

                for (const ingredient of recipe.ingredients) {

                    details.appendChild(
                        el(
                            "p",
                            `${ingredient.name} — ${ingredient.quantity}`
                        )
                    );
                }

                details.appendChild(
                    el("h4", "Cooking instructions")
                );

                const steps = el("ol");

                for (const step of recipe.steps) {

                    steps.appendChild(
                        el("li", step)
                    );
                }

                details.appendChild(steps);

                if (recipe.notes) {

                    details.append(
                        el("h4", "Recipe notes"),
                        el("p", recipe.notes)
                    );
                }

                panel.appendChild(details);
            }


            checks.push(check);
        }

        const feedback = el(
            "p",
            "Nothing is saved until you approve.",
            "muted"
        );

        feedback.setAttribute("role", "status");

        let executionId = null;
        let approvedActions = null;

        function finish(message) {

            pendingApproval = false;

            panel.replaceChildren(
                el("p", message)
            );

            remember("assistant", message);

            window.evaVoiceV2?.speak(message);


            updateControls();

            scrollConversation();
        }

        const approve = button(
            "Approve changes",
            async () => {

                if (busy) return;

                if (!approvedActions) {

                    approvedActions = actions.filter(
                        (_, i) => checks[i].checked
                    );

                    if (!approvedActions.length) {

                        approvedActions = null;
                        return;
                    }

                    if (!globalThis.crypto?.randomUUID) {

                        feedback.textContent =
                            "Secure HTTPS access is required " +
                            "to approve actions.";

                        approvedActions = null;
                        return;
                    }

                    executionId = crypto.randomUUID();
                }

                busy = true;

                checks.forEach(check => {
                    check.disabled = true;
                });

                approve.disabled = true;
                cancel.disabled = true;

                updateControls();

                feedback.textContent =
                    "Saving approved changes...";

                try {

                    const result = await api(
                        "/api/atlas/execute",
                        {
                            execution_id: executionId,
                            confirmed: true,
                            proposal_token: proposalToken,
                            actions: approvedActions
                        }
                    );

                    if (
                        result.success !== true ||
                        result.saved_count !== approvedActions.length
                    ) {

                        throw new Error(
                            "Unable to verify execution result"
                        );
                    }

                    const titles = result.results
                        .map(item => {
                            if (item.kind === "memory_save") {
                                return `• Remembered: ${item.title}`;
                            }

                            if (item.kind === "memory_forget") {
                                return `• Removed memory: ${item.title}`;
                            }

                            return `• ${item.title}`;
                        })
                        .join("\n");

                    window.evaMemoryV2?.refresh();

                    if (result.results.some(
                        item =>
                            item.kind === "recipe_schedule" ||
                            item.kind === "generated_meal"
                    )) {

                        try {

                            await window.familyMealsV2?.refresh();

                        } catch {

                            console.warn(
                                "Meal planner refresh failed."
                            );
                        }
                    }


                    finish(
                        `${result.saved_count} approved changes completed.\n`
                        + titles
                    );

                } catch (error) {

                    feedback.textContent =
                        error.status === 400 ||
                        error.status === 403
                            ? `Request rejected: ${error.message}`
                            : "Unable to confirm the result. " +
                              "Retry this same approval to avoid duplicates.";

                    if ([400, 403].includes(error.status)) {

                        approvedActions = null;
                        approve.disabled = true;
                        cancel.disabled = false;
                        return;
                    }

                    approve.textContent = "Retry approval";

                    approve.disabled = false;

                    // Keep the selection and execution ID
                    // unchanged during a retry.

                } finally {

                    busy = false;
                    updateControls();
                }
            },
            "ev-primary"
        );

        const cancel = button(
            "Cancel",
            () => {

                if (busy || approvedActions) return;

                finish("Proposed changes cancelled.");
            },
            "ev-secondary"
        );

        function updateSelection() {

            const count = checks.filter(
                check => check.checked
            ).length;

            approve.textContent =
                `Approve ${count} change${count === 1 ? "" : "s"}`;

            approve.disabled = count === 0;
        }

        checks.forEach(check => {

            check.onchange = updateSelection;
        });

        panel.append(
            approve,
            cancel,
            feedback
        );

        bubble.appendChild(panel);

        updateSelection();
        updateControls();
        scrollConversation();
    }

    async function ask(message) {

        message = message.trim();

        if (
            !message ||
            busy ||
            pendingApproval
        ) return;

        busy = true;

        updateControls();

        window.evaVoiceV2?.stopSpeaking();

        addMessage("user", message);

        input.value = "";

        const thinking = addMessage(
            "assistant", "Thinking..."
        );

        try {

            const result = await api(
                "/api/atlas/chat",
                {
                    message,
                    history: conversation
                }
            );

            if (typeof result.reply !== "string") {

                throw new Error(
                    "Invalid assistant response"
                );
            }

            thinking.remove();

            const reply = result.reply.replace(
                /\n\nThese changes have not been saved\. Multiple-action approval requires the upgraded EVA interface\.$/,
                ""
            );

            const bubble = addMessage(
                "assistant",
                reply,
                result.ai_requests > 0
                    ? "Cloud AI"
                    : "Local"
            );

            remember("user", message);
            remember("assistant", reply);

            window.evaVoiceV2?.addPlayback(
                bubble, reply
            );

            window.evaVoiceV2?.speak(reply);


            const actions = Array.isArray(result.actions)
                ? result.actions
                : result.action
                    ? [result.action]
                    : [];

            if (actions.length) {

                if (typeof result.proposal_token !== "string") {

                    throw new Error("Missing action authorization");
                }

                showApproval(
                    bubble,
                    actions,
                    result.proposal_token
                );
            }

        } catch (error) {

            thinking.remove();

            addMessage(
                "assistant",
                "I couldn't complete that request. "
                + "Please check your connection and try again."
            );

        } finally {

            busy = false;
            updateControls();
        }
    }

    const questions = [
        ["Daily briefing", "Give me a daily briefing"],
        ["Tonight's dinner", "What's for dinner tonight?"],
        ["Household chores", "What chores do we have today?"],
        ["Groceries", "Show my grocery list"],
        ["Calendar", "What's on my calendar today?"]
    ];

    for (const [label, question] of questions) {

        find("#ev-quick").appendChild(
            button(label, () => ask(question))
        );
    }

    find("#ev-form").onsubmit = event => {

        event.preventDefault();

        ask(input.value);
    };

    function welcome() {

        addMessage(
            "assistant",
            "Hey! I'm EVA, your household assistant. "
            + "Ask me about your plans, meals, groceries, "
            + "chores or anything you need help organizing."
        );
    }

    find("#ev-clear").onclick = () => {

        if (busy || pendingApproval) return;

        window.evaVoiceV2?.stopSpeaking();

        conversation = [];
        messages.replaceChildren();
        input.value = "";

        welcome();
    };

    welcome();

    updateControls();

})();
