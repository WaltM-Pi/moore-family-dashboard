(() => {

    const weekdays = [
        "Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"
    ];

    window.createChoreEditorV2 = function(
        item, onSave, onCancel
    ) {

        const form = document.createElement("form");

        form.className = "tv-editor";

        form.innerHTML = `
            <h2></h2>

            <label>Chore name
                <input name="title" maxlength="200" required>
            </label>

            <label>Category
                <input name="category" maxlength="60" required>
            </label>

            <label>Frequency
                <select name="frequency">
                    <option value="daily">Every day</option>
                    <option value="weekly">Weekly</option>
                    <option value="monthly">Monthly</option>
                    <option value="quarterly">Quarterly</option>
                </select>
            </label>

            <label data-schedule="weekly">Weekday
                <select name="weekday"></select>
            </label>

            <label data-schedule="monthly quarterly">
                Day of month
                <input name="month_day" type="number"
                       min="1" max="31" required>
            </label>

            <label data-schedule="quarterly">
                Month within each quarter
                <select name="quarter_month">
                    <option value="1">First month</option>
                    <option value="2">Second month</option>
                    <option value="3">Third month</option>
                </select>
            </label>

            <label>Assigned to
                <select name="assigned_to">
                    <option>Either</option>
                    <option>Walter</option>
                    <option>Lily</option>
                </select>
            </label>

            <label>Estimated minutes
                <input name="estimated_minutes" type="number"
                       min="1" max="480" required>
            </label>

            <label>Reminder time (optional)
                <input name="reminder_time" type="time">
            </label>

            <small>
                Reminder delivery will be enabled with
                the upcoming notification upgrade.
            </small>

            <label class="tv-check-field">
                <input name="maintenance_check" type="checkbox">
                Maintenance inspection only
            </label>

            <label class="tv-check-field">
                <input name="enabled" type="checkbox">
                Routine enabled
            </label>

            <p class="tv-editor-note">
                Schedule changes to existing routines take
                effect tomorrow. Disabling or changing the
                schedule skips outstanding occurrences.
                Completed history is preserved.
            </p>

            <div class="tv-editor-actions">
                <button type="submit">Save routine</button>
                <button type="button"
                        data-cancel>Cancel</button>
            </div>
        `;

        const fields = form.elements;

        form.querySelector("h2").textContent =
            item ? "Edit recurring chore" : "Add recurring chore";

        weekdays.forEach((day, index) => {

            const option = document.createElement("option");

            option.value = String(index);
            option.textContent = day;

            fields.weekday.appendChild(option);
        });

        const defaults = {
            title: "",
            category: "Cleaning",
            frequency: "weekly",
            weekday: 0,
            month_day: 1,
            quarter_month: 1,
            assigned_to: "Either",
            estimated_minutes: 10,
            reminder_time: "",
            maintenance_check: false,
            enabled: true
        };

        const values = {...defaults, ...item};

        for (const key of Object.keys(defaults)) {

            if (fields[key].type === "checkbox") {

                fields[key].checked = Boolean(values[key]);

            } else {

                fields[key].value = values[key] ?? "";
            }
        }

        function showScheduleFields() {

            const frequency = fields.frequency.value;

            form.querySelectorAll("[data-schedule]")
                .forEach(label => {

                    const visible = label.dataset.schedule
                        .split(" ")
                        .includes(frequency);

                    label.hidden = !visible;

                    label.querySelector("input, select")
                        .disabled = !visible;
                });
        }

        fields.frequency.onchange = showScheduleFields;

        showScheduleFields();

        form.onsubmit = event => {

            event.preventDefault();

            onSave({
                title: fields.title.value.trim(),
                category: fields.category.value.trim(),
                frequency: fields.frequency.value,
                weekday: Number(fields.weekday.value),
                month_day: Number(fields.month_day.value),
                quarter_month: Number(
                    fields.quarter_month.value
                ),
                assigned_to: fields.assigned_to.value,
                estimated_minutes: Number(
                    fields.estimated_minutes.value
                ),
                reminder_time:
                    fields.reminder_time.value || null,
                maintenance_check:
                    fields.maintenance_check.checked,
                enabled: fields.enabled.checked
            });
        };

        form.querySelector("[data-cancel]").onclick =
            onCancel;

        return form;
    };

})();
