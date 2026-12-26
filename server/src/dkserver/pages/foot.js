// The foot of a ticket's paper: what the reader can decide about it now, as the commands of
// those names would, and what came of the last decision.
import { leave } from "./address.js";
import { h } from "./draw.js";
import { drop, form, formsOf, isBegun, place, unsaved, wentOn, written } from "./forms.js";
import { linked } from "./paper.js";
import { order, server } from "./server.js";
import { changed, now, teller } from "./state.js";
import { column } from "./steps.js";
import { NO_TESTS, areLeft } from "./tests.js";
import { capital } from "./words.js";

// Why a ticket stopped: its agent asks or cannot go on, its work could not join the project, or
// it was sent back as many times as it may.
export function stopOf(ticket) {
  const { note } = ticket, [, word, words] = /^(question|blocked): ([^]*)$/.exec(note) || [];
  if (word) return { title: capital(word), words, asks: true };
  const title = column(ticket) === "merge" ? "Not merged" : "Out of attempts";
  return { title, words: note, asks: false };
}

// The decisions there are for a ticket, by what it is. `asks` is the question to put before one
// is carried out, which is `needed` or may be left empty; `sure` what to confirm; `main` the
// usual one; `quiet` one to keep out of the way; after the `last` ones it is over, and `gone`
// says that nothing of it is left.
const PAUSE = { name: "pause", words: "Pause", quiet: true, order: { do: "pause" } };
const GIVE_UP = { name: "give-up", words: "Give up", quiet: true, last: true,
  order: { do: "cancel" }, sure: "Its unmerged work is thrown away." };
const CHOICES = {
  proposed: ({ behaviour }) => [
    { name: "accept", words: "Accept", main: true, order: { do: "approve" } },
    behaviour && { name: "accept-untested", words: "Accept without behaviour tests",
      order: { do: "approve", tests: false } },
    { name: "turn-down", words: "Turn down", order: { do: "reject" }, last: true, needed: true,
      asks: "Why not?" },
    { name: "delete", words: "Delete", quiet: true, last: true, gone: true,
      order: { do: "delete" }, sure: "It goes with its history: nothing brings it back." }],
  yours: (ticket) => {
    const left = areLeft(ticket);
    return [
      { name: "approve", main: true, order: { do: "approve" }, sure: !left && NO_TESTS,
        words: left ? "Approve the behaviour tests" : "Approve without behaviour tests" },
      { name: "send-back", words: "Send them back", order: { do: "reject" }, needed: true,
        asks: "What must the tester change?" },
      GIVE_UP];
  },
  stopped: (ticket) => {
    const { asks } = stopOf(ticket);
    return [
      { name: asks ? "answer" : "retry", main: true, order: { do: "retry" }, needed: asks,
        words: asks ? "Send it on with this answer" : "Send it on",
        asks: asks ? "Your answer" : "What whoever goes on should know, if anything" },
      GIVE_UP];
  },
  paused: () => [{ name: "retry", words: "Send it on", main: true, order: { do: "retry" } },
    GIVE_UP],
  done: () => [],
  cancelled: () => [],
};
const choicesOf = (ticket) =>
  (CHOICES[ticket.kind]?.(ticket) || [PAUSE, GIVE_UP]).filter(Boolean);
const keyOf = (at, { name }) => `${at.key}/decide/${name}`;
const keysOf = (at) => choicesOf(at.ticket).map((choice) => keyOf(at, choice));

// What is half written stops a decision that would throw it away, and takes the focus. A note
// can still be added after most of them, and waits.
function finishFirst(at, { last }) {
  const half = formsOf(at.key).find((key) => written(key) && !key.includes("/decide/")
    && (last || !key.endsWith("/note")));
  if (!half) return;
  now.focus = `${half}/box`;
  throw new Error(unsaved(half));
}

// A proposal goes in an epic before it is accepted: the one it is in, or the one picked here
// while there is one of that name.
const filed = new Map(); // by the key of its ticket: the epic picked, and whether it is a new one
const openOf = ({ epics }) => epics.filter((epic) => !epic.closed).map(({ name }) => name);
function pickedOf({ key, project, ticket }) {
  const picked = filed.get(key);
  const stands = picked && (picked.fresh || openOf(project).includes(picked.name));
  return stands ? picked : { name: ticket.epic };
}
function epicOf(at) {
  const { name, fresh } = pickedOf(at);
  return fresh ? name.trim() : name;
}

// Puts a proposal that is accepted in the epic picked for it.
async function file({ project, ticket }, epic) {
  if (!epic) throw new Error("Put it in an epic first.");
  if (epic === ticket.epic) return;
  await order(project.id, { do: "move", ticket: ticket.id, epic });
}

async function decide(at, choice, note = "") {
  const { project, ticket, key } = at, tell = teller();
  finishFirst(at, choice);
  if (choice.needed && !note.trim()) throw new Error("Write a few words first.");
  if (ticket.kind === "proposed" && choice.order.do === "approve") await file(at, epicOf(at));
  const where = location.hash;
  const words = await order(project.id, { ...choice.order, ticket: ticket.id, note },
    () => choice.gone && location.hash === where && leave());
  if (!choice.gone) {
    tell({ words, after: at.fresh().history.length }, { sure: "", focus: "told" });
  }
  drop([...keysOf(at), ...formsOf(key).filter((one) => !isBegun(one))]);
  filed.delete(key);
}

