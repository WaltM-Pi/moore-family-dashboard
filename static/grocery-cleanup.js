function renderGroceryCleanup(container, items) {

    if (!items.length) {
        return;
    }

    const footer = document.createElement("div");

    footer.className = "grocery-cleanup";

    const heading = document.createElement("h3");

    heading.textContent = "Shopping List Management";

    const buttons = document.createElement("div");

    buttons.className = "grocery-cleanup-buttons";

    const completed = items.filter(
        item => item.completed === 1
    ).length;

    const clearCompleted = document.createElement("button");

    clearCompleted.type = "button";
    clearCompleted.className = "clear-completed-button";
    clearCompleted.textContent = `✓ Clear Completed (${completed})`;
    clearCompleted.disabled = completed === 0;

    const clearAll = document.createElement("button");

    clearAll.type = "button";
    clearAll.className = "clear-all-button";
    clearAll.textContent = `Clear All (${items.length})`;

    const confirmation = document.createElement("div");

    confirmation.className = "grocery-cleanup-confirmation";
    confirmation.hidden = true;

    function requestConfirmation(mode) {

        confirmation.replaceChildren();
        confirmation.hidden = false;

        const message = document.createElement("p");

        message.textContent = mode === "completed"
            ? `Remove ${completed} purchased groceries?`
            : `Remove all ${items.length} groceries?`;

        const warning = document.createElement("p");

        warning.textContent =
            "Your planned meals will not be deleted.";

        const confirmButton = document.createElement("button");

        confirmButton.type = "button";
        confirmButton.className = "clear-all-button";
        confirmButton.textContent = "Confirm";

        const cancelButton = document.createElement("button");

        cancelButton.type = "button";
        cancelButton.className = "clear-completed-button";
        cancelButton.textContent = "Cancel";

        cancelButton.addEventListener("click", () => {

            confirmation.hidden = true;

        });

        confirmButton.addEventListener("click", async () => {

            confirmButton.disabled = true;
            cancelButton.disabled = true;
            clearCompleted.disabled = true;
            clearAll.disabled = true;

            try {

                const response = await fetch(
                    "/api/groceries/clear",
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({ mode })
                    }
                );

                if (!response.ok) {
                    throw new Error("Unable to clear groceries");
                }

                await loadList("grocery");

                if (typeof loadMeals === "function") {
                    await loadMeals();
                }

            } catch (error) {

                console.error(error);

                message.textContent =
                    "Unable to refresh or clear groceries. Refresh before retrying.";

                confirmButton.disabled = false;
                cancelButton.disabled = false;
                clearCompleted.disabled = completed === 0;
                clearAll.disabled = false;

            }

        });

        confirmation.append(
            message,
            warning,
            cancelButton,
            confirmButton
        );

    }

    clearCompleted.addEventListener("click", () => {
        requestConfirmation("completed");
    });

    clearAll.addEventListener("click", () => {
        requestConfirmation("all");
    });

    buttons.append(clearCompleted, clearAll);

    footer.append(heading, buttons, confirmation);

    container.appendChild(footer);

}
