// The paper of an epic: what it is for, which the reader can write anew while it is open, and
// its tickets by the state they are in. The tickets in no epic have a paper of the same kind.
import { leave, to } from "./address.js";
import { newTicket, oneLine } from "./begin.js";
import { ticketLink } from "./board.js";
import { h } from "./draw.js";
import { footOf } from "./foot.js";
import { drop, formsOf, opener, place, still } from "./forms.js";
import { head, part, prose, route, sheet } from "./paper.js";
import { answered, order } from "./server.js";
import { changed, now, teller } from "./state.js";
import { STATES, STEPS, column, over, progress, stateOf, writing } from "./steps.js";
import { capital, listed } from "./words.js";

// Whoever is still in its paper then goes on in the one under its new name or, when nothing is left
// of it, in its project.
async function describe(project, epic, name, spec) {
  const where = location.hash, left = epic.tickets.length || spec.trim();
  const fresh = answered(`p/${project.id}/epic/${encodeURIComponent(epic.name)}`).data;
  still(epic, fresh, "name", "description");
  const next = left ? to.epic(project.id, oneLine(name))
    : to.project(project.id);
  await order(project.id, { do: "describe", epic: epic.name, name, spec },
    () => location.hash === where && location.replace(next));
}

function aboutPart(project, epic, key) {
  const form = place(key);
  const how = () => ({
    fields: [{ label: "Name", value: epic.name, rows: 1 },
      { label: "Description", value: epic.description, rows: 8,
        note: !epic.tickets.length && "Left empty, the epic goes: it has no tickets." }],
    words: "Save",
    unsaved: "The name and description have changes you have not saved.",
    save: (name, spec) => describe(project, epic, name, spec),
  });
  const act = !epic.closed && !form && opener("Edit", key, how, "the name and description");
  const says = epic.description ? prose(project, epic.description)
    : h("p", { class: "none" }, "Nobody has said what it is for.");
  return part("Description", { open: Boolean(form), act }, form || says,
    epic.closed && h("p", { class: "why" }, "Closed: nothing in it changes any more."));
}

function byState(project, some) {
  const states = [...STEPS.map(({ name, title }) => [title, name]), ["Done", "done"],
    ["Given up", "cancelled"]];
  return h("dl", { class: "states" }, states
    .map(([title, name]) => [title, some.filter((one) => column(one) === name)])
    .filter(([, here]) => here.length)
    .map(([title, here]) => [h("dt", null, title),
      h("dd", null, here.map((one) => ticketLink(project.id, one, true)))]));
}

function ticketsPart(project, epic, key) {
  const { done, total } = progress(epic), some = epic.tickets.length, writing = place(key);
  const act = [some > 0 && h("span", null, `${done} of ${total} done`),
    !epic.closed && !writing && opener("New ticket", key, () => newTicket(project, epic.name))];
  return part("Tickets", { figure: some || "", open: Boolean(writing), act }, writing,
    some ? byState(project, epic.tickets) : h("p", { class: "none" }, "It has no tickets yet."));
}

// The tickets in no epic never end being more: those to do, and those that ended, the last first.
function looseParts(project, { tickets }) {
  const { false: open = [], true: ended = [] } = Object.groupBy(tickets, over);
  const listed = (title, some, none) => part(title, { figure: some.length || "" },
    some.length ? byState(project, some) : h("p", { class: "none" }, none));
  return [[listed("Open", open, "Nothing is left to do.")],
    [listed("Ended", ended.toReversed(), "None has ended yet.")]];
}

// The documentation and the lessons that are still being written of an epic that was closed.
const writings = ({ id }, epic) => epic.writing.map((one) => h("a",
  { href: to.ticket(id, one.id) }, h("b", null, `#${one.id}`), ` ${capital(writing(one))}`));

async function ask(project, focus, what, moves) {
  const tell = teller();
  tell(null, { sure: "", focus });
  try {
    await order(project.id, what, moves);
  } catch (problem) {
    tell({ words: problem.message });
  }
  changed();
}

const trust = (project, epic, given) =>
  ask(project, "trust", { do: "trust", epic: epic.name, given });

function forget(project, epic) {
  const where = location.hash;
  ask(project, "forget", { do: "forget", epic: epic.name }, () => {
    drop(formsOf(`${project.id}/epic/${epic.name}`));
    if (location.hash === where) leave();
  });
}

// Puts the question for a yes, or takes it back.
function wonder(sure, focus) {
  Object.assign(now, { sure, focus, told: null });
  changed();
}
const question = (key, says, words, act) => [h("p", { id: "sure" }, says),
  h("button", { "class": "button", "data-key": `${key}/yes`, onclick: act }, words),
  h("button", { "class": "quiet", "data-key": `${key}/no`, "aria-describedby": "sure",
    onclick: () => wonder("", key) }, "Cancel")];

// One with tickets, also those that are over, keeps their history.
const deleting = (project, epic) => h("div", { class: "quits" }, now.sure === "forget"
  ? question("forget", "It goes with its description: nothing brings them back.", "Delete it",
    () => forget(project, epic))
  : h("button", { "class": "quiet", "data-key": "forget",
    onclick: () => wonder("forget", "forget/no") }, "Delete the epic"));

// Trust is given after a yes, because what waits for the reader goes on without them.
function trusting(project, epic) {
  const says = "From now on a verifier alone approves them, also those that wait for you now.";
  const sure = now.sure === "trust";
  return footOf(h("div", { class: "acts" },
    h("label", { class: "chooser" }, h("input", { type: "checkbox", "data-key": "trust",
      checked: epic.trusted || sure,
      onchange: () => (epic.trusted ? trust(project, epic, false)
        : sure ? wonder("", "trust") : wonder("trust", "trust/no")) }),
    "Trust this epic: its behaviour tests go on without your approval"),
    sure && question("trust", says, "Trust it", () => trust(project, epic, true)),
    now.told && h("p", { class: "error", role: "status" }, now.told.words),
    !epic.tickets.length && deleting(project, epic)));
}

const ways = (project, names) => names.map((name) =>
  h("a", { href: to.epic(project.id, name) }, h("b", null, name)));

export function epicPaper(project, name, epic) {
  const trail = [h("a", { href: to.project(project.id) }, project.name)];
  const facts = [["Follows", ways(project, epic.follows)],
    ["Followed by", ways(project, epic.leads)], ["Being written", writings(project, epic)]];
  if (!name) {
    const whole = "Proposals without an epic, audits and whatever else is of the whole project.";
    return [head(trail, "In no epic", null, whole), sheet(...looseParts(project, epic), facts)];
  }
  const { title, says, at } = stateOf(epic);
  const also = epic.writing.length > 0 ? ` ${capital(listed(epic.writing.map(writing)))}.` : "";
  const key = `${project.id}/epic/${name}`;
  return [
    head([...trail, "Epic"], epic.name, route(STATES.with(at, title), at, ""), says + also),
    sheet([aboutPart(project, epic, `${key}/edit`)],
      [ticketsPart(project, epic, `${key}/new`)], facts),
    !epic.closed && trusting(project, epic)];
}
