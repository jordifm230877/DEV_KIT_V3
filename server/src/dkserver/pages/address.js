// Where the reader is, as the address of the page tells it: `#/` is every project and `#/p/ID`
// one of them, each with its board and its other pages. `#/p/ID/ticket/N`, `#/p/ID/epic/NAME`
// and `#/p/ID/new`, an epic to begin, are papers: they lie over the page the reader came from, or over their project's board.

const written = encodeURIComponent;
const within = (id, ...rest) => `#/p/${[id, ...rest].map(written).join("/")}`;
const path = (text) => text.split("/").map(written).join("/");

export const to = {
  all: "#/",
  project: (id) => within(id),
  lessons: (id) => (id ? within(id, "lessons") : "#/lessons"),
  docs: (id) => within(id, "docs"),
  audits: (id) => within(id, "audits"),
  doc: (id, file) => `${within(id, "doc")}/${path(file)}`,
  work: (id, computer, agent) => within(id, "work", computer, agent),
  job: (id, number) => within(id, "job", number),
  ticket: (id, number) => within(id, "ticket", number),
  epic: (id, name) => within(id, "epic", name),
  begin: (id) => within(id, "new"),
};

const PAPERS = ["ticket", "epic", "new"];
const PAGES = ["lessons", "docs", "audits", "doc", "work", "job"];

export function decoded(text) {
  try {
    return decodeURIComponent(text);
  } catch {
    return text; // nobody wrote it with this page
  }
}

// What an address names: a `project`, or "" for all; there a `page`, with what it is `of`; or
// a `paper`, "ticket", "epic" or "new", with which.
export function named(hash) {
  const [, first, ...parts] = hash.split("/");
  const inside = first === "p";
  const [project, what, ...rest] = inside ? parts.map(decoded) : ["", first];
  const about = { project, page: "board", of: rest.join("/"), paper: "" };
  if (inside && PAPERS.includes(what)) return { ...about, paper: what };
  if (PAGES.includes(what) && (inside || what === "lessons")) return { ...about, page: what };
  return about;
}

// Which page lies behind a paper is kept with the paper's place in the browser's history, so
// that going back to it, or loading it again, finds the same one there.
let last = "";
export function here() {
  const at = named(location.hash);
  if (!at.paper) {
    last = location.hash || to.all;
    return { ...at, behind: last };
  }
  const behind = history.state?.behind || last || to.project(at.project);
  if (!history.state?.behind) history.replaceState({ ...history.state, behind }, "");
  last = behind;
  return { ...named(behind), behind, paper: at.paper, on: at.project, which: at.of };
}

// Takes the place of the paper in the history, so that Back does not open it again.
export const leave = () => location.replace(here().behind);
