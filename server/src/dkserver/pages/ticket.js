// The paper of a ticket: what was asked, its notes, its behaviour tests and what happened. What
// it says is changed only while it waits for the reader's word; after that, notes are added.
import { to } from "./address.js";
import { waiting } from "./begin.js";
import { h } from "./draw.js";
import { foot, stopOf } from "./foot.js";
import { form, isBegun, opener, place, still } from "./forms.js";
import { head, linked, narrow, part, prose, route, sheet, ways } from "./paper.js";
import { answered, order } from "./server.js";
import { flip, opened } from "./state.js";
import { KINDS, over } from "./steps.js";
import { testsPart } from "./tests.js";
import { begun, capital, day, hour, lasted, lately, listed, short, told } from "./words.js";

const YOU = "the user"; // whoever reads this page, as the histories name them

// Why the text of a ticket does not change, or "" while it does.
function closed({ editable, step, behaviour }, epic) {
  if (editable) return "";
  if (["done", "cancelled"].includes(step)) return "Finished: nothing in it changes any more.";
  if (!behaviour || !["specify", "vet"].includes(step)) {
    return "Approved: what it asks for no longer changes. Add a note instead.";
  }
  return "Accepted: what it asks for does not change while its behaviour tests are written."
    + (epic?.trusted ? "" : " It can again when they wait for your approval.");
}

const waited = (ticket) => ({ ...ticket, follows: ticket.follows.map(({ id }) => id).join() });

function askedPart(at) {
  const { ticket, project } = at, key = `${at.key}/edit`, writing = place(key);
  const why = closed(ticket, project.epics.find(({ name }) => name === ticket.epic));
  const how = () => ({
    fields: [{ label: "Title", value: ticket.title, rows: 1 },
      { label: "Description", value: ticket.spec, rows: 8 },
      ...(ticket.kind === "proposed" ? [waiting(project, ticket.follows, ticket.id)] : [])],
    words: "Save",
    unsaved: "The title and description have changes you have not saved.",
    save: (title, spec, follows) => {
      still(waited(ticket), waited(at.fresh()), "title", "spec", "follows");
      return order(project.id, { do: "edit", ticket: ticket.id, title, spec, follows });
    },
  });
  const act = ticket.editable && !writing && opener("Edit", key, how, "the title and description");
  return part("What was asked", { open: Boolean(writing), act },
    writing || prose(project, ticket.spec), why && h("p", { class: "why" }, why));
}

function notesPart(at) {
  const { ticket, project } = at, key = `${at.key}/note`;
  const when = (moment) => (moment ? `, ${lately(told(moment))}` : "");
  const lines = ticket.notes.map(({ by, at: moment, text }) => h("li", null,
    h("b", null, `${by === YOU ? "You" : capital(by)}${when(moment)}`), linked(project, text)));
  // One that is half written stays when the ticket ends, for the reader to take the words
  const writing = (!over(ticket) || isBegun(key)) && form(key, {
    fields: [{ label: "Add a note", note: "Whoever works on it next reads it." }],
    words: "Add the note",
    quits: "",
    look: "",
    unsaved: "Your note is not added yet.",
    save: (note) => order(project.id, { do: "note", ticket: ticket.id, note }),
  });
  return part("Notes", { figure: lines.length || "" }, h("ul", { class: "notes" }, lines),
    writing || (!lines.length && h("p", { class: "none" }, "None.")));
}

// Whether a line says that the agent of a job that ended started it, or what it used there.
function isOfJob({ at, what }, n, lines, jobs) {
  const [, agent] = /^(\S+) (?:started$|used )/.exec(what) || [];
  const job = jobs.find((one) => one.agent === agent && one.ended >= at);
  return job && !lines.slice(n + 1).some((later) =>
    later.what === `${agent} started` && later.at <= job.ended);
}

// Whether it says why an agent did not do, or did not approve, what it was given.
const isAnswer = ({ at, what }, jobs) => jobs.some(({ answer, said, ended }) =>
  said && answer !== "done" && ended <= at && what.endsWith(`: ${said}`));

// What happened, a line each. A job is one line, at its end, in place of those that tell the
// same; those of a job that nobody told the end of stay.
function storyOf(history, jobs) {
  const all = history.map(([at, what]) => ({ at, what }));
  const own = all.filter((line, n) => !isOfJob(line, n, all, jobs) && !isAnswer(line, jobs));
  return [...jobs.map((job) => ({ at: job.ended, job })), ...own]
    .sort((a, b) => a.at.localeCompare(b.at));
}

