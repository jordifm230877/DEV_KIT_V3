// The board: a project is a chapter, an epic a row, a state a column, and a ticket stands
// where its row and its state cross.
import { to } from "./address.js";
import { gauge, howFar } from "./bar.js";
import { beginKey } from "./begin.js";
import { h, mark } from "./draw.js";
import { flip, fold, folded, now, opened, pickAll } from "./state.js";
import { KINDS, STATES, STEPS, about, column, over, progress, stateOf, tickets, writing }
  from "./steps.js";
import { count, listed } from "./words.js";

const YOURS = ["proposed", "approve"]; // the columns where the reader decides
// The shares of the table's width: more where the long lists and titles are, 3 for the others.
const SHARES = { proposed: 6, specify: 3.5, approve: 4, code: 5 };
const FIRST = ["yours", "stopped", "working", "proposed", "queued", "paused", "held"];

// A state is as wide as its part in the work asks, and gives a third of that away while it is
// empty. It opens when a ticket comes to it but closes only when other projects are shown: the
// columns hold still under the reader's eyes.
let seen = "", used = new Set();
function widths(shown) {
  const these = shown.map((one) => one.id).join();
  if (these !== seen) [seen, used] = [these, new Set()];
  shown.flatMap(tickets).forEach(({ ticket }) => used.add(column(ticket)));
  const share = ({ name }) => (SHARES[name] || 3) / (used.has(name) ? 1 : 1.5);
  return STEPS.map((step) => `minmax(0, ${share(step)}fr)`).join(" ");
}

// A ticket: its number, its title and, while somebody is on it, their computer.
export function ticketLink(id, one) {
  const href = to.ticket(id, one.id), where = one.computer || one.worker;
  const says = KINDS[one.kind];
  return h("a", { "class": `ticket ${one.kind}`, href, "data-key": href,
    title: `#${one.id} ${says}`,
    "aria-label": `#${one.id} ${one.title}. ${says}`
      + `${one.worker && `, on ${where}`}` },
  h("span", { class: "number" }, `#${one.id}`), " ",
  one.kind === "paused" && mark("pause"), one.title,
  one.worker && [" ", h("b", { class: "on" }, where)]);
}

// A button that unfolds something, whose key is `on` when the button has another of its own.
const unfolds = (key, attrs, words, on = key) => h("button", { "class": "more", "data-key": key,
  "aria-expanded": String(opened.has(on)), onclick: (event) => flip(opened, on, event), ...attrs },
words);

// A row's tickets at a state, those that matter first. It is folded after so many, and before
// those held by others: what the buttons that unfold it say stands under them.
function cell({ id, key, all }, { name, title }, most) {
  const here = all.filter((one) => column(one) === name)
    .sort((a, b) => FIRST.indexOf(a.kind) - FIRST.indexOf(b.kind));
  const ready = here.filter(({ kind }) => kind !== "held"), held = here.length - ready.length;
  // Never “1 more”, which takes the room of that one.
  const some = ready.slice(0, ready.length > most + 1 ? most : undefined);
  const more = ready.length - some.length, whole = opened.has(key);
  const folds = [more > 0 && `${more} more`,
    held > 0 && `${count(held, "waits", "wait")} for others`].filter(Boolean);
  return h("td", { "data-state": title },
    (whole ? here : some).map((one) => ticketLink(id, one)),
    (whole && folds.length ? ["Show fewer"] : folds).map((words) =>
      unfolds(`${key}/${name}`, {}, words, key)));
}

const figure = (key, some, words) => h("td", { "class": "done", "data-state": "Done" },
  some > 0 && unfolds(key, { "aria-label": words, title: words }, some));

// The five states of an epic are columns too: named in the head, reached by a line in each row.
function track(epic) {
  const { title, at } = stateOf(epic), ready = title !== STATES[at];
  const look = (n) => (n < at ? "past" : n === at && `here ${ready ? "ready" : ""}`);
  return h("span", { class: "track" }, STATES.slice(0, ready ? -1 : undefined).map((_, n) =>
    h("i", { class: look(n) }, n === at && title)));
}

function epicHead(id, epic) {
  const { done, total } = progress(epic), href = to.epic(id, epic.name);
  const trust = epic.trusted
    ? " You trust it: its behaviour tests go on without your approval." : "";
  const after = epic.follows.length > 0 && `after ${listed(epic.follows)}`;
  const says = [epic.trusted && "trusted", after, ...epic.writing.map(writing)];
  const title = `Epic. ${stateOf(epic).says}${trust}`;
  return h("a", { "class": "epic", href, "data-key": href, title },
    h("b", null, epic.name),
    h("span", null, epic.tickets.length ? `${done} of ${total}` : "no tickets"), track(epic),
    says.some(Boolean) && h("small", null, says.filter(Boolean).join(", ")));
}

const listRow = (name, lines) => h("tr", { class: "unfolded" }, h("th", { scope: "row" }, name),
  h("td", { colspan: STEPS.length + 1 }, h("ul", null, lines)));

