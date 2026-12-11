// The page of the server: every two seconds it asks for what its address names and draws it,
// for every project the server holds. It asks with the code the reader typed, and with it
// passes on what they decide about a ticket. The other scripts draw each kind of page with
// what this one holds; it is read last.
const app = document.getElementById("app");
const where = document.getElementById("where");
const fresh = document.getElementById("fresh");
const links = document.getElementById("links");
const lock = document.getElementById("lock");
const folded = new Map(); // epics the reader opened or closed by hand
const NAMES = { stopped: "needs you", proposed: "proposed", held: "waiting", ticket: "in progress",
  done: "done", cancelled: "cancelled" };
const notes = new Map(); // what the reader is writing about each ticket, kept while it redraws
const drafts = new Map(); // the tickets the reader is rewriting: each one's title and text so far
let drawn = "";
let told = null; // the answer to the last thing the reader asked for
let code = ""; // what the reader typed to unlock the page
let unknown = false; // the server did not know the code it was last asked with
let project = ""; // the project the address is in, by its id; none on the front page

try { code = localStorage.getItem("code") || ""; } catch { /* a private window keeps nothing */ }

const drawable = (child) => child !== null && child !== undefined && child !== false;

function h(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs || {})) {
    if (value !== false && value !== null) node.setAttribute(name, value === true ? "" : value);
  }
  for (const child of children.flat().filter(drawable)) {
    node.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return node;
}

// Addresses inside a project: the one being read, unless another is named.
const inside = (rest, of = project) => `#/p/${of}${rest}`;
const link = (number, of) => h("a", { href: inside(`/ticket/${number}`, of) }, `#${number}`);
const worked = (agent, of) => inside(
  `/work/${encodeURIComponent(agent.computer)}/${encodeURIComponent(agent.name)}`, of);
const state = (ticket) => h("span", { class: `state ${ticket.kind}` },
  ticket.kind === "ticket" && !ticket.worker ? "queued" : NAMES[ticket.kind]);
const listed = (numbers) => numbers.flatMap((number, at) => [at ? ", " : "", link(number)]);
const empty = (words) => h("div", { class: "empty card" }, words);

// Text as it was written, with a line that is only a heading ("Wanted:") set apart.
const prose = (text) => text.trim().split("\n").map((line) =>
  h("div", { class: /^[A-Z][A-Za-z ]{1,30}:$/.test(line.trim()) ? "label" : false }, line || " "));

// How far something is: so many of so many done, and the same as a bar.
const progress = (done, total) => [h("span", { class: "count" }, `${done} of ${total} done`),
  h("span", { class: "bar" }, h("i", { style: `width:${total ? (100 * done) / total : 0}%` }))];

// A ticket that waits for the reader and why; on the front page, with its project's name.
const waiting = (ticket, of, name) => h("div", { class: `needs card of-${ticket.kind}` },
  h("div", {}, name ? [h("span", { class: "chip" }, name), " "] : null,
    link(ticket.id, of), " ", ticket.title, " ", state(ticket)),
  h("div", { class: "why" }, ticket.note || "A proposed ticket: accept it or turn it down."));

// The code is kept in this browser, or only while the page is open where nothing can be
// kept. Without one the page is locked; `refused` says the server did not know the last.
function keep(typed, refused = false) {
  code = typed;
  unknown = refused;
  drawn = "";
  try {
    if (typed) localStorage.setItem("code", typed);
    else localStorage.removeItem("code");
  } catch { /* a private window keeps nothing */ }
  look();
}

// What a reader without a code sees: how to get one, and where to type it.
function locked() {
  const box = h("input", { type: "password", placeholder: "Your code" });
  const press = h("button", { class: "main", type: "button" }, "Unlock");
  const unlock = () => { if (box.value.trim()) keep(box.value.trim()); };
  press.addEventListener("click", unlock);
  box.addEventListener("keydown", (event) => { if (event.key === "Enter") unlock(); });
  return [h("h2", {}, "Locked"), h("div", { class: "word card" },
    h("div", {}, "This page is locked. Whoever runs the server makes you a code with ",
      h("code", {}, "python -m dkserver code NAME"), "."),
    unknown && h("div", { class: "told bad" }, "That code is not known."),
    box, h("div", { class: "buttons" }, press))];
}

const ask = (what, sent = {}) => fetch(`api/${what}`,
  { ...sent, headers: { "Content-Type": "application/json", "X-Code": code } });

async function order(asked) {
  const answer = await ask(`p/${project}/order`, { method: "POST", body: JSON.stringify(asked) });
  const said = await answer.json();
  told = { ticket: asked.ticket, text: said.said || said.error, bad: !answer.ok };
  if (answer.ok) notes.delete(asked.ticket);
  if (answer.status === 401) return keep("", true);
  drawn = "";
  look();
}

// The header: inside a project, its name and where its pages are; and the way to lock.
function headed(name) {
  const page = (rest, words) => h("a", { href: inside(rest) }, words);
  links.replaceChildren(...(code && project ? [name && h("span", { class: "project" }, name),
    page("", "Board"), page("/docs", "Documentation"), page("/audits", "Audits")] : [])
    .filter(Boolean));
  const leave = h("button", { class: "small", type: "button" }, "Lock");
  leave.addEventListener("click", () => keep(""));
  lock.replaceChildren(...(code ? [leave] : []));
}

const PAGES = [[/^ticket\/\d+$/, ticket], [/^doc\/.+$/, documentPage], [/^docs$/, documents],
  [/^audits$/, audits], [/^work\/[^/]+\/[^/]+$/, work],
  [/^job\/\d+$/, done]];

// What the address asks for, and how to draw the answer. It also says which project the
// page is in from now on.
function asked() {
  const [, id, rest] = /^#\/p\/([^/]+)\/?(.*)$/.exec(location.hash) || [];
  project = id || "";
  if (!id) return ["home", home];
  const found = PAGES.find(([shape]) => shape.test(rest));
  return found ? [`p/${id}/${rest}`, found[1]] : [`p/${id}/board`, board];
}

function show(name, nodes) {
  headed(name);
  app.replaceChildren(...nodes.flat(3).filter(Boolean));
}

async function look() {
  const [what, draw] = asked();
  if (!code) {
    if (drawn === "locked") return; // the reader may be typing the code
    drawn = "locked";
    where.textContent = "locked";
    fresh.textContent = "";
    show("", locked());
    return;
  }
  try {
    const answer = await ask(what);
    if (answer.status === 401) { keep("", true); return; }
    const text = await answer.text();
    fresh.className = "";
    fresh.textContent = `up to date at ${new Date().toLocaleTimeString()}`;
    if (what + text === drawn) return;
    drawn = what + text;
    const data = JSON.parse(text);
    if (!answer.ok) where.textContent = "";
    show(data.project, answer.ok ? draw(data) : [empty(data.error)]);
  } catch {
    fresh.className = "lost";
    fresh.textContent = "the server is not answering";
  }
}

addEventListener("hashchange", () => { scrollTo(0, 0); look(); });
setInterval(look, 2000);
look();
