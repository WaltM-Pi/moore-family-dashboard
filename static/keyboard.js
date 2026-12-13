// ========================================
// VIRTUAL KEYBOARD CONFIGURATION
// ========================================

const familyHubKioskMode =
    new URLSearchParams(window.location.search)
        .get("kiosk") === "1";

let keyboardTarget = null;
let keyboardShift = false;
let keyboardSymbols = false;

const keyboard = document.createElement("div");

keyboard.className = "virtual-keyboard";
keyboard.hidden = true;

document.body.appendChild(keyboard);

const keyboardInputs = [
    "event-title",
    "todo-input",
    "grocery-input"
];


// ========================================
// BUILD KEYBOARD
// ========================================

function buildKeyboard() {

    keyboard.replaceChildren();

    const rows = keyboardSymbols
        ? [
            "1234567890",
            "!@#$%^&*()",
            "-_+=[]{}",
            ".,?/\\:;'\""
        ]
        : [
            "1234567890",
            "qwertyuiop",
            "asdfghjkl",
            "zxcvbnm"
        ];

    rows.forEach(characters => {

        const row = document.createElement("div");

        row.className = "keyboard-row";

        [...characters].forEach(character => {

            const value = keyboardShift
                ? character.toUpperCase()
                : character;

            row.appendChild(
                createKeyboardKey(value, () => {

                    insertKeyboardText(value);

                    if (keyboardShift) {
                        keyboardShift = false;
                        buildKeyboard();
                    }

                })
            );

        });

        keyboard.appendChild(row);

    });

    // Special keys

    const controls = document.createElement("div");

    controls.className = "keyboard-row";

    controls.appendChild(
        createKeyboardKey(
            "Shift",
            () => {
                keyboardShift = !keyboardShift;
                buildKeyboard();
            },
            keyboardShift ? "special active" : "special"
        )
    );

    controls.appendChild(
        createKeyboardKey(
            keyboardSymbols ? "ABC" : "!?@",
            () => {
                keyboardSymbols = !keyboardSymbols;
                buildKeyboard();
            },
            "special"
        )
    );

    controls.appendChild(
        createKeyboardKey(
            "Space",
            () => insertKeyboardText(" "),
            "space"
        )
    );

    controls.appendChild(
        createKeyboardKey(
            "⌫",
            keyboardBackspace,
            "special"
        )
    );

    controls.appendChild(
        createKeyboardKey(
            "Done",
            finishKeyboardInput,
            "done"
        )
    );

    keyboard.appendChild(controls);

}


// ========================================
// CREATE INDIVIDUAL KEY
// ========================================

function createKeyboardKey(label, action, extraClass = "") {

    const button = document.createElement("button");

    button.type = "button";

    button.className = `keyboard-key ${extraClass}`;

    button.textContent = label;

    button.addEventListener("pointerdown", event => {
        event.preventDefault();
    });

    button.addEventListener("click", action);

    return button;

}


// ========================================
// INSERT TEXT
// ========================================

function insertKeyboardText(value) {

    if (!keyboardTarget || keyboardTarget.disabled) {
        return;
    }

    const start = keyboardTarget.selectionStart;
    const end = keyboardTarget.selectionEnd;

    const newLength =
        keyboardTarget.value.length - (end - start) + value.length;

    if (
        keyboardTarget.maxLength >= 0 &&
        newLength > keyboardTarget.maxLength
    ) {
        return;
    }

    keyboardTarget.setRangeText(
        value,
        start,
        end,
        "end"
    );

    keyboardTarget.dispatchEvent(
        new Event("input", { bubbles: true })
    );

}


// ========================================
// BACKSPACE
// ========================================

function keyboardBackspace() {

    if (!keyboardTarget || keyboardTarget.disabled) {
        return;
    }

    const start = keyboardTarget.selectionStart;
    const end = keyboardTarget.selectionEnd;

    if (start === end && start === 0) {
        return;
    }

    const deleteStart = start === end
        ? start - 1
        : start;

    keyboardTarget.setRangeText(
        "",
        deleteStart,
        end,
        "end"
    );

    keyboardTarget.dispatchEvent(
        new Event("input", { bubbles: true })
    );

}


// ========================================
// SHOW KEYBOARD
// ========================================

function showKeyboard(input) {

    if (!familyHubKioskMode) return;

    keyboardTarget = input;

    keyboardShift = false;
    keyboardSymbols = false;

    const dialog = input.closest("dialog");

    document.body.classList.remove("keyboard-open");

    if (dialog) {

        dialog.appendChild(keyboard);

        dialog.classList.add("keyboard-open");

    } else {

        document.body.appendChild(keyboard);

        document.body.classList.add("keyboard-open");

    }

    buildKeyboard();

    keyboard.hidden = false;

    if (!dialog) {
        input.scrollIntoView({
            block: "center",
            behavior: "smooth"
        });
    }

}


// ========================================
// HIDE KEYBOARD
// ========================================

