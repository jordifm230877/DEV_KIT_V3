// The page of the server: what its address names, drawn from what the server last answered and
// drawn again after each change. The rest of the scripts each know one part of it.
import { here, leave, to } from "./address.js";
import { bar, titleOf } from "./bar.js";
import { epicBegun } from "./begin.js";
import { board, hidden } from "./board.js";
import { h, settle } from "./draw.js";
import { epicPaper } from "./epic.js";
import { cancel, dropAllBut, dropUnwritten, form, idle, seat } from "./forms.js";
import { lessons } from "./lessons.js";
import { NUMBERS, numbers } from "./numbers.js";
import { narrow } from "./paper.js";
import { audits, doc, docs, job, work } from "./reading.js";
import { answered, begin, look, server, unlock } from "./server.js";
import { changed, drawnBy, now, shownOf } from "./state.js";
import { small, team } from "./team.js";
import { ticketPaper } from "./ticket.js";
import { capital } from "./words.js";

const [paper] = document.getElementsByTagName("dialog");
const MINUTE = 60_000;
const READING = { docs, audits, doc, work, job };
const PAPERS = { "ticket": ticketPaper, "epic": epicPaper, "new": epicBegun };

// What the page needs to know now, each with how long an answer to it is good for. All that an
// agent wrote in a job does not change any more.
const asked = (...parts) => parts.map(encodeURIComponent).join("/");
const isNew = ({ paper: kind }) => kind === "new"; // the one paper the server knows nothing of
const paperOf = ({ paper: kind, on, which }) => asked("p", on, kind, which);
const readingOf = ({ page, project, of }) =>
  asked("p", project, page) + (of && `/${of.split("/").map(encodeURIComponent).join("/")}`);
function questions() {
  const at = here(), all = [["projects", 0]];
  if (at.page === "board") all.push([NUMBERS, MINUTE]);
  else if (at.page === "lessons") all.push(["lessons", 0]);
  else all.push([readingOf(at), at.page === "job" ? Infinity : 0]);
  if (at.paper && !isNew(at)) all.push([paperOf(at), 0]);
  return all;
}

// ---- What stands on the page.
function lock() {
  form("code", {
    fields: [{ label: "Your code", secret: true }],
    words: "Open the page",
    quits: "",
    save: (typed) => unlock(typed.trim(), !typed.trim()),
  });
  return h("div", { class: "text locked" },
    h("p", { class: "lead" }, h("b", null, "This page is locked")),
    h("p", null, "It opens with the code of somebody its server knows. Whoever runs the server",
      " makes you one with ", h("code", null, "python -m dkserver code NAME"), "."),
    server.refused && h("p", { class: "error", role: "alert" }, "That code is not known."),
    h("div", { "data-form": "code" }));
}

const NAMES = { lessons: "Lessons", docs: "Documentation", audits: "Audits" };
const nameOf = ({ page: name, of }) =>
  NAMES[name] || (name === "job" ? `Job ${of}` : of.split("/").at(-1));

const saying = (...words) => h("div", { class: "text" }, h("p", { class: "lead" }, words));

const overview = (projects, shown, inside) => answered(NUMBERS) && [
  h("div", { class: "band" }, numbers(shown), team(shown, inside)),
  board(shown, inside), hidden(projects, inside ? projects : shown)];

function reading(at, inside) {
  const { ok, data } = answered(readingOf(at)) || {};
  if (!data) return null;
  return ok ? READING[at.page](inside, at.of, data) : saying(`${capital(data.error)}.`);
}

// What is under the bar, or nothing while its answer is on its way.
function under(at, projects, inside) {
  if (at.project && !inside) {
    return saying("There is no such project. ", h("a", { href: to.all }, "See all projects"));
  }
  if (!projects.length) return saying("No projects yet.");
  const shown = inside ? [inside] : shownOf(projects);
  if (at.page === "board") return overview(projects, shown, inside);
  if (at.page === "lessons") return answered("lessons") && lessons(shown, inside);
  return reading(at, inside);
}

function inPaper({ paper: kind, on, which }, projects, answer) {
  const project = projects.find(({ id }) => id === on);
  if (project && answer.ok) return PAPERS[kind](project, which, answer.data);
  const words = project ? answer.data.error : "there is no such project";
  return h("div", { class: "top" },
    h("h2", { id: "paper-title", tabindex: -1 }, `${capital(words)}.`),
    h("button", { "class": "button", "data-key": "close", onclick: leave }, "Close"));
}

// ---- Where the focus goes.
// What has a key, or the form that stands in its place: in the paper while it is open.
function find(key) {
  const place = paper.open ? paper : document.body;
  const named = (name) => place.querySelector(`[data-key="${CSS.escape(name)}"]`);
  return key ? named(key) || named(`${key}/box`) : null;
}

