const groceryCategoryOrder = [
    "Vegetables",
    "Fruit",
    "Meat and poultry",
    "Seafood",
    "Dairy and eggs",
    "Bread and tortillas",
    "Grains and pasta",
    "Beans and legumes",
    "Canned and jarred goods",
    "Sauces and condiments",
    "Oils and vinegars",
    "Herbs and spices",
    "Baking",
    "Nuts and seeds",
    "Frozen foods",
    "Other",
    "Completed"
];

const groceryCategoryIcons = [
    "🥦", "🍎", "🥩", "🐟",
    "🥛", "🍞", "🍝", "🫘",
    "🥫", "🍯", "🫒", "🌿",
    "🧁", "🥜", "🧊", "🛒", "✓"
];

const groceryCategoryColors = [
    "#e5f0e6", "#f8e3d5", "#f5deda",
    "#dcebf4", "#e5eff8", "#f8edda",
    "#f3e8d5", "#e9e2d7", "#eee4f7",
    "#f4e2ce", "#e8ecd4", "#e1eadb",
    "#f5e2ec", "#ede1d2", "#dceaf8",
    "#ece8f0", "#e5f0e6"
];

const collapsedGroceryCategories = new Set([
    "Completed"
]);

function groupGroceryRows(container, items) {

    const rows = Array.from(container.children);

    const groups = new Map();

    items.forEach((item, index) => {

        const category = item.completed === 1
            ? "Completed"
            : groceryCategoryOrder.includes(item.category)
                ? item.category
                : "Other";

        if (!groups.has(category)) {
            groups.set(category, []);
        }

        if (rows[index]) {
            groups.get(category).push(rows[index]);
        }

    });

    container.replaceChildren();

    groceryCategoryOrder.forEach((category, index) => {

        const members = groups.get(category);

        if (!members || !members.length) {
            return;
        }

        const section = document.createElement("details");

        section.className = "grocery-category";

        section.style.backgroundColor =
            groceryCategoryColors[index];

        section.open =
            !collapsedGroceryCategories.has(category);

        const header = document.createElement("summary");

        header.className = "grocery-category-header";

        const heading = document.createElement("span");

        heading.textContent =
            `${groceryCategoryIcons[index]} ${category}`;

        const count = document.createElement("span");

        count.className = "grocery-category-count";

        count.textContent = members.length;

        header.append(heading, count);

        const body = document.createElement("div");

        body.className = "grocery-category-body";

        members.forEach(row => body.appendChild(row));

        section.append(header, body);

        section.addEventListener("toggle", () => {

            if (section.open) {
                collapsedGroceryCategories.delete(category);
            } else {
                collapsedGroceryCategories.add(category);
            }

        });

        container.appendChild(section);

    });

}