// A long text is cut until the reader asks for the rest: before an edit by an agent, a line of
// the history keeps all that the ticket said, thousands of letters of it.
const LONG = 280;
function inShort(project, text, key) {
  if (text.length <= LONG) return linked(project, text);
  const whole = opened.has(key), cut = text.slice(0, LONG - 60).replace(/[\s,;:.]+\S*$/, "");
  return [linked(project, whole ? text : `${cut}…`), " ",
    h("button", { "class": "quiet", "data-key": key, "aria-expanded": String(whole),
      onclick: (event) => flip(opened, key, event) }, whole ? "Show less" : "Show all")];
}

// The tokens an agent was sent and those it wrote, or nothing before the first ones.
const used = ([sent, written]) =>
  (sent + written > 0 ? `${short(sent)} in, ${short(written)} out` : "");

function jobLine(project, key, { agent, step, answer, said, id, computer, took, spent }) {
  const words = `${answer}${said && answer !== "done" ? `: ${said}` : ""}`;
  return [
    h("td", null, h("a", { href: to.job(project.id, id) }, `${agent} at ${step}`), ": ",
      inShort(project, words, key)),
    h("td", { class: "soft" }, computer), h("td", { class: "figure" }, lasted(took)),
    h("td", { class: "figure" }, used(spent))];
}

function happenedPart({ project, ticket, key: of }) {
  const rows = storyOf(ticket.history, ticket.jobs).map(({ at, what, job }, n) => {
    const when = told(at), key = `${of}/happened/${n}`;
    return h("tr", null, h("td", { class: "soft", title: `${day(when)} ${hour(when)}` }, day(when)),
      job ? jobLine(project, key, job) : [h("td", null, inShort(project, capital(what), key)),
        h("td"), h("td"), h("td")]);
  });
  return part("What happened", { figure: rows.length }, h("table", { class: "happened" }, rows));
}

// How it is there, beside where it is on its route; what is not here is said as on the board.
const STANDING = {
  working({ project }, { worker, computer, since, spent }) {
    // The program does some steps itself, and then nobody writes
    const agent = project.agents.some(({ name, role }) => role && name === worker);
    const at = computer ? `${worker} on ${computer}` : worker;
    return [agent && computer ? h("a", { href: to.work(project.id, computer, worker),
      title: "What it is writing now" }, at) : at,
    ` since ${lately(begun(since))}`, used(spent) && `, tokens ${used(spent)}`];
  },
  held: ({ project }, { waits }) =>
    linked(project, `Waits for ${listed(waits.map((n) => `#${n}`))}`),
  stopped: (_, ticket) => stopOf(ticket).title,
  queued: ({ project }, { note }) => // the note is written for whoever reads the list
    linked(project, capital(note.replace("the user's", "your")) || KINDS.queued),
  done: () => "",
};
function standing(at) {
  const { kind, worker } = at.ticket, is = STANDING[kind]?.(at, at.ticket) ?? KINDS[kind];
  return worker && kind !== "working" ? [is, ", ", STANDING.working(at, at.ticket)] : is;
}

// The steps it goes through, with the two ends that are no step.
function stations({ step, steps, behaviour }) {
  const about = ["specify", "vet", "approve"];
  const own = steps.filter((name) => behaviour || !about.includes(name));
  return [...(step === "proposed" ? [step] : []), ...own, "done"];
}

function trail({ project, ticket: { epic, id } }) {
  return [h("a", { href: to.project(project.id) }, project.name),
    h("a", { href: to.epic(project.id, epic) }, epic || "In no epic"), h("span", null, `#${id}`)];
}

export function ticketPaper(project, which, data) {
  const at = { project, ticket: data, key: `${project.id}/${which}`,
    fresh: () => answered(`p/${project.id}/ticket/${which}`).data };
  const steps = stations(data);
  const attempts = data.attempts > 0 && !over(data) && String(data.attempts);
  // Where there is room for one column only, a question is read, and answered, as its first part.
  const decision = foot(at), leads = narrow.matches && data.kind === "stopped";
  return [
    head(trail(at), data.title, route(steps.map(capital), steps.indexOf(data.step), data.kind),
      standing(at)),
    sheet([askedPart(at), notesPart(at)], [testsPart(at), happenedPart(at)],
      [["Follows", ways(project.id, data.follows)], ["Followed by", ways(project.id, data.leads)],
        ["Computer", data.computer], ["Attempts", attempts]], leads && decision),
    !leads && decision];
}
