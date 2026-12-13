// ========================================
// LIST CONFIGURATION
// ========================================

const listTypes = ["todo", "grocery"];


// ========================================
// LOAD LIST ITEMS
// ========================================

async function loadList(listType) {

    try {

        const response = await fetch(`/api/lists/${listType}`);

        if (!response.ok) {
            throw new Error("Unable to load list");
        }

        const items = await response.json();

        renderList(listType, items);

        if (typeof updateListPreview === "function") {
            updateListPreview(listType, items);
        }

    } catch (error) {

        console.error(error);

        document.getElementById(`${listType}-items`).textContent =
            "Unable to load items. Please refresh.";

    }

}


// ========================================
// DISPLAY LIST ITEMS
// ========================================

function renderList(listType, items) {

    const container = document.getElementById(`${listType}-items`);

    container.replaceChildren();

    const completedCount = items.filter(
        item => item.completed === 1
    ).length;

    document.getElementById(`${listType}-count`).textContent =
        `${completedCount}/${items.length}`;

    const progress = items.length
        ? (completedCount / items.length) * 100
        : 0;

    document.getElementById(`${listType}-progress`).style.width =
        `${progress}%`;

    if (items.length === 0) {

        const message = document.createElement("p");

        message.className = "empty-message";

        message.textContent = listType === "todo"
            ? "No tasks added yet."
            : "No groceries added yet.";

        container.appendChild(message);

        return;

    }

    items.forEach(item => {

        const row = document.createElement("div");

        row.className = "list-item";

        if (item.completed === 1) {
            row.classList.add("completed");
        }

        // Completion checkbox

        const checkbox = document.createElement("input");

        checkbox.type = "checkbox";
        checkbox.checked = item.completed === 1;

        checkbox.setAttribute(
            "aria-label",
            `Mark ${item.title} as completed`
        );

        checkbox.addEventListener("change", async () => {

            checkbox.disabled = true;

            try {

                await updateListItem(
                    listType,
                    item.id,
                    checkbox.checked
                );

            } finally {

                checkbox.disabled = false;

            }

        });

        // Item title

        const title = document.createElement("span");

        title.className = "list-item-title";
        title.textContent = item.title;

        // Delete button

        const deleteButton = document.createElement("button");

        deleteButton.className = "list-delete";
        deleteButton.textContent = "×";
        deleteButton.type = "button";

        deleteButton.setAttribute(
            "aria-label",
            `Delete ${item.title}`
        );

        deleteButton.addEventListener("click", async () => {

            if (confirm(`Delete "${item.title}"?`)) {

                deleteButton.disabled = true;

                try {

                    await deleteListItem(listType, item.id);

                } finally {

                    deleteButton.disabled = false;

                }

            }

        });

        row.appendChild(checkbox);
        row.appendChild(title);
        if (
            listType === "grocery" &&
            item.completed === 0 &&
            typeof createGroceryEditButton === "function"
        ) {
            row.appendChild(
                createGroceryEditButton(item)
            );
        }

        row.appendChild(deleteButton);

        container.appendChild(row);

    });

    if (
        listType === "grocery" &&
        typeof groupGroceryRows === "function"
    ) {
        groupGroceryRows(container, items);
    }

    if (listType === "todo") {
        renderTodoCleanup(container, items);
    }

    if (
        listType === "grocery" &&
        typeof renderGroceryCleanup === "function"
    ) {
        renderGroceryCleanup(container, items);
    }

}


// ========================================
// CREATE LIST ITEM
// ========================================

async function addListItem(listType, title) {

    const response = await fetch(`/api/lists/${listType}`, {

        method: "POST",

        headers: {
            "Content-Type": "application/json"
        },

        body: JSON.stringify({
            title: title
        })

    });

    if (!response.ok) {
        throw new Error("Unable to add item");
    }

    await loadList(listType);

}


// ========================================
// UPDATE LIST ITEM
// ========================================

async function updateListItem(listType, itemId, completed) {

    try {

        const response = await fetch(
            `/api/lists/${listType}/${itemId}`,
            {
                method: "PATCH",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    completed: completed
                })
            }
        );

        if (!response.ok) {
            throw new Error("Unable to update item");
        }

    } catch (error) {

        console.error(error);
        alert("Unable to update item.");

    }

    await loadList(listType);

}


// ========================================
// DELETE LIST ITEM
// ========================================

async function deleteListItem(listType, itemId) {

    try {

        const response = await fetch(
            `/api/lists/${listType}/${itemId}`,
            {
                method: "DELETE"
            }
        );

        if (!response.ok) {
            throw new Error("Unable to delete item");
        }

        await loadList(listType);

    } catch (error) {

        console.error(error);
        alert("Unable to delete item.");

    }

}


// ========================================
// FORM SUBMISSION
// ========================================

listTypes.forEach(listType => {

    const form = document.getElementById(`${listType}-form`);

    const input = document.getElementById(`${listType}-input`);

    const button = form.querySelector("button");

    form.addEventListener("submit", async event => {

        event.preventDefault();

        const title = input.value.trim();

        if (!title) {
            return;
        }

        button.disabled = true;
        input.disabled = true;

        try {

            await addListItem(listType, title);

            input.value = "";

        } catch (error) {

            console.error(error);
            alert("Unable to add item.");

        } finally {

            button.disabled = false;
            input.disabled = false;

        }

    });

    loadList(listType);

});
