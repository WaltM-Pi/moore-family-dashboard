// ========================================
// MOORE FAMILY HUB - MOBILE CALENDAR
// ========================================

let mobileSelectedDate = formatDate(new Date());

function isMobileCalendar() {
    return document.body.classList.contains("family-mobile");
}

function selectMobileCalendarDate(dateString) {

    mobileSelectedDate = dateString;

    document.querySelectorAll(
        "#calendar-days .calendar-day"
    ).forEach(cell => {

        const selected =
            cell.dataset.date === dateString;

        cell.classList.toggle(
            "mobile-selected-day", selected
        );

        if (isMobileCalendar()) {
            cell.setAttribute(
                "aria-pressed", String(selected)
            );
        }
    });

    renderMobileDayAgenda();
}

function renderMobileDayAgenda() {

    const container = document.getElementById(
        "mobile-day-agenda"
    );

    if (!container) return;

    container.replaceChildren();

    const date = parseDate(mobileSelectedDate);

    const heading = document.createElement("h3");

    heading.textContent =
        date.toLocaleDateString("en-US", {
            weekday: "long",
            month: "long",
            day: "numeric"
        });

    container.appendChild(heading);

    const selectedEvents = events.filter(
        event => event.date === mobileSelectedDate
    );

    if (!selectedEvents.length) {

        const empty = document.createElement("p");

        empty.className = "empty-message";
        empty.textContent = "No events scheduled.";

        container.appendChild(empty);

    } else {

        selectedEvents.forEach(event => {

            container.appendChild(
                createAgendaRow(event)
            );
        });
    }

    const addButton = document.createElement("button");

    addButton.type = "button";
    addButton.className = "mobile-add-event";
    addButton.textContent = "+ Add Event";

    addButton.addEventListener("click", () => {

        openEventModal(
            date.getFullYear(),
            date.getMonth(),
            date.getDate()
        );
    });

    container.appendChild(addButton);
}

function updateMobileCalendarSelection(year, month) {

    const selected = parseDate(mobileSelectedDate);

    if (
        selected.getFullYear() !== year ||
        selected.getMonth() !== month
    ) {

        const today = new Date();

        mobileSelectedDate = formatDate(
            today.getFullYear() === year &&
            today.getMonth() === month
                ? today
                : new Date(year, month, 1)
        );
    }

    selectMobileCalendarDate(mobileSelectedDate);
}

const mobileAgenda = document.createElement("div");

mobileAgenda.id = "mobile-day-agenda";

document.getElementById("calendar-days")
    .after(mobileAgenda);

renderMobileDayAgenda();

