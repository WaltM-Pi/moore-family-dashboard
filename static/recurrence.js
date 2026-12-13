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


const milestoneControls = document.createElement("div");

milestoneControls.className = "milestone-controls";

milestoneControls.innerHTML = `
    <label id="milestone-label" for="event-milestone-year">
        Starting year (optional)
    </label>

    <input
        id="event-milestone-year"
        type="text"
        inputmode="numeric"
        maxlength="4"
        pattern="[0-9]{1,4}"
        placeholder="e.g. 2000"
        autocomplete="off"
    >

    <small>
        Atlas automatically calculates the milestone each year.
    </small>
`;

recurrenceControls.after(milestoneControls);

const milestoneInput = document.getElementById(
    "event-milestone-year"
);

function updateMilestoneControls() {

    const category = recurrenceCategory.value;

    const visible =
        ["Birthday", "Anniversary"].includes(category)
        && ["none", "yearly"].includes(recurrenceSelect.value);

    milestoneControls.style.display =
        visible ? "" : "none";

    milestoneInput.disabled = !visible;

    if (!visible) {
        milestoneInput.value = "";
    }

    document.getElementById(
        "milestone-label"
    ).textContent = category === "Birthday"
        ? "Birth year (optional)"
        : "Wedding / anniversary year (optional)";
}

recurrenceCategory.addEventListener(
    "change", updateMilestoneControls
);

recurrenceSelect.addEventListener(
    "change", updateMilestoneControls
);

eventForm.addEventListener("reset", () => {
    setTimeout(updateMilestoneControls, 0);
});

updateMilestoneControls();