function epicRow(id, epic, most) {
  const key = to.epic(id, epic.name), row = { id, key, all: epic.tickets };
  const ended = epic.tickets.filter(over), done = progress(epic).done, list = `${key}/done`;
  const words = `${done} done${ended.length > done ? `, ${ended.length - done} given up` : ""}`;
  return [
    h("tr", { class: "row" }, h("th", { scope: "row" }, epicHead(id, epic)),
      STEPS.map((step) => cell(row, step, most)), figure(list, done, words)),
    opened.has(list) && listRow("Done", ended.map((one) => h("li", null, ticketLink(id, one))))];
}

function newRow({ id, name }) {
  const href = to.begin(id);
  const goes = { "class": "more", href, "data-key": href, "aria-label": `New epic in ${name}` };
  return h("tr", { class: "row closed" }, h("th", { scope: "row" }, h("a", { ...goes,
    onclick: () => { now.focus = beginKey(id); } }, "New epic")), STEPS.map(() => h("td")), h("td"));
}

// What is in no epic. Those that are done are only counted here: their paper lists them.
function looseRow({ id, loose, ended }, most) {
  const row = { id, key: `loose/${id}`, all: loose }, href = to.epic(id, "");
  return h("tr", { class: "row" },
    h("th", { scope: "row" }, h("p", { class: "loose" }, "In no epic")),
    STEPS.map((step) => cell(row, step, most)),
    h("td", { "class": "done", "data-state": "Done" }, ended > 0 && h("a", { "class": "more", href,
      "data-key": href, "aria-label": `${ended} done in no epic` }, ended)));
}

function closedRow({ id, closed }) {
  const key = `closed/${id}`, done = closed.reduce((sum, one) => sum + one.done, 0);
  const words = count(closed.length, "closed epic");
  return [
    h("tr", { class: "row closed" },
      h("th", { scope: "row" }, unfolds(`${key}/name`, {}, words, key)),
      STEPS.map(() => h("td")), figure(key, done, `${words}, ${count(done, "ticket")}`)),
    opened.has(key) && listRow("Tickets in each", closed.map((one) => pastLine(id, one)))];
}

function pastLine(id, { name, done }) {
  const href = to.epic(id, name), says = `${name}, ${count(done, "ticket")}`;
  return h("li", { class: "past" }, h("a", { "class": "ticket", href, "data-key": href,
    "aria-label": says }, h("span", { class: "figure" }, done), " ", name));
}

// All that is said of a project; on its own page the bar and the band say it.
function facts(project) {
  const { yours, proposals, working, busy, idle } = about(project);
  const free = idle.length ? `, ${listed(idle)} free` : "";
  const team = busy.length ? `${working} at work on ${listed(busy)}${free}`
    : idle.length ? `Nobody at work on ${listed(idle)}` : "No computer works on it";
  return h("div", { class: "facts" },
    h("span", null, yours > 0 && h("b", null, `${count(yours, "waits", "wait")} for you`)),
    h("span", null, proposals > 0 && count(proposals, "proposal")),
    h("span", null, team), h("span", { class: "far" }, howFar(project)), gauge(project));
}

function chapter(project) {
  const { id, name } = project;
  return h("tr", { class: "chapter" },
    h("th", { "class": "wide", colspan: STEPS.length + 2, scope: "rowgroup" },
      h("button", { "class": "fold", "data-key": `fold/${id}`, "aria-label": `Rows of ${name}`,
        "aria-expanded": String(!folded.has(id)), onclick: (event) => fold(id, event) },
      mark("fold")),
      h("h2", null, h("a", { href: to.project(id), "data-key": `into/${id}`,
        title: `Open ${name}` }, name, mark("into"))),
      facts(project)));
}

function stateHead(all, { name, title, who, says }) {
  const here = all.filter((one) => column(one) === name).length;
  const looks = [name, YOURS.includes(name) && "turn", !here && "none"].filter(Boolean).join(" ");
  return h("th", { "class": looks, scope: "col", title: says }, title,
    here > 0 && [" ", h("span", { class: "sum" }, here)], h("small", null, who));
}

function chapterOf(project, inside) {
  const most = inside ? 5 : 3, { loose, ended, closed } = project;
  return h("tbody", null, !inside && chapter(project), (inside || !folded.has(project.id)) && [
    project.epics.map((epic) => epicRow(project.id, epic, most)),
    newRow(project),
    (loose.length > 0 || ended > 0) && looseRow(project, most),
    closed.length > 0 && closedRow(project)]);
}

export function board(shown, inside) {
  const all = shown.flatMap(tickets).map(({ ticket }) => ticket);
  return h("table", { "class": "board", style: `--states: ${widths(shown)}` },
    h("thead", null, h("tr", null,
      h("th", { scope: "col", title: `The states of an epic: ${listed(STATES)}` }, "Epic",
        h("span", { class: "track" }, STATES.map((name) => h("i", null, name)))),
      STEPS.map((step) => stateHead(all, step)),
      h("th", { scope: "col", "class": "done" }, "Done"))),
    shown.map((project) => chapterOf(project, inside)));
}

export function hidden(projects, shown) {
  const others = projects.filter((one) => !shown.includes(one)).map((one) => one.name);
  const all = () => {
    now.focus = "show/all";
    pickAll();
  };
  return others.length > 0 && h("p", { class: "hidden" }, `Not shown: ${listed(others)}. `,
    h("button", { "data-key": "show/hidden", onclick: all }, "Show all projects"));
}