// Takes the focus there and brings it in sight, with the whole scenario or form if it fits.
function reveal(one) {
  const room = Math.min(one.closest(".pane, .sheet")?.clientHeight ?? innerHeight, innerHeight);
  const boxes = [one.closest(".scenario"), one.closest("form")];
  one.focus({ preventScroll: true });
  (boxes.find((box) => box?.offsetHeight < room) || one).scrollIntoView({ block: "nearest" });
}

// ---- Drawing.
let pressed = "", was = null; // what was pressed to open the paper, and the page last drawn
const page = () => document.getElementById("page");
const titled = () => document.getElementById("paper-title");

// With what is left goes what was asked and said there, and each form nobody wrote in.
function forget(left) {
  Object.assign(now, { told: null, sure: "" });
  dropUnwritten(left);
}

function closePaper() {
  if (!paper.open) return;
  forget(paper);
  paper.close();
  paper.replaceChildren();
  // Back to what was pressed; if it is gone, to the ticket on the board, or to its epic.
  now.focus = [pressed, paper.dataset.at, paper.dataset.row].find(find) || "";
}

// Where a ticket was on the board, for when it is no longer there.
const rowOf = (at, { ok, data }) =>
  (at.paper === "ticket" && ok ? to.epic(at.on, data.epic) : "name");

function drawPaper(at, projects) {
  const answer = isNew(at) ? { ok: true } : answered(paperOf(at));
  const same = paper.open && paper.dataset.at === location.hash;
  if (!answer) return; // it opens when there is something to read
  if (!same) {
    forget(paper);
    paper.replaceChildren();
  }
  settle(paper, h("dialog", { "aria-labelledby": "paper-title", open: paper.open,
    "data-at": location.hash, "data-row": rowOf(at, answer) }, inPaper(at, projects, answer)));
  seat(paper);
  if (!paper.open) paper.showModal();
  if (!same) {
    (find("reads") || titled()).focus({ preventScroll: true });
  }
}

function put(main) {
  settle(page(), h("main", { id: "page" }, main));
  seat(page());
}
const top = document.getElementById("bar"), root = document.documentElement;
const putBar = (...about) => settle(top, bar(...about));
// What stays in sight on the board stands right under the bar.
new ResizeObserver(() => root.style.setProperty("--bar", `${top.offsetHeight}px`)).observe(top);

// A page that is opened begins at its top; one that Back returns to is as it was left.
function arrive({ behind }) {
  if (!history.state?.seen) {
    if (was !== null && behind !== was) scrollTo(0, 0);
    history.replaceState({ ...history.state, seen: true }, "");
  }
  was = behind;
}

function drawPage(at) {
  const { ok, data } = answered("projects") || {};
  if (!ok) {
    if (server.lost) put(saying("The server is not answering."));
    return;
  }
  const { projects } = data, inside = projects.find(({ id }) => id === at.project);
  putBar(projects, inside, at.page);
  if (at.behind !== was) forget(page());
  const main = under(at, projects, inside);
  if (!main) return; // what was there stays until the next is known
  put(main);
  arrive(at);
  if (at.paper) drawPaper(at, projects);
  else closePaper();
  const of = projects.find(({ id }) => id === (paper.open ? at.on : at.project));
  document.title = titleOf(projects, of, paper.open ? titled().innerText : nameOf(at));
}

function drawLocked() {
  dropAllBut("code");
  if (paper.open) paper.close();
  putBar(null, null, "");
  put(lock());
  document.title = "DevKit";
}

drawnBy(() => {
  const held = document.activeElement, key = held.dataset.key, at = here();
  if (at.paper && !paper.open) pressed = key;
  if (server.locked) drawLocked();
  else drawPage(at);
  const next = find(now.focus);
  if (next) reveal(next);
  else if (document.activeElement === document.body) { // it went with what moved, or is gone
    const left = held.isConnected ? held : find(key) || (paper.open && titled());
    if (left) left.focus({ preventScroll: true });
  }
  now.focus = "";
});

// ---- What happens to the page as a whole.
// Going back, the browser scrolls to where one was right after this: the page is there by then.
addEventListener("popstate", () => {
  changed();
  look();
});
addEventListener("focus", look); // a page left in the background asks seldom
narrow.addEventListener("change", changed);
small.addEventListener("change", changed);
// Escape takes back a question first, unless something was written in answer; then it closes.
// The key is taken here because a browser lets a dialog refuse to close only once or twice.
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || event.isComposing || !paper.open) return;
  event.preventDefault();
  const writing = idle(), no = now.sure && paper.querySelector('[data-key$="/no"]');
  if (no) no.click();
  else if (writing) cancel(writing);
  else leave();
});
paper.addEventListener("close", () => { if (here().paper) leave(); }); // by the browser itself
// A press beside the paper, and not on its own scrollbar.
paper.addEventListener("mousedown", ({ target, clientX: x, clientY: y }) => {
  const { left, top, right, bottom } = paper.getBoundingClientRect();
  if (target === paper && (x < left || x > right || y < top || y > bottom)) leave();
});

begin(questions);
