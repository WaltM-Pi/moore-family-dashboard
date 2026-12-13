// ========================================
// LIVE CLOCK
// ========================================

function updateClock() {
    const now = new Date();

    document.getElementById("time").textContent =
        now.toLocaleTimeString("en-US", {
            hour12: false
        });

    document.getElementById("date").textContent =
        now.toLocaleDateString("en-US", {
            weekday: "long",
            year: "numeric",
            month: "long",
            day: "numeric"
        });
}

updateClock();
setInterval(updateClock, 1000);


// ========================================
// CALENDAR STATE
// ========================================

const currentDate = new Date();

let displayedYear = currentDate.getFullYear();
let displayedMonth = currentDate.getMonth();
let selectedDate = null;
let events = [];


// ========================================
// DATE FORMATTING
// ========================================

function formatDate(date) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");

    return `${year}-${month}-${day}`;
}


// ========================================
// LOAD EVENTS FROM DATABASE
// ========================================

async function loadEvents() {
    try {
        const response = await fetch("/api/events");

        if (!response.ok) {
            throw new Error("Unable to load events");
        }

        events = await response.json();

        generateCalendar();

    } catch (error) {
        console.error(error);
        alert("Unable to load calendar events.");
    }
}


// ========================================
// CALENDAR GENERATION
// ========================================

function generateCalendar() {
    const now = new Date();
    const year = displayedYear;
    const month = displayedMonth;

    const firstDay = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();

    document.getElementById("month-year").textContent =
        new Date(year, month, 1).toLocaleDateString("en-US", {
            month: "long",
            year: "numeric"
        });

    const calendarDays = document.getElementById("calendar-days");

    calendarDays.innerHTML = "";

    // Generate empty spaces
    for (let i = 0; i < firstDay; i++) {
        const emptyDay = document.createElement("div");
        calendarDays.appendChild(emptyDay);
    }

    // Generate calendar dates
    for (let day = 1; day <= daysInMonth; day++) {

        const dayElement = document.createElement("div");
        const date = new Date(year, month, day);
        const dateString = formatDate(date);

        dayElement.classList.add("calendar-day");

        const dayNumber = document.createElement("div");
        dayNumber.classList.add("day-number");
        dayNumber.textContent = day;

        dayElement.appendChild(dayNumber);

        // Highlight today's date
        if (dateString === formatDate(now)) {
            dayElement.classList.add("today");
        }

        // Find events belonging to this date
        const dayEvents = events.filter(
            event => event.date === dateString
        );

        // Display saved events
        dayEvents.forEach(event => {

            const eventElement = document.createElement("button");

            eventElement.type = "button";

            eventElement.classList.add(
                "calendar-event",
                event.category.toLowerCase()
            );

            eventElement.textContent = event.time
                ? `${event.time} ${event.title}`
                : event.title;

            eventElement.title = event.title;

            // Click an existing event to delete it
            eventElement.addEventListener("click", function(e) {
                e.stopPropagation();
                deleteEvent(event.id, event.title);
            });

            dayElement.appendChild(eventElement);
        });

        // Click date to add a new event
        dayElement.addEventListener("click", function() {
            openEventModal(year, month, day);
        });

        calendarDays.appendChild(dayElement);
    }
}


// ========================================
// EVENT CREATION MODAL
// ========================================

const eventModal = document.getElementById("event-modal");
const eventForm = document.getElementById("event-form");

function openEventModal(year, month, day) {

    selectedDate = new Date(year, month, day);

    eventForm.reset();

    document.getElementById("selected-date").textContent =
        selectedDate.toLocaleDateString("en-US", {
            weekday: "long",
            month: "long",
            day: "numeric",
            year: "numeric"
        });

    eventModal.showModal();
}


// ========================================
// CANCEL EVENT
// ========================================

document.getElementById("cancel-event").addEventListener(
    "click",
    function() {
        eventModal.close();
    }
);


// ========================================
// SAVE EVENT TO DATABASE
// ========================================

eventForm.addEventListener("submit", async function(event) {

    event.preventDefault();

    const newEvent = {
        date: formatDate(selectedDate),
        title: document.getElementById("event-title").value.trim(),
        time: document.getElementById("event-time").value,
        category: document.getElementById("event-category").value
    };

    const saveButton = document.getElementById("save-event");

    saveButton.disabled = true;

    try {

        const response = await fetch("/api/events", {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(newEvent)
        });

        if (!response.ok) {
            throw new Error("Unable to save event");
        }

        eventModal.close();

        await loadEvents();

    } catch (error) {

        console.error(error);
        alert("Event could not be saved.");

    } finally {

        saveButton.disabled = false;
    }
});


// ========================================
// DELETE EVENT
// ========================================

async function deleteEvent(eventId, eventTitle) {

    const confirmed = confirm(
        `Delete "${eventTitle}"?`
    );

    if (!confirmed) {
        return;
    }

    try {

        const response = await fetch(
            `/api/events/${eventId}`,
            {
                method: "DELETE"
            }
        );

        if (!response.ok) {
            throw new Error("Unable to delete event");
        }

        await loadEvents();

    } catch (error) {

        console.error(error);
        alert("Event could not be deleted.");
    }
}


// ========================================
// PREVIOUS MONTH BUTTON
// ========================================

document.getElementById("prev-month").addEventListener(
    "click",
    function() {

        displayedMonth--;

        if (displayedMonth < 0) {
            displayedMonth = 11;
            displayedYear--;
        }

        generateCalendar();
    }
);


// ========================================
// NEXT MONTH BUTTON
// ========================================

document.getElementById("next-month").addEventListener(
    "click",
    function() {

        displayedMonth++;

        if (displayedMonth > 11) {
            displayedMonth = 0;
            displayedYear++;
        }

        generateCalendar();
    }
);


// ========================================
// RETURN TO TODAY
// ========================================

document.getElementById("today-button").addEventListener(
    "click",
    function() {

        const now = new Date();

        displayedMonth = now.getMonth();
        displayedYear = now.getFullYear();

        generateCalendar();
    }
);


// ========================================
// INITIALIZE DASHBOARD
// ========================================

generateCalendar();
loadEvents();
