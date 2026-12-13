let discoveryMeals = [];
let discoverySeen = new Set();
let surpriseCurrent = null;
        if (typeof showMealPhoto === 'function') showMealPhoto(null);

const surpriseButton = document.createElement("button");
surpriseButton.type = "button";
surpriseButton.className = "surprise-launch";
surpriseButton.textContent = "✦ Surprise Me";

document.getElementById("meal-title")
    .insertAdjacentElement("afterend", surpriseButton);

const surprisePanel = document.createElement("dialog");
surprisePanel.id = "surprise-panel";

surprisePanel.innerHTML = `
<div class="surprise-content">

    <div class="surprise-header">
        <div>
            <h1>✦ Atlas Meal Discovery</h1>
            <p>Something delicious is waiting.</p>
        </div>
        <button type="button" id="surprise-close">
            Close
        </button>
    </div>

    <div class="discovery-filters">

        <label>Cuisine
            <select id="discovery-cuisine">
                <option>Any</option>
                <option>American</option>
                <option>Italian</option>
                <option>Mexican</option>
                <option>Asian</option>
                <option>Mediterranean</option>
                <option>Indian</option>
                <option>German</option>
            </select>
        </label>

        <label>Protein
            <select id="discovery-protein">
                <option>Any</option>
                <option>Beef</option>
                <option>Turkey</option>
                <option>Pork</option>
                <option>Chicken</option>
                <option>Seafood</option>
                <option>Vegetarian</option>
            </select>
        </label>

        <label>Cooking time
            <select id="discovery-minutes">
                <option value="240">Any time</option>
                <option value="20">20 minutes</option>
                <option value="30">30 minutes</option>
                <option value="45">45 minutes</option>
                <option value="60">60 minutes</option>
                <option value="90">90 minutes</option>
            </select>
        </label>

    </div>

    <div class="surprise-meal-card">

        <div class="surprise-illustration">🍽️</div>

        <p class="surprise-label">
            Atlas's dinner suggestion
        </p>

        <h2 id="surprise-title">Finding dinner...</h2>
        <p id="surprise-description"></p>

        <div class="surprise-stats">

            <div>
                <span>◷</span>
                <strong id="surprise-time"></strong>
                <small>Estimated cooking time</small>
            </div>

            <div>
                <span>♙</span>
                <select id="surprise-servings">
                    ${Array.from(
                        {length: 12},
                        (_, i) =>
                        `<option value="${i+1}"
                        ${i === 2 ? "selected" : ""}>
                        ${i+1} servings</option>`
                    ).join("")}
                </select>
                <small>Family size</small>
            </div>

        </div>

        <button type="button" id="surprise-accept">
            ✓ That sounds good!
        </button>

        <button type="button" id="surprise-next">
            ⤨ Surprise me again
        </button>

        <div class="discovery-feedback">
            <button type="button" id="discovery-favorite">
                ♡ Favorite
            </button>

            <button type="button" id="discovery-exclude">
                Never suggest again
            </button>
        </div>

        <button type="button" id="discovery-generate">
            ✦ Discover 20 new meals
        </button>

        <p id="surprise-counter"></p>
        <p id="discovery-status" role="status"></p>

    </div>

    <p class="surprise-footer">
        Powered by Atlas · Moore Family Hub
    </p>

</div>
`;

document.body.appendChild(surprisePanel);


function discoveryStatus(message) {
    document.getElementById("discovery-status")
        .textContent = message;
}


async function discoveryRequest(url, options = {}) {

    const response = await fetch(url, options);
    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.error || "Request failed");
    }

    return data;
}


async function loadDiscoveryMeals() {

    discoveryMeals = await discoveryRequest(
        "/api/discovery/meals"
    );

}


function getDiscoveryFilters() {

    return {
        cuisine: document.getElementById(
            "discovery-cuisine"
        ).value,

        protein: document.getElementById(
            "discovery-protein"
        ).value,

        minutes: Number(document.getElementById(
            "discovery-minutes"
        ).value)
    };
}


function matchesDiscoveryFilters(meal) {

    const filters = getDiscoveryFilters();

    const cuisine = meal.cuisine.toLowerCase();
    const protein = meal.protein.toLowerCase();

    return (
        (filters.cuisine === "Any" ||
         cuisine.includes(filters.cuisine.toLowerCase())) &&

        (filters.protein === "Any" ||
         protein.includes(filters.protein.toLowerCase())) &&

        meal.cooking_minutes <= filters.minutes
    );
}


