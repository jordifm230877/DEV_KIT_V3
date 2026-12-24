// What a project has to read: its documents, the reports of its audits, what one of its agents
// is writing now and all that one wrote in a job.
import { decoded, to } from "./address.js";
import { h } from "./draw.js";
import { markdown } from "./markdown.js";
import { begun, capital, count, lately } from "./words.js";

const page = (...inside) => h("div", { class: "text" }, inside);
const none = (words) => h("p", { class: "none" }, words);

// Those of docs/ itself first, and “trial-2” before “trial-10”.
const { compare } = new Intl.Collator("en", { numeric: true });

export function docs({ id }, _, { files }) {
  const inside = (file) => file.split("/").slice(1, -1).join("/");
  const sorted = files.toSorted((a, b) => compare(inside(a), inside(b)) || compare(a, b));
  const folders = Map.groupBy(sorted, inside);
  const name = (file) => file.split("/").at(-1).replace(/\.md$/, "");
  return page(h("p", { class: "lead" }, h("b", null, count(files.length, "document"))),
    !files.length && none("This project has no documents under docs/."),
    h("div", { class: "folders" }, [...folders].map(([folder, some]) => h("section", null,
      h("h2", null, folder || "docs"), h("ul", null, some.map((file) =>
        h("li", null, h("a", { href: to.doc(id, file), "data-key": file }, name(file)))))))));
}

// The audits going on, and the reports of those that ended by the day each was made.
export function audits({ id, loose }, _, { days }) {
  const going = loose.filter(({ step }) => ["audit", "report"].includes(step));
  const reports = days.reduce((sum, { reports: some }) => sum + some.length, 0);
  const full = { weekday: "long", day: "numeric", month: "long", year: "numeric" };
  const waits = { stopped: ", stopped: it needs your answer", paused: ", paused by you" };
  const state = ({ worker, computer, kind, step }) => (worker ? ` by ${worker} on ${computer}`
    : waits[kind] || (step === "report" ? ", its report waits to be merged" : ", not begun yet"));
  return page(
    h("p", { class: "lead" }, h("b", null, count(reports, "audit report"))),
    going.length > 0 && h("section", { "class": "going", "aria-label": "Being made now" },
      h("h2", null, "Being made now"), h("ul", null, going.map((one) => h("li", null,
        h("a", { href: to.ticket(id, one.id), "data-key": to.ticket(id, one.id) }, one.title),
        h("span", { class: "none" }, state(one)))))),
    !reports && none("No audit has left a report yet."),
    h("div", { class: "folders" }, days.map(({ day, reports: some }) => h("section", null,
      h("h2", null, new Date(`${day}T12:00`).toLocaleDateString("en-GB", full)),
      h("ul", null, some.map(({ path, name }) => h("li", null,
        h("a", { href: to.doc(id, path), "data-key": path }, capital(name)))))))));
}

// A document. Its links to others are written `#/doc/…` by the reader of Markdown, which knows
// of no project: here they are kept inside this one.
export function doc({ id }, path, { text }) {
  const inside = (href) =>
    (href?.startsWith("#/doc/") ? to.doc(id, decoded(href.slice(6))) : href);
  const built = (node) => (typeof node === "string" ? node
    : h(node.tag, { ...node.attrs, href: inside(node.attrs.href) }, node.children.map(built)));
  return page(h("p", { class: "file" }, path),
    h("article", { class: "doc" }, markdown(text, path).map(built)));
}

const written = (title, about, lines, look) => page(
  h("p", { class: "lead" }, h("b", null, title), about),
  lines ? h("pre", { class: `tail ${look}` }, lines) : none("It has written nothing yet."));

export function work({ id, agents }, _, { agent, computer, lines }) {
  const on = agents.find((one) => one.name === agent && one.computer === computer && one.ticket);
  return written(`${agent} on ${computer}`, on ? [", at work on ",
    h("a", { href: to.ticket(id, on.ticket) }, `#${on.ticket} ${on.title}`),
    ` since ${lately(begun(on.since))}`] : ", free now: this is the last it wrote", lines, "live");
}

export const job = ({ id }, _, { agent, computer, step, ticket, work: all }) =>
  written(`${agent} at ${step}`, [` on ${computer}, a job of `,
    h("a", { href: to.ticket(id, ticket) }, `#${ticket}`)], all, "");
