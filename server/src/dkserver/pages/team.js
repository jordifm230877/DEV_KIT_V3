// Who is working now, by computer; in a project also who there has nothing to do.
import { to } from "./address.js";
import { h, mark } from "./draw.js";
import { flip, opened } from "./state.js";
import { begun, capital, lately, short } from "./words.js";

export const small = matchMedia("(max-width: 599px)");

const spent = (tokens) => (tokens ? short(tokens) : "");

// `of` is the name of its project where the page shows several: each has a coder of that name.
function busyLine({ id, one, of }) {
  const since = lately(begun(one.since)), [sent, written] = one.spent.map(spent);
  const used = sent && `Tokens: ${sent} in, ${written || 0} out`;
  const href = to.ticket(id, one.ticket);
  return h("li", null, h("a", { "class": "agent", href, "data-key": `now/${one.computer}/${href}`,
    title: [of, one.title, `Since ${since}`, used].filter(Boolean).join("\n") },
  h("b", null, one.name), of && h("span", { class: "of" }, of),
  h("span", { class: "doing" }, capital(one.step)),
  h("span", { class: "cut" }, `#${one.ticket} ${one.title}`), h("time", { class: "figure" }, since),
  h("span", { class: "figure in" }, sent), h("span", { class: "figure out" }, written)));
}

const freeLine = ({ one: { name } }) =>
  h("li", null, h("p", { class: "agent free" }, h("b", null, name), " Free"));

// On a phone a computer is one line, which opens.
function computerOf(name, lines) {
  const key = `now/${name}`, open = opened.has(key), busy = lines.filter(({ one }) => one.ticket);
  const says = busy.length ? `${busy.length} at work` : "Free";
  const unfolds = { "data-key": key, "aria-expanded": String(open),
    onclick: (event) => flip(opened, key, event) };
  return h("div", { class: "computer" },
    h("h3", null, !small.matches ? name
      : h("button", unfolds, mark("fold"), name, h("span", null, says))),
    (open || !small.matches) && h("ul", null,
      lines.map((line) => (line.one.ticket ? busyLine(line) : freeLine(line)))));
}

export function team(shown, inside) {
  const several = shown.length > 1;
  const all = shown.flatMap(({ id, name, agents }) =>
    agents.map((one) => ({ id, one, of: several && name })));
  const busy = all.filter(({ one }) => one.ticket), lines = inside ? all : busy;
  const says = busy.length ? `${busy.length} at work`
    : inside && !all.length ? "No computer works on it" : "Nobody is at work";
  const computers = [...new Set(lines.map(({ one }) => one.computer))];
  return h("section", { "class": `now ${several ? "several" : ""}`, "aria-label": "Working now" },
    h("header", null, h("h2", null, says), busy.length > 0
      && ["since", "tokens in", "out"].map((name) => h("span", { class: "figure" }, name))),
    computers.map((name) => computerOf(name, lines.filter(({ one }) => one.computer === name))));
}
