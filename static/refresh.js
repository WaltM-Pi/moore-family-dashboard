// ========================================
// AUTOMATIC WEATHER REFRESH
// ========================================

async function refreshWeather() {
    try {
        const response = await fetch("/api/weather");

        if (!response.ok) {
            throw new Error("Weather request failed");
        }

        const weather = await response.json();

        document.getElementById("temperature")
            .textContent = `${weather.temperature_2m}°F`;

        document.querySelector(".feels-like")
            .textContent =
                `Feels like ${weather.apparent_temperature}°F`;

        const stats = document.querySelectorAll(
            ".weather-stat h3"
        );

        stats[0].textContent =
            `${weather.relative_humidity_2m}%`;

        stats[1].textContent =
            `${weather.wind_speed_10m} mph`;

        stats[2].textContent =
            `${weather.pressure_msl} hPa`;

        console.log("Weather refreshed.");

    } catch (error) {
        console.error("Weather refresh failed:", error);
    }
}


// ========================================
// AUTOMATIC DASHBOARD REFRESH
// ========================================

let dashboardRefreshing = false;

async function refreshDashboard() {

    if (dashboardRefreshing) return;
    if (document.querySelector("dialog[open]")) return;
    if (document.querySelector(".keyboard-open")) return;
    if (document.querySelector(".list-form :disabled")) return;
    if (document.querySelector(".list-items :disabled")) return;

    dashboardRefreshing = true;

    try {
        const response = await fetch("/api/events");

        if (response.ok) {
            events = await response.json();

            generateCalendar();
            renderAgenda();
            renderUpcomingEvents();
        }

        await loadList("todo");
        await loadList("grocery");
        if (typeof loadMeals === "function") {
            await loadMeals();
        }


        console.log("Dashboard refreshed.");

    } catch (error) {
        console.error("Dashboard refresh failed:", error);

    } finally {
        dashboardRefreshing = false;
    }
}


// ========================================
// REFRESH INTERVALS
// ========================================

setInterval(refreshWeather, 600000);
setInterval(refreshDashboard, 30000);

console.log("Automatic refresh initialized.");
