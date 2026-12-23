// Draws the season of the address, or the one in progress. Verses are only ever set as text.

const main = document.querySelector("main");
const leaveButton = document.querySelector("#leave");
const leaveDialog = document.querySelector("dialog");
let catalog;

function element(tag, properties, ...children) {
  const node = Object.assign(document.createElement(tag), properties);
  node.append(...children);
  return node;
}

/** Position of a season in time, to compare two of them. */
function rank({ year, season }) {
  return year * catalog.cuts.length + catalog.cuts.findIndex((cut) => cut.season === season);
}

/** The season in progress by the clock: the web is only rebuilt when someone leaves a haiku. */
function currentSeason() {
  const format = new Intl.DateTimeFormat("en", {
    timeZone: catalog.timeZone, year: "numeric", month: "numeric", day: "numeric",
  });
  const today = Object.fromEntries(format.formatToParts().map(({ type, value }) => [type, Number(value)]));
  const started = catalog.cuts.findLast(
    ({ month, day }) => month < today.month || (month === today.month && day <= today.day),
  );
  // Before the first cut, the last season of the previous year is still going on.
  return started
    ? { year: today.year, season: started.season }
    : { year: today.year - 1, season: catalog.cuts.at(-1).season };
}

/** The season of `#/<year>/<season>`, also when the address goes on, unless it does not exist yet. */
function seasonInAddress() {
  const [, year, season] = location.hash.match(/^#\/(\d{4})\/([^/]+)/) ?? [];
  if (!catalog.cuts.some((cut) => cut.season === season)) return null;
  const found = { year: Number(year), season };
  return rank(found) <= rank(currentSeason()) ? found : null;
}

function seasonName({ year, season }) {
  const next = String((year + 1) % 100).padStart(2, "0");
  return catalog.cuts.find((cut) => cut.season === season).name.replace("{year}", year).replace("{next}", next);
}

function drawHaiku({ author, verses }) {
  return element("article", {},
    element("p", { className: "verses", dir: "auto" }, verses.join("\n")),
    element("p", { className: "author" }, author),
  );
}

function drawEnd(previous, isEmpty) {
  if (previous) {
    const link = element("a", { href: `#/${previous.year}/${previous.season}`, rel: "prev" }, seasonName(previous));
    return [element("nav", { ariaLabel: "Estación anterior" }, link)];
  }
  return isEmpty ? [] : [element("p", { className: "note" }, "Aquí empieza todo.")];
}

function draw() {
  const season = seasonInAddress() ?? currentSeason();
  const haikus = catalog.seasons.find((other) => rank(other) === rank(season))?.haikus ?? [];
  // The catalog only has seasons with haikus, from the newest to the oldest.
  const previous = catalog.seasons.find((other) => rank(other) < rank(season));
  const name = seasonName(season);

  document.documentElement.dataset.season = season.season;
  document.title = `${name} · Just Relax and Haiku`;
  main.replaceChildren(
    element("h1", { tabIndex: -1 }, name),
    haikus.length
      ? element("div", { className: "haikus" }, ...haikus.map(drawHaiku))
      : element("p", { className: "note" }, "Todavía no hay ningún haiku en esta estación. El primero puede ser el tuyo."),
    ...drawEnd(previous, haikus.length === 0),
  );
}

/** Names of the seasons to choose from, starting with the one in progress: a lifetime of old notebooks. */
function pastSeasonNames() {
  const current = currentSeason();
  const years = Array.from({ length: 100 }, (_, ago) => current.year - ago);
  return years
    .flatMap((year) => catalog.cuts.map(({ season }) => ({ year, season })).reverse())
    .filter((season) => rank(season) <= rank(current))
    .map(seasonName);
}

leaveButton.addEventListener("click", () => {
  const seasons = leaveDialog.querySelector("select");
  const names = pastSeasonNames();
  // Filled again only if the season has changed, to keep what was chosen before closing.
  if (seasons.options[0]?.text !== names[0]) seasons.replaceChildren(...names.map((name) => new Option(name)));
  leaveDialog.showModal();
});

try {
  const response = await fetch("data.json", { cache: "no-cache" });
  if (!response.ok) throw new Error(`data.json: ${response.status}`);
  catalog = await response.json();
  draw();
  leaveButton.hidden = false;
  addEventListener("hashchange", () => {
    draw();
    // Reading goes on from the title of the new season, also with a keyboard or a screen reader.
    main.querySelector("h1").focus({ preventScroll: true });
    scrollTo(0, 0);
  });
} catch (error) {
  console.error(error);
  main.replaceChildren(
    element("p", { className: "note" }, "No he podido abrir los haikus. Prueba a recargar la página dentro de un momento."),
  );
}
