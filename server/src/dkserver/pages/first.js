// What runs before the rest of the page is there.

// The theme the reader chose or, until they do, the one their computer prefers: set now, so
// that the page never shows the other one for a moment.
const night = matchMedia("(prefers-color-scheme: dark)");

function dress() {
  let chosen = null;
  try {
    chosen = JSON.parse(localStorage.getItem("theme"));
  } catch { /* a private window keeps nothing */ }
  document.documentElement.dataset.theme = chosen || (night.matches ? "dark" : "light");
}

dress();
night.addEventListener("change", dress);

// A browser drops what it is fetching when the networks of its computer change, as they do
// whenever a container starts there: without one of its parts the page stayed blank. It does
// without its letters, which some readers have their browser refuse.
addEventListener("error", ({ target }) => {
  const needed = target.localName === "script" || target.rel === "stylesheet";
  if (needed) setTimeout(() => location.reload(), 1000);
}, true);
