function renderTodoCleanup(container, items) {

    if (!items.length) return;

    const completed = items.filter(
        item => Boolean(item.completed)
    ).length;

    const footer = document.createElement("section");
    footer.className = "todo-cleanup";

    footer.innerHTML = `
        <h3>Manage Tasks</h3>

        <div class="todo-cleanup-buttons">
            <button type="button" class="todo-clear-completed">
                Clear Completed (${completed})
            </button>

            <button type="button" class="todo-clear-all">
                Clear All (${items.length})
            </button>
        </div>

        <div class="todo-cleanup-confirm" hidden>
            <p></p>

            <div class="todo-cleanup-buttons">
                <button type="button" class="todo-cancel">
                    Cancel
                </button>

                <button type="button" class="todo-confirm">
                    Confirm
                </button>
            </div>
        </div>

        <p class="todo-cleanup-error" role="alert"></p>
    `;

    const clearCompleted = footer.querySelector(
        ".todo-clear-completed"
    );

    const clearAll = footer.querySelector(".todo-clear-all");
    const confirm = footer.querySelector(".todo-cleanup-confirm");
    const confirmButton = footer.querySelector(".todo-confirm");
    const cancel = footer.querySelector(".todo-cancel");
    const error = footer.querySelector(".todo-cleanup-error");

    let mode = null;
    let saving = false;

    clearCompleted.disabled = completed === 0;

    function ask(selected) {

        mode = selected;
        confirm.hidden = false;
        error.textContent = "";

        confirm.querySelector("p").textContent =
            mode === "completed"
            ? `Remove ${completed} completed tasks?`
            : `Remove all ${items.length} tasks?`;
    }

    clearCompleted.addEventListener("click", () => {
        ask("completed");
    });

    clearAll.addEventListener("click", () => {
        ask("all");
    });

    cancel.addEventListener("click", () => {
        confirm.hidden = true;
        mode = null;
    });

    confirmButton.addEventListener("click", async () => {

        if (!mode || saving) return;

        saving = true;

        const buttons = footer.querySelectorAll("button");

        buttons.forEach(button => {
            button.disabled = true;
        });

        try {

            const response = await fetch("/api/todos/clear", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ mode })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.error || "Unable to clear tasks"
                );
            }

            await loadList("todo");

        } catch (failure) {

            error.textContent = failure.message;

        } finally {

            saving = false;

            buttons.forEach(button => {
                button.disabled = false;
            });

            clearCompleted.disabled = completed === 0;
        }
    });

    container.appendChild(footer);
}
