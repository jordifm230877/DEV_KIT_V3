// The behaviour tests of a ticket, scenario by scenario. While they wait for the reader's
// approval, the reader writes scenarios, changes those there are, and removes them saying why.
import { h } from "./draw.js";
import { isBegun, opener, place, still, wentOn } from "./forms.js";
import { TEMPLATE, added, bare, blank, changed, flat, linesOf, read, removed, titleOf, wrong }
  from "./gherkin.js";
import { part } from "./paper.js";
import { order, server } from "./server.js";
import { changed as redraw, now, teller } from "./state.js";
import { count } from "./words.js";

const REMOVED = "removed", WRITTEN = "written";
const gone = ({ mark }) => mark?.did === REMOVED;

// What a scenario of the test-writer's is called now: the reader may have named it anew.
const called = (title, marks) => Object.keys(marks).find((name) =>
  marks[name].did === "changed" && marks[name].was === title) || title;

// The scenarios there are in a group and, where they were in it, those the reader removed.
function withGone(file, was, n, marks) {
  const each = ({ lines }) => (one) => ({ one, lines, mark: marks[one.title] });
  const all = file.groups[n].scenarios.map(each(file));
  const before = (was.groups[n]?.scenarios || []).map(each(was));
  before.forEach((some, k) => {
    if (!gone(some)) return;
    const ahead = k > 0 && called(before[k - 1].one.title, marks);
    all.splice(all.findIndex(({ one }) => one.title === ahead) + 1, 0, some);
  });
  return all;
}

// A file as the reader goes over it, group by group. One with nothing left is what its writer
// left of it without the scenarios. `marks` say what the reader did, by the name each scenario
// has now.
function overlaid({ name, text, was, marks }) {
  const file = read(text || bare(was)), before = read(was);
  if (!file.feature) return { name, text, file, groups: [], whole: true };
  const groups = file.groups.map((group, n) =>
    ({ group, n, all: withGone(file, before, n, marks) }));
  // What is under no rule is a group too: it shows when something is in it, or there is no other
  const shown = groups.filter(({ all, n }) => n > 0 || all.length > 0 || groups.length < 2);
  return { name, text, file, groups: shown };
}

const filesOf = (ticket) => ticket.tests.map(overlaid);
const every = ({ groups }) => groups.flatMap(({ all }) => all);
const left = (files) => files.flatMap(every).filter((each) => !gone(each));
const says = ({ whole, file }) => whole && !file.lines.every(blank);
const isLeft = (files) => left(files).length > 0 || files.some(says);
export const areLeft = (ticket) => isLeft(filesOf(ticket));

// ---- What the reader does to a file. It is done to the file as it is by then, which may no
// longer be what it was when the form was opened; the order has all that it is to say, and all
// that it said, so that what was done meanwhile is not undone.
function check(why) {
  if (why) throw new Error(why);
}

function found(at, name, title) {
  const file = filesOf(at.fresh()).find((one) => one.name === name);
  const each = file && every(file).find(({ one }) => one.title === title);
  check((!file || (title && !each)) && "It is no longer there: somebody changed these tests.");
  return { file, each };
}

const send = (at, file, did, title, text, more) => order(at.project.id,
  { do: "scenario", ticket: at.ticket.id, file: file.name, was: file.text, did, title, text,
    ...more });

// Refuses what cannot stand in this file: names tell the scenarios of a file apart, and one the
// reader named anew is known by the name it had too.
function fits(file, text, own = "") {
  check(wrong(text));
  const title = titleOf(text), others = every(file).filter(({ one }) => one.title !== own);
  check(others.some(({ one, mark }) => [one.title, mark?.was].includes(title))
    && "This file has, or had, a scenario of that name. Give this one another.");
}

