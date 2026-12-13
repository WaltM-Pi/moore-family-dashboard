const recurrenceCategory =
    document.getElementById("event-category");

recurrenceCategory.add(
    new Option("Birthday", "Birthday")
);

recurrenceCategory.add(
    new Option("Anniversary", "Anniversary")
);

const recurrenceControls = document.createElement("div");

recurrenceControls.className = "recurrence-controls";

recurrenceControls.innerHTML = `
    <label for="event-recurrence">Repeat event</label>

    <select id="event-recurrence">
        <option value="none">Does not repeat</option>
        <option value="weekly">Every week</option>
        <option value="monthly">Every month</option>
        <option value="yearly">Every year</option>
    </select>

    <p id="recurrence-description"></p>
`;

recurrenceCategory.after(recurrenceControls);

const recurrenceSelect =
    document.getElementById("event-recurrence");

function updateRecurrenceDescription() {

    const descriptions = {
        none: "This event occurs once.",
        weekly: "Automatically repeats every week.",
        monthly: "Automatically repeats every month.",
        yearly: "Automatically repeats every year."
    };

    document.getElementById("recurrence-description")
        .textContent = descriptions[recurrenceSelect.value];
}

recurrenceCategory.addEventListener("change", () => {

    recurrenceSelect.value = [
        "Birthday", "Anniversary"
    ].includes(recurrenceCategory.value)
        ? "yearly"
        : "none";

    updateRecurrenceDescription();
});

recurrenceSelect.addEventListener(
    "change",
    updateRecurrenceDescription
);

eventForm.addEventListener("reset", () => {
    setTimeout(updateRecurrenceDescription, 0);
});

updateRecurrenceDescription();