function hideKeyboard() {

    keyboard.hidden = true;

    document.body.classList.remove("keyboard-open");

    document.querySelectorAll("dialog.keyboard-open")
        .forEach(dialog => {
            dialog.classList.remove("keyboard-open");
        });

    if (keyboardTarget) {
        keyboardTarget.blur();
    }

    keyboardTarget = null;

    document.body.appendChild(keyboard);

}


// ========================================
// CONNECT KEYBOARD TO TEXT INPUTS
// ========================================

keyboardInputs.forEach(id => {

    const input = document.getElementById(id);

    if (!input) {
        return;
    }

    if (!familyHubKioskMode) return;

    input.setAttribute("inputmode", "none");

    input.addEventListener("focus", () => {
        showKeyboard(input);
    });

    input.addEventListener("click", () => {

        if (keyboard.hidden || keyboardTarget !== input) {
            showKeyboard(input);
        }

    });

    input.form?.addEventListener("submit", hideKeyboard);

});


// ========================================
// DIALOG AND KEYBOARD CONTROLS
// ========================================

document.getElementById("event-modal")
    .addEventListener("close", hideKeyboard);

document.addEventListener("keydown", event => {

    if (event.key === "Escape" && !keyboard.hidden) {

        event.preventDefault();

        hideKeyboard();

    }

});

document.addEventListener("pointerdown", event => {

    if (keyboard.hidden) {
        return;
    }

    if (
        keyboard.contains(event.target) ||
        keyboardInputs.includes(event.target.id)
    ) {
        return;
    }

    hideKeyboard();

});


// ========================================
// SMART KEYBOARD SUBMISSION
// ========================================

function finishKeyboardInput() {

    const input = keyboardTarget;

    if (
        input &&
        input.id === "todo-input" &&
        input.value.trim() &&
        !input.disabled &&
        input.form
    ) {
        const form = input.form;

        hideKeyboard();

        form.requestSubmit();

        return;
    }

    hideKeyboard();
}



// ========================================
// MANUAL GROCERY QUANTITY KEYPAD
// ========================================

function openManualQuantityPad(input) {

    if (document.getElementById("manual-quantity-pad")) {
        return;
    }

    hideKeyboard();

    const dialog = document.createElement("dialog");

    dialog.id = "manual-quantity-pad";
    dialog.className = "manual-quantity-pad";

    const heading = document.createElement("h2");
    heading.textContent = "Enter Quantity";

    const display = document.createElement("div");
    display.className = "quantity-pad-display";
    display.textContent = input.value || "1";

    const keypad = document.createElement("div");
    keypad.className = "quantity-pad-grid";

    const error = document.createElement("p");
    error.className = "quantity-pad-error";
    error.setAttribute("role", "alert");

    let value = input.value || "1";
    let replaceOnType = true;

    function render() {
        display.textContent = value || "0";
        error.textContent = "";
    }

    function makeButton(label, action) {

        const button = document.createElement("button");

        button.type = "button";
        button.textContent = label;
        button.addEventListener("click", action);

        return button;
    }

    for (const key of [
        "1", "2", "3",
        "4", "5", "6",
        "7", "8", "9",
        ".", "0", "⌫"
    ]) {

        keypad.appendChild(makeButton(key, () => {

            if (replaceOnType) {
                value = "";
                replaceOnType = false;
            }

            if (key === "⌫") {
                value = value.slice(0, -1);

            } else if (key === ".") {

                if (!value.includes(".")) {
                    value += value ? "." : "0.";
                }

            } else if (value.length < 16) {
                value += key;
            }

            render();
        }));
    }

    const controls = document.createElement("div");
    controls.className = "quantity-pad-controls";

    controls.append(
        makeButton("Clear", () => {
            value = "";
            replaceOnType = false;
            render();
        }),

        makeButton("Cancel", () => {
            dialog.close();
        }),

        makeButton("Done", () => {

            const amount = Number(value);

            if (
                !Number.isFinite(amount) ||
                amount <= 0 ||
                amount > 1000000
            ) {
                error.textContent =
                    "Enter a valid positive quantity.";
                return;
            }

            input.value = String(amount);

            input.dispatchEvent(
                new Event("input", { bubbles: true })
            );

            dialog.close();
        })
    );

    dialog.append(
        heading,
        display,
        keypad,
        error,
        controls
    );

    document.body.appendChild(dialog);

    dialog.addEventListener("close", () => {
        dialog.remove();
    });

    dialog.showModal();
}

const manualQuantityInput =
    document.getElementById("grocery-quantity");

if (manualQuantityInput && familyHubKioskMode) {

    manualQuantityInput.readOnly = true;
    manualQuantityInput.inputMode = "none";

    manualQuantityInput.addEventListener("click", () => {
        openManualQuantityPad(manualQuantityInput);
    });

    manualQuantityInput.addEventListener("keydown", event => {

        if (event.key === "Enter" || event.key === " ") {

            event.preventDefault();

            openManualQuantityPad(manualQuantityInput);
        }
    });
}
