(function () {

    const agenda = document.querySelector(".card.agenda");
    const upcoming = document.querySelector(".card.upcoming");

    if (!agenda || !upcoming) {
        console.error("Calendar widgets not found");
        return;
    }

    const strip = document.createElement("div");
    strip.className = "calendar-agenda-strip";

    agenda.before(strip);
    strip.append(agenda, upcoming);

    function createExpandableAgenda(
        card, title, contentId, type
    ) {

        const content = document.getElementById(contentId);

        if (!content) return;

        const dateLabel = card.querySelector("#agenda-date");

        const panel = document.createElement("dialog");

        panel.id = `${type}-expanded-panel`;
        panel.className =
            "widget-panel agenda-expanded-panel";

        panel.setAttribute("aria-label", title);

        const header = document.createElement("div");
        header.className = "agenda-expanded-header";

        const heading = document.createElement("h2");
        heading.textContent = title;

        const close = document.createElement("button");
        close.type = "button";
        close.textContent = "Close";

        close.addEventListener("click", () => {
            panel.close();
        });

        header.append(heading, close);
        panel.appendChild(header);

        if (dateLabel) {
            panel.appendChild(dateLabel);
        }

        if (type === "upcoming") {

            const description = document.createElement("p");

            description.className = "agenda-panel-description";
            description.textContent = "Events over the next year";

            panel.appendChild(description);
        }

        content.classList.add("agenda-expanded-events");

        panel.appendChild(content);
        document.body.appendChild(panel);

        card.classList.add(
            "agenda-preview-card",
            `${type}-preview-card`
        );

        const button = document.createElement("button");

        button.type = "button";
        button.className = "agenda-preview-button";

        button.setAttribute("aria-haspopup", "dialog");
        button.setAttribute("aria-controls", panel.id);

        button.innerHTML = `
            <div class="agenda-preview-heading">
                <h2></h2>
                <span aria-hidden="true">⤢</span>
            </div>
            <div class="agenda-preview-count"></div>
            <div class="agenda-preview-items"></div>
        `;

        button.querySelector("h2").textContent = title;

        card.replaceChildren(button);

        const count = button.querySelector(
            ".agenda-preview-count"
        );

        const preview = button.querySelector(
            ".agenda-preview-items"
        );

        function refreshPreview() {

            const rows = Array.from(
                content.querySelectorAll(".agenda-row")
            );

            count.textContent = type === "agenda"
                ? `${rows.length} events today`
                : `${rows.length} upcoming events`;

            preview.replaceChildren();

            if (!rows.length) {

                const empty = document.createElement("p");

                empty.textContent = "Nothing scheduled";

                preview.appendChild(empty);

                return;
            }

            for (const row of rows.slice(0, 2)) {

                const title = row.querySelector(
                    ".agenda-event-info h3"
                )?.textContent || "";

                const details = row.querySelector(
                    ".agenda-event-info p"
                )?.textContent || "";

                const date = row.querySelector(
                    ".event-date-badge"
                );

                const line = document.createElement("p");

                let prefix = "";

                if (type === "upcoming" && date) {

                    prefix = [
                        date.querySelector("span")?.textContent,
                        date.querySelector("strong")?.textContent
                    ].filter(Boolean).join(" ");

                } else {

                    prefix = details.split(" · ")[0];
                }

                line.textContent = prefix
                    ? `${prefix} · ${title}`
                    : title;

                line.title = line.textContent;

                preview.appendChild(line);
            }
        }

        const observer = new MutationObserver(
            refreshPreview
        );

        observer.observe(content, {
            childList: true,
            subtree: true,
            characterData: true
        });

        button.addEventListener("click", () => {

            if (!panel.open) {

                panel.showModal();
                content.scrollTop = 0;
            }
        });

        panel.addEventListener("close", () => {
            button.focus();
        });

        refreshPreview();
    }

    createExpandableAgenda(
        agenda,
        "Today's Agenda",
        "agenda-events",
        "agenda"
    );

    createExpandableAgenda(
        upcoming,
        "Upcoming Events",
        "upcoming-events",
        "upcoming"
    );

})();
