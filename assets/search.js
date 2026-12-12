// All filtering is local to this page and resets on navigation.
const controls = document.querySelector("#search-controls");
const results = document.querySelector("#results");
const cards = [...document.querySelectorAll("[data-article]")];
const query = document.querySelector("#search");
const dateFrom = document.querySelector("#date-from");
const filters = [...document.querySelectorAll("[data-filter]")];
const fold = (text) => text.normalize("NFKC").toLocaleLowerCase(document.documentElement.lang);
const indexed = cards.map((card) => ({card, text: fold(card.textContent)}));

function filterArticles() {
  const terms = fold(query.value.trim()).split(/\s+/).filter(Boolean);
  let visible = 0;
  for (const {card, text} of indexed) {
    const matchesText = terms.every((term) => text.includes(term));
    const matchesFilters = filters.every(({value, dataset}) => !value || card.dataset[dataset.filter] === value);
    const matchesDate = !dateFrom.value || card.dataset.date >= dateFrom.value;
    card.hidden = !(matchesText && matchesFilters && matchesDate);
    visible += Number(!card.hidden);
  }
  results.querySelector("[data-total]").textContent = String(visible);
}

if (controls && results) {
  controls.hidden = false;
  results.hidden = false;
  controls.addEventListener("input", filterArticles);
  document.querySelector("#reset").addEventListener("click", () => {
    query.value = "";
    dateFrom.value = "";
    for (const filter of filters) filter.value = "";
    filterArticles();
    query.focus();
  });
  filterArticles();
}
