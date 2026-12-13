let mealPhotoRequest = 0;

async function showMealPhoto(meal) {
    const requestId = ++mealPhotoRequest;

    const container = document.querySelector(
        ".surprise-illustration"
    );

    if (!container) return;

    container.replaceChildren();
    container.textContent = "🍽️";

    if (!meal) return;

    try {
        const response = await fetch(
            `/static/meal-images/meal-${meal.id}.json`
        );

        let photo;

        if (response.ok) {
            photo = await response.json();
        } else {

            if (requestId !== mealPhotoRequest) return;

            const result = await fetch(
                `/api/discovery/meals/${meal.id}/photo`,
                { method: "POST" }
            );

            if (!result.ok) return;

            const data = await result.json();

            if (!data.photo) return;

            photo = data.photo;
        }

        if (requestId !== mealPhotoRequest) return;

        const image = document.createElement("img");

        image.className = "meal-photograph";
        image.alt = `Illustrative photograph of ${meal.title}`;

        const credit = document.createElement("div");
        credit.className = "meal-photo-credit";

        credit.textContent =
            `Photo: ${photo.artist || "Unknown"} · `;

        const license = document.createElement("a");
        license.textContent = photo.license;

        if (photo.license_url?.startsWith("https://")) {
            license.href = photo.license_url;
            license.target = "_blank";
            license.rel = "noopener noreferrer";
        }

        credit.appendChild(license);

        const source = document.createElement("a");
        source.textContent = " · Source";

        if (photo.source_url?.startsWith("https://")) {
            source.href = photo.source_url;
            source.target = "_blank";
            source.rel = "noopener noreferrer";
        }

        credit.appendChild(source);

        credit.append(
            " · Resized to WebP · Illustrative photo"
        );

        image.onload = () => {
            if (requestId !== mealPhotoRequest) return;

            container.replaceChildren(image, credit);
        };

        image.src = photo.image_path;

    } catch (error) {
        console.warn("Meal photograph unavailable", error);
    }
}
