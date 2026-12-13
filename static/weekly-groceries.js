const weeklyGroceryBar = document.createElement("div");

weeklyGroceryBar.className = "weekly-grocery-bar";

weeklyGroceryBar.innerHTML = `
    <div class="weekly-grocery-heading">
        <h3>Weekly Shopping</h3>
        <p>Plan your meals. Build your shopping list.</p>
    </div>

    <button type="button" id="transfer-entire-week">
        🛒 Add Entire Week to Groceries
    </button>

    <div id="weekly-grocery-status" role="status"></div>
`;

document.getElementById("meal-week-grid").before(
    weeklyGroceryBar
);

const weeklyTransferButton = document.getElementById(
    "transfer-entire-week"
);

const weeklyGroceryStatus = document.getElementById(
    "weekly-grocery-status"
);

weeklyTransferButton.addEventListener("click", async () => {

    const start = mealDateString(mealWeek);

    weeklyTransferButton.disabled = true;
    weeklyTransferButton.textContent = "Preparing grocery list...";

    weeklyGroceryStatus.textContent = "";
    weeklyGroceryStatus.className = "";

    try {

        const result = await mealRequest(
            "/api/meals/weekly-groceries",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ start })
            }
        );

        await loadList("grocery");
        await loadMeals();

        if (start !== mealDateString(mealWeek)) {
            return;
        }

        if (result.ingredient_count === 0) {

            weeklyGroceryStatus.textContent =
                "No meal ingredients planned for this week.";

        } else if (result.added === 0) {

            weeklyGroceryStatus.textContent =
                "✓ All weekly ingredients already transferred.";

            weeklyGroceryStatus.className = "weekly-success";

        } else {

            weeklyGroceryStatus.textContent =
                `✓ ${result.added} ingredients transferred from ` +
                `${result.meal_count} planned meals. ` +
                `${result.merged} combined with existing groceries. ` +
                `${result.skipped} already transferred.`;

            weeklyGroceryStatus.className = "weekly-success";
        }

    } catch (error) {

        weeklyGroceryStatus.textContent = error.message;
        weeklyGroceryStatus.className = "weekly-error";

    } finally {

        weeklyTransferButton.disabled = false;

        weeklyTransferButton.textContent =
            "🛒 Add Entire Week to Groceries";
    }
});

[
    "previous-meal-week",
    "next-meal-week",
    "current-meal-week",
    "close-meal-panel"
].forEach(id => {

    document.getElementById(id).addEventListener("click", () => {
        weeklyGroceryStatus.textContent = "";
        weeklyGroceryStatus.className = "";
    });
});
