// ========================================
// MOORE FAMILY HUB — DIALOG ENGINE
// ========================================

let familyDialogQueue = Promise.resolve();

function showFamilyDialog(options = {}) {

    const task = familyDialogQueue.then(
        () => createFamilyDialog(options)
    );

    familyDialogQueue = task.catch(() => {});

    return task;
}

function createFamilyDialog(options) {

    return new Promise(resolve => {

        const {
            title = "Moore Family Hub",
            message = "",
            confirmText = "OK",
            cancelText = "Cancel",
            type = "info",
            confirmation = false
        } = options;

        const dialog = document.createElement("dialog");

        dialog.className = `family-dialog family-dialog-${type}`;

        dialog.setAttribute(
            "aria-labelledby",
            "family-dialog-title"
        );

        dialog.setAttribute(
            "aria-describedby",
            "family-dialog-message"
        );

        const icon = document.createElement("div");
        icon.className = "family-dialog-icon";
        icon.textContent =
            type === "danger" ? "!" :
            type === "error" ? "!" :
            type === "success" ? "✓" : "i";

        const heading = document.createElement("h2");
        heading.id = "family-dialog-title";
        heading.textContent = title;

        const description = document.createElement("p");
        description.id = "family-dialog-message";
        description.textContent = message;

        const actions = document.createElement("div");
        actions.className = "family-dialog-actions";

        let accepted = false;

        function close(result) {

            accepted = result;
            dialog.close();
        }

        if (confirmation) {

            const cancel = document.createElement("button");

            cancel.type = "button";
            cancel.className = "family-dialog-cancel";
            cancel.textContent = cancelText;
            cancel.autofocus = true;

            cancel.addEventListener(
                "click",
                () => close(false)
            );

            actions.appendChild(cancel);
        }

        const confirmButton = document.createElement("button");

        confirmButton.type = "button";
        confirmButton.className = "family-dialog-confirm";
        confirmButton.textContent = confirmText;

        confirmButton.addEventListener(
            "click",
            () => close(true)
        );

        actions.appendChild(confirmButton);

        dialog.append(
            icon,
            heading,
            description,
            actions
        );

        dialog.addEventListener("cancel", event => {

            event.preventDefault();
            close(false);
        });

        dialog.addEventListener("close", () => {

            dialog.remove();
            resolve(accepted);

        }, { once: true });

        document.body.appendChild(dialog);

        try {
            dialog.showModal();
        } catch (error) {
            dialog.remove();
            resolve(false);
        }
    });
}


// ========================================
// CONFIRMATION DIALOG
// ========================================

function familyConfirm(message, options = {}) {

    return showFamilyDialog({
        title: "Please Confirm",
        message,
        confirmText: "Confirm",
        cancelText: "Cancel",
        type: "danger",
        ...options,
        confirmation: true
    });
}


// ========================================
// NOTIFICATION DIALOG
// ========================================

function familyAlert(message, options = {}) {

    return showFamilyDialog({
        title: "Moore Family Hub",
        message,
        confirmText: "OK",
        type: "error",
        ...options,
        confirmation: false
    });
}
