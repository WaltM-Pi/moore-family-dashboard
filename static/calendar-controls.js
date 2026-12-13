// ========================================
// TOUCHSCREEN TIME PICKER
// ========================================

const originalTimeInput =
    document.getElementById("event-time");

originalTimeInput.type = "hidden";

const timePicker = document.createElement("div");

timePicker.className = "touch-time-picker";

timePicker.innerHTML = `
    <label class="all-day-option">
        <input type="checkbox" id="all-day-event" checked>
        All day event
    </label>

    <div class="time-selectors">
        <div>
            <label for="event-hour">Hour</label>
            <select id="event-hour"></select>
        </div>

        <div>
            <label for="event-minute">Minute</label>
            <select id="event-minute"></select>
        </div>

        <div>
            <label for="event-period">AM / PM</label>
            <select id="event-period">
                <option value="AM">AM</option>
                <option value="PM">PM</option>
            </select>
        </div>
    </div>
`;

originalTimeInput.after(timePicker);

const hourSelect = document.getElementById("event-hour");
const minuteSelect = document.getElementById("event-minute");
const periodSelect = document.getElementById("event-period");
const allDaySelect = document.getElementById("all-day-event");

for (let hour = 1; hour <= 12; hour++) {
    hourSelect.add(new Option(hour, hour));
}

for (let minute = 0; minute < 60; minute++) {
    const value = String(minute).padStart(2, "0");
    minuteSelect.add(new Option(value, value));
}

function updateSelectedTime() {

    const allDay = allDaySelect.checked;

    hourSelect.disabled = allDay;
    minuteSelect.disabled = allDay;
    periodSelect.disabled = allDay;

    if (allDay) {
        originalTimeInput.value = "";
        return;
    }

    let hour = Number(hourSelect.value) % 12;

    if (periodSelect.value === "PM") {
        hour += 12;
    }

    originalTimeInput.value =
        `${String(hour).padStart(2, "0")}:${minuteSelect.value}`;
}

[
    hourSelect,
    minuteSelect,
    periodSelect,
    allDaySelect
].forEach(control => {
    control.addEventListener("change", updateSelectedTime);
});

document.getElementById("event-form")
    .addEventListener("reset", () => {
        setTimeout(() => {
            hourSelect.value = "12";
            minuteSelect.value = "00";
            periodSelect.value = "PM";
            allDaySelect.checked = true;
            updateSelectedTime();
        }, 0);
    });

updateSelectedTime();


// ========================================
// EVENT DETAILS WINDOW
// ========================================

const detailsModal = document.createElement("dialog");

detailsModal.id = "event-details-modal";

detailsModal.innerHTML = `
    <h2>Event Details</h2>

    <h3 id="details-title"></h3>

    <div id="details-category"></div>

    <div class="details-information">
        <span>Date</span>
        <strong id="details-date"></strong>
    </div>

    <div class="details-information">
        <span>Time</span>
        <strong id="details-time"></strong>
    </div>

    <p id="details-error" role="alert"></p>

    <div id="details-actions" class="details-actions">
        <button id="details-delete" type="button">
            Delete Event
        </button>

        <button id="details-close" type="button">
            Close
        </button>
    </div>

    <div id="delete-confirmation" hidden>
        <p>Are you sure you want to delete this event?</p>

        <div id="recurring-delete-options" hidden>
            <label for="delete-scope">Delete:</label>
            <select id="delete-scope">
                <option value="occurrence">Only this occurrence</option>
                <option value="series">Entire recurring series</option>
            </select>
        </div>

        <p>This action cannot be undone.</p>

        <div class="details-actions">
            <button id="confirm-delete" type="button">
                Yes, Delete
            </button>

            <button id="cancel-delete" type="button">
                Cancel
            </button>
        </div>
    </div>
`;

document.body.appendChild(detailsModal);

let activeDetailsEvent = null;

const detailsActions =
    document.getElementById("details-actions");

const deleteConfirmation =
    document.getElementById("delete-confirmation");

const detailsError =
    document.getElementById("details-error");

function showDetailsActions() {
    detailsActions.hidden = false;
    deleteConfirmation.hidden = true;
}

function openEventDetails(event) {

    activeDetailsEvent = event;

    const recurring = [
        "weekly", "monthly", "yearly"
    ].includes(event.recurrence);

    document.getElementById("details-delete").hidden =
        Boolean(event.read_only);

    document.getElementById("recurring-delete-options").hidden =
        !recurring;

    document.getElementById("delete-scope").value =
        "occurrence";

    document.getElementById("details-title")
        .textContent = event.title;

    const category =
        document.getElementById("details-category");

    const repeatLabels = {
        weekly: "Repeats weekly",
        monthly: "Repeats monthly",
        yearly: "Repeats yearly",
        automatic: "Automatic holiday"
    };

    category.textContent = event.category +
        (repeatLabels[event.recurrence]
            ? " · " + repeatLabels[event.recurrence]
            : "");

    category.className =
        `details-category ${event.category.toLowerCase()}`;

    document.getElementById("details-date")
        .textContent = parseDate(event.date)
        .toLocaleDateString("en-US", {
            weekday: "long",
            month: "long",
            day: "numeric",
            year: "numeric"
        });

    document.getElementById("details-time")
        .textContent = formatTime(event.time);

    detailsError.textContent = "";

    showDetailsActions();

    detailsModal.showModal();
}

document.getElementById("details-close")
    .addEventListener("click", () => {
        detailsModal.close();
    });

document.getElementById("details-delete")
    .addEventListener("click", () => {
        detailsActions.hidden = true;
        deleteConfirmation.hidden = false;
    });

document.getElementById("cancel-delete")
    .addEventListener("click", showDetailsActions);

document.getElementById("confirm-delete")
    .addEventListener("click", async function() {

        if (!activeDetailsEvent || activeDetailsEvent.read_only) return;

        const recurring = [
            "weekly", "monthly", "yearly"
        ].includes(activeDetailsEvent.recurrence);

        const singleOccurrence = recurring &&
            document.getElementById("delete-scope").value
                === "occurrence";

        const query = singleOccurrence
            ? "?occurrence=" +
                encodeURIComponent(activeDetailsEvent.date)
            : "";

        this.disabled = true;
        detailsError.textContent = "";

        try {

            const response = await fetch(
                `/api/events/${activeDetailsEvent.id}${query}`,
                { method: "DELETE" }
            );

            if (!response.ok) {
                throw new Error("Unable to delete event");
            }

            await loadEvents();

            detailsModal.close();

        } catch (error) {

            console.error(error);

            detailsError.textContent =
                "Unable to delete event. Please try again.";

        } finally {

            this.disabled = false;

        }
    });
