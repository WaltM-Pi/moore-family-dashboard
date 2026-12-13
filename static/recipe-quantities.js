// ========================================
// MOORE FAMILY HUB - RECIPE QUANTITY INPUT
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

    function parseQuantity(raw) {

        let text = String(raw).trim();

        if (!text) return null;

        for (const [symbol, fraction] of
            Object.entries(fractions)) {

            text = text.replaceAll(
                symbol,
                " " + fraction
            );
        }

        text = text
            .replace(/\s+/g, " ")
            .replace(/\s*\/\s*/g, "/")
            .trim();

        let amount;

        if (/^(?:\d+(?:\.\d+)?|\.\d+)$/.test(text)) {

            amount = Number(text);

        } else if (
            /^(?:\d+ )?\d+\/\d+$/.test(text)
        ) {

            amount = 0;

            for (const part of text.split(" ")) {

                if (part.includes("/")) {

                    const [numerator, denominator] =
                        part.split("/").map(Number);

                    if (denominator === 0) {

                        throw new Error(
                            "A fraction cannot divide by zero."
                        );
                    }

                    amount += numerator / denominator;

                } else {

                    amount += Number(part);
                }
            }

        } else {

            throw new Error(
                "Enter a number or fraction, such as 1/2 or 1 1/2."
            );
        }

        if (
            !Number.isFinite(amount) ||
            amount <= 0 ||
            amount > 1000000
        ) {

            throw new Error(
                "Enter a positive quantity up to 1,000,000."
            );
        }

        return amount;
    }

    window.recipeQuantities = {
        parseQuantity
    };

    console.log("Recipe fraction input ready.");

})();