const writes = (at, name, n) => ({
  fields: [{ label: "Your scenario, in Gherkin", value: TEMPLATE, rows: 5, code: true,
    caret: TEMPLATE.indexOf("\n") }],
  words: "Add the scenario",
  unsaved: "Your new scenario is not added yet.",
  save: (text) => {
    const { file } = found(at, name), { group } = file.groups.find((some) => some.n === n);
    fits(file, text);
    const last = group.scenarios.at(-1)?.to ?? group.start;
    return send(at, file, WRITTEN, titleOf(text), added(file.file, group, last, text));
  },
});

const textOf = ({ one: { from, to }, lines }) => flat(lines.slice(from, to));

const changes = (at, name, { one: { title } }, before) => ({
  fields: [{ label: "The scenario, in Gherkin", value: before, rows: 4, code: true }],
  words: "Save the scenario",
  unsaved: `The scenario “${title}” has changes you have not saved.`,
  save: async (text) => {
    const { file, each } = found(at, name, title), next = titleOf(text);
    still([before], [textOf(each)], 0);
    fits(file, text, title);
    await send(at, file, "changed", title, changed(file.file, each.one, text), { name: next });
    now.focus = `${at.key}/tests/${name}/${next}/change`;
  },
});

function removes(at, name, { one: { title }, mark }) {
  const own = mark?.did === WRITTEN;
  return {
    fields: own ? [] : [{ label: "Why do you remove it? The agents read this." }],
    says: own && "You wrote it: nobody is told that it was here.",
    words: "Remove the scenario",
    unsaved: `You began to remove the scenario “${title}”.`,
    save: async (why = "") => {
      check(!own && !why.trim() && "Say why, so that no agent writes it again.");
      const { file, each } = found(at, name, title);
      const { n } = file.groups.find(({ all }) => all.includes(each));
      await send(at, file, REMOVED, title, removed(file.file, each.one), { why });
      now.focus = `${at.key}/tests/${name}/${own ? `${n}/new` : `${title}/back`}`;
    },
  };
}

// A scenario goes back after the one it followed, or to where those of its group begin, as close
// to what is above it as it was.
function putBack(at, name, title) {
  const { file, each } = found(at, name, title);
  const { group, all } = file.groups.find((some) => some.all.includes(each));
  const before = all.slice(0, all.indexOf(each)).filter((other) => !gone(other)).at(-1);
  const { from } = each.one, close = from > 0 && !blank(each.lines[from - 1]);
  const whole = added(file.file, group, before?.one.to ?? group.start, textOf(each), close);
  return send(at, file, "put back", title, whole);
}

// ---- How it is drawn.
export function steps(lines) {
  const made = [];
  for (const { kind, word, rest, cells, line } of linesOf(lines)) {
    if (kind === "cells") {
      if (made.at(-1)?.tagName !== "TABLE") made.push(h("table", { class: "examples" }));
      const table = made.at(-1), tag = table.rows.length ? "td" : "th";
      table.append(h("tr", null, cells.map((words) => h(tag, null, words.trim()))));
    } else if (kind === "step") {
      made.push(h("p", { class: "step" }, h("b", null, word), h("span", null, rest.trim())));
    } else made.push(h(kind === "quote" ? "pre" : "p", { class: "none" }, line));
  }
  return made;
}

const MINE = { [WRITTEN]: "Written by you", changed: "Changed by you" };
// What the reader does to a scenario is kept by its name.
const TWINS = "Another has this name too: send them back to have them told apart.";

function goneScenario(at, name, { one, mark, lines }, key) {
  const back = async () => {
    const tell = teller();
    if (server.busy) return;
    try {
      await putBack(at, name, one.title);
      now.focus = `${key}/remove`;
    } catch (problem) {
      tell({ words: problem.message, wrong: true });
    }
    if (wentOn()) now.focus = "";
    redraw();
  };
  return h("article", { class: "scenario gone" },
    h("header", null, h("h5", null, h("span", null, "–"), " ", one.title), at.ticket.approval
      && h("button", { "class": "quiet", "data-key": `${key}/back`,
        "aria-label": `Put back “${one.title}”`, onclick: back }, "Put back")),
    h("p", null, "Removed by you: ", mark.why), steps(lines.slice(one.from, one.to)));
}

