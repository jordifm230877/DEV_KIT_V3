// What is written for the first time: an epic, on a paper of its own, and a ticket, in its epic.
import { to } from "./address.js";
import { h } from "./draw.js";
import { form } from "./forms.js";
import { head } from "./paper.js";
import { order } from "./server.js";
import { over } from "./steps.js";

// The headings the agents write under, laid out to be filled in; the reader may write otherwise.
const EPIC = ["Goal:", "Includes:", "Excludes:"];
const TICKET = ["Wanted:", "Acceptance criteria:", "Out of scope:"];
const laid = (headings) => headings.join("\n\n\n");

// A text without the headings that nothing was written under.
export function filled(text, headings) {
  const any = `^(?:${headings.join("|")})`;
  return text.replace(new RegExp(`${any}\\s*(?=${any}|(?![^]))`, "gm"), "").trim();
}
export const oneLine = (name) => name.trim().replace(/\s+/g, " ");

export function epicBegun(project) {
  const save = (name, spec) => {
    const where = location.hash;
    return order(project.id, { do: "begin", name, spec: filled(spec, EPIC) },
      () => location.hash === where && location.replace(to.epic(project.id, oneLine(name))));
  };
  return [
    head([h("a", { href: to.project(project.id) }, project.name)], "New epic", null,
      "Its tickets are written in it once it is begun."),
    h("div", { class: "sheet alone" }, h("div", { class: "pane" }, form(beginKey(project.id), {
      fields: [{ label: "Name", rows: 1 },
        { label: "Description", value: laid(EPIC), rows: 8, caret: EPIC[0].length + 1 }],
      words: "Begin the epic",
      quits: "",
      unsaved: "The new epic is not saved yet.",
      save,
    })))];
}
export const beginKey = (id) => `${id}/begin`;

// The tickets that one can wait for: those of its project that are not over, by their epic, and
// those it `follows` that are.
export function waiting(project, follows, self) {
  const open = (some) => some.filter((one) => !over(one) && one.id !== self);
  const groups = [...project.epics.map(({ name, tickets }) => ({ name, some: open(tickets) })),
    { name: "In no epic", some: open(project.loose) }];
  const there = new Set(groups.flatMap(({ some }) => some.map(({ id }) => id)));
  groups.push({ name: "Finished", some: follows.filter(({ id }) => !there.has(id)) });
  return {
    label: "Waits for",
    note: "It starts once each of these is merged or given up.",
    groups: groups.filter(({ some }) => some.length),
    value: follows.map(({ id }) => id),
  };
}

export const newTicket = (project, epic) => ({
  fields: [{ label: "Title", rows: 1 },
    { label: "Description", value: laid(TICKET), rows: 8, caret: TICKET[0].length + 1 },
    waiting(project, [])],
  words: "Propose the ticket",
  says: "It waits as a proposal until you accept it.",
  unsaved: "The new ticket is not saved yet.",
  save: (title, spec, follows) => order(project.id,
    { do: "add", title, spec: filled(spec, TICKET), epic, follows }),
});
