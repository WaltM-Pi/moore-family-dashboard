// ========================================
// APPLICATION STATE
// ========================================

const currentDate = new Date();

let displayedYear = currentDate.getFullYear();
let displayedMonth = currentDate.getMonth();
let selectedDate = null;
let events = [];
let lastDate = formatDate(currentDate);


// ========================================
// DATE AND TIME FORMATTING
// ========================================

function formatDate(date) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");

    return `${year}-${month}-${day}`;
}

function formatTime(time) {
    if (!time) {
        return "All day";
    }

    const [hours, minutes] = time.split(":").map(Number);

    const period = hours >= 12 ? "PM" : "AM";
    const displayHours = hours % 12 || 12;

    return `${displayHours}:${String(minutes).padStart(2, "0")} ${period}`;
}

function parseDate(dateString) {
    const [year, month, day] = dateString.split("-").map(Number);

    return new Date(year, month - 1, day);
}

function daysUntil(dateString) {
    const today = new Date();
    const target = parseDate(dateString);

    const start = Date.UTC(
        today.getFullYear(),
        today.getMonth(),
        today.getDate()
    );

    const end = Date.UTC(
        target.getFullYear(),
        target.getMonth(),
        target.getDate()
    );

    return Math.round((end - start) / 86400000);
}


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

    const today = formatDate(now);

    if (today !== lastDate) {
        lastDate = today;
        loadEvents();
        generateCalendar();
        renderAgenda();
        renderUpcomingEvents();
    }
}


// ========================================
// LOAD EVENTS FROM DATABASE
// ========================================

let calendarRequestId = 0;

async function loadEvents() {

    const requestId = ++calendarRequestId;
    try {
        const today = new Date();

        const monthStart = formatDate(
            new Date(displayedYear, displayedMonth, 1)
        );

        const monthEnd = formatDate(
            new Date(displayedYear, displayedMonth + 1, 0)
        );

        const todayStart = formatDate(today);

        const futureEnd = new Date(today);
        futureEnd.setDate(futureEnd.getDate() + 366);

        const ranges = [
            [monthStart, monthEnd],
            [todayStart, formatDate(futureEnd)]
        ];

        const responses = await Promise.all(
            ranges.map(([start, end]) =>
                fetch(`/api/events?start=${start}&end=${end}`)
            )
        );

        if (responses.some(response => !response.ok)) {
            throw new Error("Unable to load calendar");
        }

        const results = await Promise.all(
            responses.map(response => response.json())
        );

        if (requestId !== calendarRequestId) return;

        const unique = new Map();

        results.flat().forEach(event => {
            unique.set(`${event.id}:${event.date}`, {
                ...event,
                original_title: event.title,
                title: event.display_title || event.title
            });
        });

        events = [...unique.values()].sort((a, b) =>
            `${a.date} ${a.time || ""}`.localeCompare(
                `${b.date} ${b.time || ""}`
            )
        );

        

        generateCalendar();
        renderAgenda();
        renderUpcomingEvents();

    } catch (error) {
        console.error(error);
        familyAlert("Unable to load calendar events.");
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

    for (let i = 0; i < firstDay; i++) {
        calendarDays.appendChild(
            document.createElement("div")
        );
    }

    for (let day = 1; day <= daysInMonth; day++) {

        const dayElement = document.createElement("div");
        const date = new Date(year, month, day);
        const dateString = formatDate(date);

        dayElement.classList.add("calendar-day");
        dayElement.dataset.date = dateString;

        const dayNumber = document.createElement("div");

        dayNumber.classList.add("day-number");
        dayNumber.textContent = day;

        dayElement.appendChild(dayNumber);

        if (dateString === formatDate(now)) {
            dayElement.classList.add("today");
        }

        const dayEvents = events.filter(
            event => event.date === dateString
        );

        dayEvents.forEach(event => {

            const eventElement = document.createElement("button");

            eventElement.type = "button";

            eventElement.classList.add(
                "calendar-event",
                event.category.toLowerCase()
            );

            eventElement.textContent = event.time
                ? `${formatTime(event.time)} ${event.title}`
                : event.title;

            eventElement.title = event.title;

            eventElement.addEventListener("click", function(e) {
                e.stopPropagation();
                openEventDetails(event);
            });

            dayElement.appendChild(eventElement);
        });

        const indicators = document.createElement("div");

        indicators.className = "mobile-event-indicators";

        dayEvents.slice(0, 3).forEach(event => {

            const dot = document.createElement("span");

            dot.className =
                "mobile-event-dot " +
                event.category.toLowerCase();

            indicators.appendChild(dot);
        });

        if (dayEvents.length > 3) {

            const more = document.createElement("span");

            more.className = "mobile-event-more";
            more.textContent = "+";

            indicators.appendChild(more);
        }

        dayElement.appendChild(indicators);

        if (
            typeof isMobileCalendar === "function" &&
            isMobileCalendar()
        ) {
            dayElement.tabIndex = 0;
            dayElement.setAttribute("role", "button");

            dayElement.setAttribute(
                "aria-label",
                date.toLocaleDateString() +
                ", " + dayEvents.length + " events"
            );
        }

        function activateDay() {

            if (
                typeof isMobileCalendar === "function" &&
                isMobileCalendar()
            ) {

                selectMobileCalendarDate(dateString);

            } else {

                openEventModal(year, month, day);
            }
        }

        dayElement.addEventListener("click", activateDay);

        dayElement.addEventListener("keydown", event => {

            if (
                event.target === dayElement &&
                (event.key === "Enter" || event.key === " ")
            ) {
                event.preventDefault();
                activateDay();
            }
        });

        calendarDays.appendChild(dayElement);
    }

    if (typeof updateMobileCalendarSelection === "function") {
        updateMobileCalendarSelection(year, month);
    }
}


// ========================================
// CREATE AGENDA EVENT ROW
// ========================================

function createAgendaRow(event, showCountdown = false) {

    const eventDate = parseDate(event.date);

    const row = document.createElement("div");
    row.classList.add("agenda-row");

    const badge = document.createElement("div");

    badge.classList.add(
        "event-date-badge",
        event.category.toLowerCase()
    );

    const month = document.createElement("span");

    month.textContent = eventDate.toLocaleDateString("en-US", {
        month: "short"
    }).toUpperCase();

    const day = document.createElement("strong");
    day.textContent = eventDate.getDate();

    badge.appendChild(month);
    badge.appendChild(day);

    const info = document.createElement("div");
    info.classList.add("agenda-event-info");

    const title = document.createElement("h3");
    title.textContent = event.title;

    const details = document.createElement("p");

    details.textContent =
        `${formatTime(event.time)} · ${event.category}`;

    info.appendChild(title);
    info.appendChild(details);

    row.appendChild(badge);
    row.appendChild(info);

    if (showCountdown) {

        const countdown = document.createElement("span");
        countdown.classList.add("event-countdown");

        const remaining = daysUntil(event.date);

        countdown.textContent = remaining === 1
            ? "Tomorrow"
            : `In ${remaining} days`;

        row.appendChild(countdown);
    }

    row.addEventListener("click", () => {
        openEventDetails(event);
    });

    row.tabIndex = 0;

    row.addEventListener("keydown", e => {
        if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            openEventDetails(event);
        }
    });

    return row;
}