const acts = (at, name, each, key) => [
  opener("Change", `${key}/change`, () => changes(at, name, each, textOf(each)),
    `“${each.one.title}”`),
  opener("Remove", `${key}/remove`, () => removes(at, name, each), `“${each.one.title}”`)];

const headed = ({ one, mark }, number, inside) => h("header", null,
  h("h5", null, h("span", null, number), " ", one.title),
  mark && h("span", { class: "tag" }, MINE[mark.did]), inside);

function scenario(at, name, each, number, twins) {
  const { one, lines } = each, key = `${at.key}/tests/${name}/${one.title}`;
  if (gone(each)) return goneScenario(at, name, each, key);
  const changing = place(`${key}/change`), removing = place(`${key}/remove`);
  const free = at.ticket.approval && !changing && !removing;
  return h("article", { class: "scenario" },
    headed(each, number, free && !twins && acts(at, name, each, key)),
    free && twins && h("p", { class: "none" }, TWINS),
    changing || steps(lines.slice(one.from, one.to)), removing);
}

function groupOf(at, name, { group: { rule, background }, all, n }, body, numbers, shared) {
  const key = `${at.key}/tests/${name}/${n}/new`;
  const words = rule ? "Write a scenario under this rule" : "Write a scenario";
  return h("section", null,
    rule && [h("h4", { class: "rule" }, h("span", null, "Rule"), " ", rule.title), body(rule)],
    background && body(background),
    all.map((each) => scenario(at, name, each, numbers.get(each), shared.has(each.one.title))),
    (at.ticket.approval || isBegun(key)) && h("div", { class: "write" },
      place(key) || opener(words, key, () => writes(at, name, n))));
}

// A file with no “Feature:” is in another language, or is no Gherkin: it is only read.
const wholeFile = (name, { lines }) => h("div", { class: "feature" },
  h("p", { class: "file" }, name), h("p", { class: "none" }, UNREAD),
  h("pre", { class: "whole" }, lines.join("\n")));

function testFile(at, { name, file, groups, whole }, numbers) {
  if (whole) return wholeFile(name, file);
  const { feature, background, lines } = file;
  const body = ({ from, to }) => steps(lines.slice(from, to));
  const names = left([{ groups }]).map(({ one }) => one.title);
  const shared = new Set(names.filter((title, n) => names.indexOf(title) !== n));
  return h("div", { class: "feature" },
    h("h4", null, feature.title), body(feature), h("p", { class: "file" }, name),
    background && h("div", { class: "before" },
      h("p", { class: "none" }, "Before each scenario"), body(background)),
    groups.map((some) => groupOf(at, name, some, body, numbers, shared)));
}

const UNREAD = "The page cannot tell its scenarios apart: this is all it says.";
export const NO_TESTS = "No scenario is left: it would be coded without behaviour tests.";

function none({ behaviour, step, steps: all }) {
  if (!behaviour || !all.includes("specify")) return "This ticket has none.";
  return ["proposed", "specify"].includes(step) ? "Not written yet."
    : "None were kept with this ticket.";
}

// `at` is what the paper is of: the `project`, the `ticket`, how to get it `fresh` and the `key`
// its forms begin with.
export function testsPart(at) {
  const files = filesOf(at.ticket), some = left(files);
  const numbers = new Map(some.map((each, n) => [each, n + 1]));
  const act = some.length > 0 ? h("span", null, count(some.length, "scenario"))
    : at.ticket.approval && !isLeft(files) && h("p", { class: "error" }, NO_TESTS);
  const drawn = files.map((file) => testFile(at, file, numbers));
  const open = drawn.some((one) => one.querySelector("[data-form]"));
  return part("Behaviour tests", { figure: some.length || "", open, act },
    drawn.length ? drawn : h("p", { class: "none" }, none(at.ticket)));
}
