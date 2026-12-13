// ========================================
// VIRTUAL KEYBOARD CONFIGURATION
// ========================================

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
        ["todo-input", "grocery-input"].includes(input.id) &&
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
