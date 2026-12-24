// What the papers of a ticket and of an epic have in common: the head with its route, the parts
// with an index that leads to them, and what somebody wrote with its #12 as ways to tickets.
import { leave, to } from "./address.js";
import { lost } from "./bar.js";
import { h, mark } from "./draw.js";
import { tickets } from "./steps.js";

export const narrow = matchMedia("(max-width: 999px)");

// A part: its title, the figure the index shows, and whether something in it is `open`: being
// written and not saved. `act` stands at the right of its title.
export function part(title, { figure = "", open = false, act }, ...inside) {
  const node = h("section", { "class": "part", "aria-label": title },
    h("header", null, h("h3", null, title), act), inside);
  return { title, figure, open, node };
}

// The heading shows where the index led: the part may have been in sight already.
function reach(title) {
  const node = document.querySelector(`dialog .part[aria-label="${title}"]`);
  const heading = node.querySelector("h3");
  heading.tabIndex = -1;
  heading.addEventListener("blur", () => heading.removeAttribute("tabindex"), { once: true });
  node.scrollIntoView();
  heading.focus({ preventScroll: true });
}

const index = (parts) => h("nav", { "class": "index", "aria-label": "Index" },
  parts.map(({ title, figure, open }) => h("button", { "data-key": `index/${title}`,
    title: open && "Something here is not saved yet", onclick: () => reach(title) },
  title, open ? mark("pen") : h("span", null, figure))));

const known = (pairs) => h("dl", { class: "known" },
  pairs.filter(([, what]) => what && what.length !== 0)
    .map(([name, what]) => [h("dt", null, name), h("dd", null, what)]));

export const route = (names, at, tone) => h("ol", { class: "route" }, names.map((name, n) =>
  h("li", { "class": n < at ? "past" : n === at && `here ${tone}`,
    "aria-current": n === at && "step" }, name)));

export const head = (trail, title, line, standing) => h("div", { class: "top" },
  h("p", { class: "trail" }, trail, lost()),
  h("button", { "class": "close", "data-key": "close", "aria-label": "Close", onclick: leave },
    mark("close")),
  h("h2", { id: "paper-title", tabindex: -1 }, title),
  h("div", { class: "where" }, line, h("p", { class: "standing" }, standing)));

// What a paper opens on: Space and Page Down move only a part that has the focus.
const READS = { "data-key": "reads", tabindex: -1 };

// Two columns side by side; where there is room for only one, the parts one after another, with
// what comes `before` them all.
export function sheet(first, second, facts, before) {
  const inOrder = first.flatMap((one, n) => [one, second[n]]).filter(Boolean);
  const nodes = (parts) => parts.map((one) => one.node);
  if (narrow.matches) {
    return h("div", { class: "sheet", ...READS }, before, index(inOrder), nodes(inOrder),
      known(facts));
  }
  return h("div", { class: "sheet" },
    h("div", { class: "beside" }, index(inOrder), known(facts)),
    h("div", { class: "pane", ...READS }, nodes(first)),
    h("div", { class: "pane" }, nodes(second)));
}

// A text with its `code` as code and each #12 as the way to that ticket. The numbers go up one by
// one, so that every one up to the last on the board is a ticket, also those of closed epics.
const PIECES = new RegExp("(`[^`\\n]+`|#\\d+\\b"
  + "|https?://(?:\\([^\\s()]*\\)|[^\\s()\"<>])+(?<![.,;:!?']))");
export function linked(project, text) {
  const last = Math.max(0, ...tickets(project).map(({ ticket }) => ticket.id));
  return text.split(PIECES).map((piece) => {
    if (/^`.+`$/.test(piece)) return h("code", null, piece.slice(1, -1));
    if (/^https?:/.test(piece)) {
      return h("a", { href: piece, target: "_blank", rel: "noopener" }, piece);
    }
    const number = Number(/^#(\d+)$/.exec(piece)?.[1]);
    return number > 0 && number <= last ? h("a", { href: to.ticket(project.id, number) }, piece)
      : piece;
  });
}

// A description as it was written: its headings (“Wanted:”), its lists and its lines.
export function prose(project, text) {
  const made = [];
  for (const line of text.split("\n").filter((each) => each.trim())) {
    const [, sign, words] = /^\s*([-*]|\d+[.)]) (.*)$/.exec(line) || [];
    if (/^[A-Z][^.]{0,40}:$/.test(line)) made.push(h("h4", null, line.slice(0, -1)));
    else if (sign) {
      if (made.at(-1)?.tagName !== "UL") made.push(h("ul"));
      made.at(-1).append(h("li", null, h("i", null, /\d/.test(sign) ? sign : "–"), " ",
        linked(project, words)));
    } else made.push(h("p", null, linked(project, line)));
  }
  return h("div", { class: "prose" }, made);
}

// The way to each of some tickets, given as { id, title }.
export const ways = (id, some) => some.map((one) => h("a", { href: to.ticket(id, one.id) },
  h("b", null, `#${one.id}`), ` ${one.title}`));
