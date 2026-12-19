"use strict";

// Filtering runs on this page only. The selection is kept in the address so it can be shared.
const controls = document.querySelector("#search-controls");
const results = document.querySelector("#results");
const nothing = document.querySelector("#no-results");
const query = document.querySelector("#search");
const dateFrom = document.querySelector("#date-from");
const filters = [...document.querySelectorAll("[data-filter]")];
const fold = (text) => text.normalize("NFKC").toLocaleLowerCase(document.documentElement.lang);
const indexed = [...document.querySelectorAll("[data-article]")].map((card) => ({ card, text: fold(card.textContent) }));
const total = results.querySelector("[data-total]");
const digits = new Intl.NumberFormat(total.dataset.digits);

function filterArticles() {
    const terms = fold(query.value.trim()).split(/\s+/).filter(Boolean);
    let visible = 0;
    for (const { card, text } of indexed) {
        const matches = terms.every((term) => text.includes(term))
            && filters.every(({ value, dataset }) => !value || card.dataset[dataset.filter] === value)
            && (!dateFrom.value || card.dataset.date >= dateFrom.value);
        card.hidden = !matches;
        visible += Number(matches);
    }
    total.textContent = digits.format(visible);
    nothing.hidden = visible > 0;
}

function update() {
    filterArticles();
    const selection = new URLSearchParams();
    for (const field of [query, ...filters, dateFrom]) {
        if (field.value.trim()) selection.set(field.name, field.value.trim());
    }
    const search = selection.toString();
    history.replaceState(null, "", location.pathname + (search ? `?${search}` : ""));
}

const requested = new URLSearchParams(location.search);
for (const field of [query, ...filters, dateFrom]) field.value = requested.get(field.name) ?? "";
controls.hidden = false;
results.hidden = false;
controls.addEventListener("input", update);
document.querySelector("#reset").addEventListener("click", () => {
    for (const field of [query, ...filters, dateFrom]) field.value = "";
    update();
    query.focus();
});
filterArticles();
// The browser moves focus to the fragment target first, so wait for the load to finish.
if (location.hash === "#search-panel") addEventListener("load", () => requestAnimationFrame(() => query.focus({ preventScroll: true })));