const asking = (at, choice) => ({
  fields: [{ label: choice.asks }],
  words: choice.words,
  look: choice.main ? "main" : "save",
  save: (note) => decide(at, choice, note),
});

// A decision asks for words, or for a yes, before it is carried out; the second press is the yes.
async function press(at, choice) {
  const key = keyOf(at, choice), tell = teller();
  if (server.busy) return;
  now.told = null;
  try {
    finishFirst(at, choice);
    if (choice.asks) {
      form(key, asking(at, choice));
      now.focus = `${key}/box`;
    } else if (choice.sure && now.sure !== choice.name) {
      Object.assign(now, { sure: choice.name, focus: `${key}/no` });
    } else await decide(at, choice);
  } catch (problem) {
    tell({ words: problem.message, wrong: true });
  }
  if (wentOn()) now.focus = "";
  changed();
}

function chooser(at) {
  const { key, ticket, project } = at, mine = pickedOf(at);
  const pick = (name, fresh) => {
    filed.set(key, { name, fresh });
    now.told = null;
    changed();
  };
  const chosen = ({ target }) => {
    if (target.value === "new") now.focus = `${key}/epic/new`;
    pick(target.value === "new" ? "" : target.value.slice(1), target.value === "new");
  };
  const names = [...new Set([ticket.epic, ...openOf(project)])].filter(Boolean);
  return [
    h("label", { class: "chooser" }, "Epic", h("select", { "data-key": `${key}/epic`,
      value: mine.fresh ? "new" : `=${mine.name}`, onchange: chosen },
    !ticket.epic && h("option", { value: "=" }, "Choose an epic"),
    names.map((name) => h("option", { value: `=${name}` }, name)),
    h("option", { value: "new" }, "A new epic"))),
    mine.fresh && h("label", { class: "chooser" }, "Its name", h("input", { value: mine.name,
      "data-key": `${key}/epic/new`, oninput: ({ target }) => pick(target.value, true) }))];
}

const button = (at, choice) => h("button", { "class": choice.quiet ? "quiet"
  : `button ${choice.main ? "main" : ""}`, "data-key": keyOf(at, choice),
onclick: () => press(at, choice) }, choice.words);

// The question for a yes takes the place of its own side only: the others stay where they were.
function side(at, some) {
  const one = some.find(({ name }) => name === now.sure);
  if (!one) return some.map((choice) => button(at, choice));
  const quits = () => {
    Object.assign(now, { sure: "", focus: keyOf(at, one) });
    changed();
  };
  return [h("p", { id: "sure" }, one.sure),
    h("button", { "class": "button", "data-key": `${keyOf(at, one)}/yes`,
      onclick: () => press(at, one) }, one.words),
    h("button", { "class": "quiet", "data-key": `${keyOf(at, one)}/no`, "aria-describedby": "sure",
      onclick: quits }, "Cancel")];
}

// What came of the last decision, until something else happens to the ticket.
function says({ ticket }) {
  const { wrong, after, words } = now.told || {};
  return words && (wrong || after === ticket.history.length) && h("p", {
    "class": wrong ? "error" : "told", role: "status", tabindex: -1, "data-key": "told" }, words);
}

// What was half written for a decision that somebody took first: the reader may want the words.
function late(at) {
  const left = formsOf(at.key).filter((key) =>
    key.includes("/decide/") && !keysOf(at).includes(key) && isBegun(key));
  return left.length > 0 && [
    h("p", { class: "none" }, "This was decided meanwhile. What you wrote is still here:"),
    left.map(place)];
}

export const footOf = (...inside) =>
  h("div", { "class": "foot", "aria-busy": server.busy && "true" }, inside);

// What stopped the ticket, and at once the box to answer in.
function answering(at, answer, quiet) {
  const { title, words } = stopOf(at.ticket);
  return [h("p", null, h("b", { class: "call" }, title)),
    h("p", { class: "stop" }, linked(at.project, words)),
    h("div", { class: "answer" }, form(keyOf(at, answer), { ...asking(at, answer), quits: "" }),
      h("div", { class: "quits" }, says(at), side(at, quiet)))];
}

export function foot(at) {
  const choices = choicesOf(at.ticket), usual = choices.filter(({ quiet }) => !quiet);
  const quiet = choices.filter((choice) => choice.quiet);
  const answer = usual.find((choice) => choice.main && choice.asks), unsent = late(at);
  if (answer) return footOf(answering(at, answer, quiet), unsent);
  const writing = usual.map((choice) => place(keyOf(at, choice))).find(Boolean);
  const proposal = at.ticket.kind === "proposed", said = says(at);
  return (choices.length > 0 || said || unsent) && footOf(unsent,
    h("div", { class: "acts" }, writing || [proposal && chooser(at), side(at, usual)], said,
      h("div", { class: "quits" }, side(at, quiet))));
}
