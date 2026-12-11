// What a project has to read: its documents, the reports its audits left, one document,
// and what one of its agents is doing now. Drawn with what `page.js` holds.

// The documents of the project, by the folder of `docs` each is in.
function documents(data) {
  where.textContent = `${data.files.length} documents`;
  const folders = new Map();
  for (const path of data.files) {
    const [, folder, name] = /^docs\/(?:(.*)\/)?([^/]+)\.md$/.exec(path);
    folders.set(folder || "", [...(folders.get(folder || "") || []), { path, name }]);
  }
  if (!data.files.length) return [empty("This project has no documents under docs/.")];
  return [...folders].map(([folder, files]) => [
    h("h2", {}, folder || "docs"),
    h("div", { class: "card" }, files.map((file) =>
      h("a", { class: "row plain", href: inside(`/doc/${file.path}`) }, file.name))),
  ]);
}

// The reports the audits left, by the day each was made, the latest first.
function audits(data) {
  const reports = data.days.flatMap((day) => day.reports);
  where.textContent = `${reports.length} audit reports`;
  if (!reports.length) return [empty("No audit has left a report yet.")];
  const long = { weekday: "long", day: "numeric", month: "long", year: "numeric" };
  return data.days.map((day) => [
    h("h2", {}, new Date(`${day.day}T12:00`).toLocaleDateString(undefined, long)),
    h("div", { class: "card" }, day.reports.map((one) =>
      h("a", { class: "row plain", href: inside(`/doc/${one.path}`) }, one.name))),
  ]);
}

// A link to another document is written `#/doc/...` by `markdown.js`, which knows of no
// project: here it is kept inside this one.
const led = (attrs) => (attrs.href && attrs.href.startsWith("#/doc/")
  ? { ...attrs, href: inside(attrs.href.slice(1)) } : attrs);

const built = (node) => (typeof node === "string" ? node
  : h(node.tag, led(node.attrs), node.children.map(built)));

function documentPage(data) {
  where.textContent = data.path;
  return [h("article", { class: "doc card" }, markdown(data.text, data.path).map(built))];
}

// The last lines an agent wrote while working, as they were written.
function work(data) {
  where.textContent = `${data.agent} on ${data.computer}`;
  return [data.lines ? h("pre", { class: "tail card" }, data.lines)
    : empty("It has written nothing yet.")];
}

// All an agent wrote in one job, as it was written.
function done(data) {
  where.textContent = `${data.agent} at ${data.step} on ${data.computer}`;
  return [h("div", { class: "meta" }, h("span", {}, "a job of ", link(data.ticket))),
    h("pre", { class: "tail card" }, data.work)];
}
