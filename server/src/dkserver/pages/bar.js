// The bar at the top: which projects are shown, or the project the reader is in and its pages;
// when the page last heard from the server, the theme, and the way to lock.
import { to } from "./address.js";
import { h } from "./draw.js";
import { server, unlock } from "./server.js";
import { changed, pick, pickAll, picked } from "./state.js";
import { about } from "./steps.js";
import { capital, count, hour, remember } from "./words.js";

export const howFar = ({ done, total }) => `${done} of ${total} done`;
export const gauge = ({ done, total }) =>
  h("span", { class: "gauge" }, h("i", { style: `width: ${total ? 100 * done / total : 0}%` }));

const waiting = (yours) => (yours ? `${count(yours, "ticket waits", "tickets wait")} for you`
  : "Nothing waits for you");
const waitingIn = (projects) => projects.reduce((sum, one) => sum + about(one).yours, 0);

function filterKey(one, projects) {
  const { yours } = about(one), says = `${one.name}. ${waiting(yours)}. ${howFar(one)}`;
  return h("button", { "data-key": `show/${one.id}`, "aria-pressed": String(picked.has(one.id)),
    "aria-label": says, title: says, onclick: () => pick(one.id, projects.map(({ id }) => id)) },
  h("span", { class: "cut" }, one.name), yours > 0 && h("b", null, yours), gauge(one));
}

const filter = (projects) => h("div", { "class": "joined projects", role: "group",
  "aria-label": "Projects on the page" },
projects.length > 1 && [
  h("button", { "data-key": "show/all", "aria-pressed": String(!picked.size), onclick: pickAll },
    "All projects"),
  projects.map((one) => filterKey(one, projects))]);

function place(project, projects) {
  const all = waitingIn(projects);
  return [
    h("div", { class: "place" },
      h("a", { href: to.all, "data-key": "show/all", title: `${waiting(all)} in all projects` },
        "All projects", all > 0 && [" ", h("b", null, all)]),
      h("span", null, "/"),
      h("h1", { class: "cut", title: project.name }, project.name)),
    h("span", { class: "far" }, howFar(project)), gauge(project)];
}

// The pages there are: of a project, or of all of them. A page is chosen also while one of its
// own is read, as a document is.
function pages(project, page, projects) {
  const id = project?.id, sum = projects.reduce((all, one) => all + one.lessons, 0);
  const lead = (name, href, words, figure) => h("a", { href, "data-key": `page/${name}`,
    "aria-current": name === page && "page" },
  words, figure > 0 && [" ", h("small", null, figure)]);
  return h("nav", { "class": "pages", "aria-label": project ? project.name : "All projects" },
    lead("board", project ? to.project(id) : to.all, "Board"),
    lead("lessons", to.lessons(id), "Lessons", project ? project.lessons : sum),
    project && [lead("docs", to.docs(id), "Documentation"),
      lead("audits", to.audits(id), "Audits")]);
}

const PART_OF = { doc: "docs", work: "", job: "" };

function setTheme(name) {
  document.documentElement.dataset.theme = name;
  remember("theme", name);
  changed();
}

const themes = () => h("div", { "class": "joined", role: "group", "aria-label": "Theme" },
  ["light", "dark"].map((name) => h("button", { "data-key": `theme/${name}`,
    "aria-pressed": String(document.documentElement.dataset.theme === name),
    onclick: () => setTheme(name) }, capital(name))));

// That what is shown may be old, wherever the reader is.
export const lost = () => server.lost && h("span", { "class": "lost", role: "status" },
  `Not answering${server.at ? ` since ${hour(server.at)}` : ""}`);
const fresh = () => h("span", { class: "fresh" },
  lost() || (server.at && `Up to date ${hour(server.at)}`));

// `projects` are all there are, or null while the page is locked.
export const bar = (projects, inside, page) => h("header", { id: "bar" },
  h(inside ? "p" : "h1", { class: "name" }, h("a", { href: to.all, "data-key": "name" }, "DevKit")),
  projects && [
    inside ? place(inside, projects) : filter(projects),
    pages(inside, PART_OF[page] ?? page, projects),
    fresh()],
  themes(),
  projects && h("button", { "class": "boxed", "data-key": "lock", onclick: () => unlock("") },
    "Lock"));

// The window's, by which its tab is found among others: `what` is read there, if not the board.
export const titleOf = (projects, inside, what) => {
  const waits = waitingIn(inside ? [inside] : projects);
  return `${waits ? `(${waits}) ` : ""}${what && `${what} – `}${inside ? inside.name : "DevKit"}`;
};
