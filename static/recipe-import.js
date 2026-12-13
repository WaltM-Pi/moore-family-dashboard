// ========================================
// MOORE FAMILY HUB - MEAL TO RECIPE IMPORT
// ========================================

(() => {

    const fractions = {
        "½": "1/2",
        "⅓": "1/3",
        "⅔": "2/3",
        "¼": "1/4",
        "¾": "3/4",
        "⅛": "1/8",
        "⅜": "3/8",
        "⅝": "5/8",
        "⅞": "7/8"
    };

    function splitQuantity(raw) {

        const original = String(raw ?? "").trim();

        let text = original;

        for (const [symbol, fraction] of
            Object.entries(fractions)) {

            text = text.replaceAll(
                symbol,
                " " + fraction
            );
        }

        text = text
            .replace(/\s*\/\s*/g, "/")
            .replace(/\s+/g, " ")
            .trim();

        const match = text.match(
            /^(\d+ \d+\/\d+|\d+\/\d+|\d+(?:\.\d+)?|\.\d+)(?:\s+(.+))?$/
        );

        if (match) {

            const amount = match[1];

            const unit = (match[2] || "").trim();

            try {

                window.recipeQuantities.parseQuantity(
                    amount
                );

                if (
                    unit.length <= 40 &&
                    !/^[\d/+\-–—.]/.test(unit) &&
                    !/^(to|or)\s+\d/i.test(unit)
                ) {

                    return {
                        quantity: amount,
                        unit,
                        review: false
                    };
                }

            } catch (error) {

                // Preserve unrecognized quantities
                // for manual review.

            }
        }

        return {
            quantity: null,
            unit: original.length <= 40
                ? original
                : "",
            review: Boolean(original)
        };
    }

    function convertMeal(meal) {

        if (
            !meal ||
            typeof meal.title !== "string" ||
            !Array.isArray(meal.ingredients)
        ) {

            throw new Error("Invalid meal data");
        }

        const review = [];

        const ingredients = meal.ingredients.map(item => {

            const parsed = splitQuantity(item.quantity);

            if (parsed.review) {

                review.push(
                    `${item.name}: ${item.quantity}`
                );
            }

            return {
                name: item.name,
                quantity: parsed.quantity,
                unit: parsed.unit
            };
        });

        const notes = review.length
            ? "Review these imported measurements:\n"
                + review.join("\n")
            : "";

        return {
            title: meal.title,
            category: "Dinner",
            servings: "",
            prep_time: 0,
            cook_time: 0,
            ingredients,
            steps: [],
            notes,
            reviewCount: review.length
        };
    }

    window.recipeImport = {
        splitQuantity,
        convertMeal
    };

    console.log("Meal-to-recipe converter ready.");

})();