function nextSurpriseMeal() {

    const eligible = discoveryMeals.filter(
        matchesDiscoveryFilters
    );

    let available = eligible.filter(
        meal => !discoverySeen.has(meal.id)
    );

    if (!available.length && eligible.length) {

        discoverySeen.clear();

        available = eligible.filter(
            meal => meal.id !== surpriseCurrent?.id
        );

        if (!available.length) {
            available = eligible;
        }
    }

    const controls = [
        "surprise-accept",
        "surprise-next",
        "discovery-favorite",
        "discovery-exclude"
    ];

    controls.forEach(id => {
        document.getElementById(id).disabled =
            !available.length;
    });

    if (!available.length) {

        surpriseCurrent = null;
        if (typeof showMealPhoto === 'function') showMealPhoto(null);

        document.getElementById("surprise-title")
            .textContent = "No matching meals yet";

        document.getElementById("surprise-description")
            .textContent =
            "Discover new meals or change your filters.";

        document.getElementById("surprise-time")
            .textContent = "—";

        document.getElementById("surprise-counter")
            .textContent = "0 matching meals";

        return;
    }

    const weighted = available.flatMap(
        meal => meal.favorite
            ? [meal, meal, meal]
            : [meal]
    );

    surpriseCurrent = weighted[
        Math.floor(Math.random() * weighted.length)
    ];

    discoverySeen.add(surpriseCurrent.id);
    showMealPhoto(surpriseCurrent);

    document.getElementById("surprise-title")
        .textContent = surpriseCurrent.title;

    document.getElementById("surprise-description")
        .textContent = surpriseCurrent.description;

    document.getElementById("surprise-time")
        .textContent =
        `${surpriseCurrent.cooking_minutes} min`;

    document.getElementById("discovery-favorite")
        .textContent = surpriseCurrent.favorite
            ? "♥ Favorited"
            : "♡ Favorite";

    document.getElementById("surprise-counter")
        .textContent =
        `${eligible.length} matching meals · ` +
        `${discoveryMeals.length} in your library`;

}


async function sendDiscoveryFeedback(meal, action) {

    if (!meal) return;

    await discoveryRequest(
        `/api/discovery/meals/${meal.id}/feedback`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({action})
        }
    );
}


surpriseButton.addEventListener("click", async () => {

    hideKeyboard();

    document.getElementById("surprise-servings").value =
        document.getElementById("ai-servings").value;

    surprisePanel.showModal();

    try {
        await loadDiscoveryMeals();
        nextSurpriseMeal();
        discoveryStatus("");
    } catch (error) {
        discoveryStatus(error.message);
    }
});


document.getElementById("surprise-close")
    .addEventListener("click", () => {
        surprisePanel.close();
    });


document.getElementById("surprise-next")
    .addEventListener("click", async () => {

        const previous = surpriseCurrent;

        nextSurpriseMeal();

        try {
            await sendDiscoveryFeedback(previous, "skip");
        } catch (error) {
            discoveryStatus(error.message);
        }
    });


document.getElementById("discovery-favorite")
    .addEventListener("click", async () => {

        const meal = surpriseCurrent;

        if (!meal) return;

        try {

            await sendDiscoveryFeedback(meal, "favorite");

            meal.favorite = 1;

            if (surpriseCurrent === meal) {
                document.getElementById("discovery-favorite")
                    .textContent = "♥ Favorited";
            }

            discoveryStatus("Saved as a family favorite.");

        } catch (error) {
            discoveryStatus(error.message);
        }
    });


document.getElementById("discovery-exclude")
    .addEventListener("click", async () => {

        const meal = surpriseCurrent;

        if (!meal) return;

        try {

            await sendDiscoveryFeedback(meal, "exclude");

            discoveryMeals = discoveryMeals.filter(
                item => item.id !== meal.id
            );

            nextSurpriseMeal();

            discoveryStatus(
                "Meal removed from future suggestions."
            );

        } catch (error) {
            discoveryStatus(error.message);
        }
    });


document.getElementById("discovery-generate")
    .addEventListener("click", async () => {

        const button = document.getElementById(
            "discovery-generate"
        );

        button.disabled = true;

        discoveryStatus(
            "Atlas is discovering new dinners. Please wait..."
        );

        try {

            const result = await discoveryRequest(
                "/api/discovery/generate",
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(
                        getDiscoveryFilters()
                    )
                }
            );

            await loadDiscoveryMeals();

            if (surprisePanel.open) {
                nextSurpriseMeal();
            }

            discoveryStatus(
                `${result.added} new meals added! ` +
                `${result.total} total stored.`
            );

        } catch (error) {
            discoveryStatus(error.message);
        } finally {
            button.disabled = false;
        }
    });


document.getElementById("surprise-accept")
    .addEventListener("click", async () => {

        const meal = surpriseCurrent;

        if (!meal) return;

        const generateButton = document.getElementById(
            "generate-recipe"
        );

        if (generateButton.disabled) {
            discoveryStatus("Atlas is already working.");
            return;
        }

        const existingTitle = document.getElementById(
            "meal-title"
        ).value.trim();

        if (existingTitle && existingTitle !== meal.title) {
            if (!(await familyConfirm(
                "Replace the current meal draft?",
                {
                    title: "Replace Meal Draft?",
                    confirmText: "Replace Meal",
                    type: "info"
                }
            ))) {
                return;
            }
        }

        document.getElementById("meal-title").value =
            meal.title;

        document.getElementById("ai-servings").value =
            document.getElementById(
                "surprise-servings"
            ).value;

        sendDiscoveryFeedback(meal, "accept")
            .catch(console.error);

        surprisePanel.close();

        generateButton.click();
    });


[
    "discovery-cuisine",
    "discovery-protein",
    "discovery-minutes"
].forEach(id => {

    document.getElementById(id)
        .addEventListener("change", () => {
            discoverySeen.clear();
            nextSurpriseMeal();
        });
});
