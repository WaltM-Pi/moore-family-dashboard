
globalThis.window = globalThis;

require("../static/recipe-quantities.js");
require("../static/recipe-import.js");

const assert = require("node:assert/strict");

let passed = 0;

function test(name, callback) {

    callback();

    passed++;

    console.log(`PASS: ${name}`);
}

const split = window.recipeImport.splitQuantity;
const convert = window.recipeImport.convertMeal;

function amount(raw) {

    const result = split(raw);

    return window.recipeQuantities.parseQuantity(
        result.quantity ?? ""
    );
}

test("Whole number", () => {
    assert.equal(amount("2 lb"), 2);
});

test("Decimal", () => {
    assert.equal(amount("1.5 cups"), 1.5);
});

test("ASCII fraction", () => {
    assert.equal(amount("3/4 tsp"), 0.75);
});

test("Unicode fraction", () => {
    assert.equal(amount("½ tsp"), 0.5);
});

test("Mixed fraction", () => {
    assert.equal(amount("2 1/4 cups"), 2.25);
});

test("Unicode mixed fraction", () => {
    assert.equal(amount("1½ lbs"), 1.5);
});

test("Unit preserved", () => {
    assert.equal(split("2 lbs").unit, "lbs");
});

test("Unknown unit preserved", () => {
    assert.equal(split("1 pinch").unit, "pinch");
});

test("Package description preserved", () => {
    assert.equal(
        split("1 can (15 oz)").unit,
        "can (15 oz)"
    );
});

test("Optional quantity preserved", () => {
    assert.equal(split("to taste").quantity, null);
    assert.equal(split("to taste").unit, "to taste");
});

test("Invalid fraction flagged", () => {
    assert.equal(split("1/0 tsp").review, true);
});

test("Range flagged", () => {
    assert.equal(split("2-3 cups").review, true);
});

test("Blank quantity supported", () => {
    assert.equal(split("").quantity, null);
    assert.equal(split("").review, false);
});

test("Complete meal converted", () => {

    const recipe = convert({
        title: "Turkey Tacos",
        ingredients: [
            {
                name: "Ground turkey",
                quantity: "1½ lbs"
            }
        ]
    });

    assert.equal(recipe.title, "Turkey Tacos");
    assert.equal(recipe.ingredients.length, 1);
    assert.equal(recipe.ingredients[0].unit, "lbs");
});

test("Serving count not guessed", () => {

    const recipe = convert({
        title: "Dinner",
        ingredients: []
    });

    assert.equal(recipe.servings, "");
});

test("Original meal not modified", () => {

    const meal = {
        title: "Dinner",
        ingredients: [
            {
                name: "Turkey",
                quantity: "1 lb"
            }
        ]
    };

    const before = JSON.stringify(meal);

    convert(meal);

    assert.equal(JSON.stringify(meal), before);
});

test("Long measurements preserved in notes", () => {

    const raw = "As much as needed depending on preferred taste";

    const recipe = convert({
        title: "Dinner",
        ingredients: [
            {
                name: "Seasoning",
                quantity: raw
            }
        ]
    });

    assert.ok(recipe.notes.includes(raw));
});

console.log(`\n${passed} JavaScript tests passed.`);