// ========================================
// TODAY'S AGENDA
// ========================================

function renderAgenda() {

    const now = new Date();
    const today = formatDate(now);

    document.getElementById("agenda-date").textContent =
        now.toLocaleDateString("en-US", {
            month: "long",
            day: "numeric"
        });

    const container = document.getElementById("agenda-events");

    container.innerHTML = "";

    const todaysEvents = events.filter(
        event => event.date === today
    );

    if (todaysEvents.length === 0) {

        const message = document.createElement("p");

        message.classList.add("empty-message");
        message.textContent = "No scheduled events today.";

        container.appendChild(message);

        return;
    }

    todaysEvents.forEach(event => {
        container.appendChild(createAgendaRow(event));
    });
}


// ========================================
// UPCOMING EVENTS
// ========================================

function renderUpcomingEvents() {

    const today = formatDate(new Date());

    const future = new Date();
    future.setDate(future.getDate() + 366);
    const limit = formatDate(future);

    const container = document.getElementById("upcoming-events");

    container.innerHTML = "";

    const upcoming = events
        .filter(event => event.date > today && event.date <= limit)
        .sort((a, b) => {
            return `${a.date} ${a.time || ""}`
                .localeCompare(`${b.date} ${b.time || ""}`);
        })
        ;

    if (upcoming.length === 0) {

        const message = document.createElement("p");

        message.classList.add("empty-message");
        message.textContent = "No upcoming events.";

        container.appendChild(message);

        return;
    }

    upcoming.forEach(event => {
        container.appendChild(
            createAgendaRow(event, true)
        );
    });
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

document.getElementById("cancel-event").addEventListener(
    "click",
    function() {
        eventModal.close();
    }
);


// ========================================
// SAVE EVENT
// ========================================

eventForm.addEventListener("submit", async function(event) {

    event.preventDefault();

    const newEvent = {
        date: formatDate(selectedDate),
        title: document.getElementById("event-title").value.trim(),
        time: document.getElementById("event-time").value,
        category: document.getElementById("event-category").value,
        recurrence: document.getElementById("event-recurrence").value,
        milestone_year: (
            milestoneInput.disabled || !milestoneInput.value.trim()
        ) ? null : Number(milestoneInput.value)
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
            const result = await response.json();
            throw new Error(result.error || "Unable to save event");
        }

        eventModal.close();

        await loadEvents();

    } catch (error) {

        console.error(error);
        await familyAlert(error.message || "Event could not be saved.");

    } finally {

        saveButton.disabled = false;
    }
});


// ========================================
// DELETE EVENT
// ========================================

async function deleteEvent(eventId, eventTitle) {

    if (!(await familyConfirm(
        `Delete "${eventTitle}" from your calendar?`,
        {
            title: "Delete Calendar Event?",
            confirmText: "Delete Event"
        }
    ))) {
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
        await familyAlert("Event could not be deleted.");
    }
}


// ========================================
// MONTH NAVIGATION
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
        loadEvents();
    }
);

document.getElementById("next-month").addEventListener(
    "click",
    function() {

        displayedMonth++;

        if (displayedMonth > 11) {
            displayedMonth = 0;
            displayedYear++;
        }

        generateCalendar();
        loadEvents();
    }
);

document.getElementById("today-button").addEventListener(
    "click",
    function() {

        const now = new Date();

        displayedMonth = now.getMonth();
        displayedYear = now.getFullYear();

        generateCalendar();
        loadEvents();
    }
);


// ========================================
// INITIALIZE DASHBOARD
// ========================================

updateClock();
setInterval(updateClock, 1000);

generateCalendar();
renderAgenda();
renderUpcomingEvents();
loadEvents();
