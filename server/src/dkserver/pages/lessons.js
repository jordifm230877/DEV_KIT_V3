// What the projects learned: every lesson with whose it is, the tickets it came from and how
// many were given it since. The reader writes lessons, changes them and takes them out.
import { to } from "./address.js";
import { h } from "./draw.js";
import { opener, place } from "./forms.js";
import { linked } from "./paper.js";
import { answered, order } from "./server.js";
import { now } from "./state.js";
import { count, day, told } from "./words.js";

const WHOSE = [["coder", "The coder"], ["tester", "The tester"], ["tester, coder", "Both"]];
const FOR = { coder: "Coder", tester: "Tester", "tester, coder": "Tester and coder" };

const lessonsOf = ({ id }) => answered("lessons").data.projects[id] || [];

// A lesson that changes becomes the first of them all: the reader is taken there.
async function save(project, { lesson }, said) {
  const before = lessonsOf(project).map((one) => one.lesson);
  await order(project.id, { do: "learn", lesson, ...said });
  const made = lesson && lessonsOf(project).find((one) => !before.includes(one.lesson));
  if (made) now.focus = `${project.id}/lessons/${made.lesson}/change`;
}

const writes = (project, one, words, says) => ({
  fields: [
    { label: "Who is given it", choices: WHOSE, value: one.whose },
    { label: "What to do, or not to do", value: one.text, rows: 3 },
    { label: "The kind of mistake it prevents", note: "It may be left empty.",
      value: one.prevents }],
  says,
  words,
  save: (whose, text, prevents) => save(project, one, { whose, text, prevents }),
});

const NEW = { lesson: "", whose: "coder", text: "", prevents: "" };
const LONG = "A lesson is one line of 40 words at most, with who is given it, what it prevents and"
  + " the tickets it came from.";
const ANEW = `${LONG} One that changes is a new lesson: whether it helps is counted from now on.`;

function acts(project, one, key) {
  return h("div", { class: "acts" },
    opener("Change", `${key}/change`, () => writes(project, one, "Save the lesson", ANEW),
      `“${one.text}”`),
    opener("Remove", `${key}/remove`, () => ({
      says: "No agent is given it from now on. Remove it?",
      words: "Remove the lesson",
      quits: "Keep it",
      save: () => order(project.id, { do: "unlearn", lesson: one.lesson }),
    }), `“${one.text}”`));
}

function row(project, one) {
  const key = `${project.id}/lessons/${one.lesson}`;
  const changing = place(`${key}/change`), form = changing || place(`${key}/remove`);
  const from = one.tickets.length ? linked(project, one.tickets.map((n) => `#${n}`).join(", "))
    : "Written by hand";
  const since = one.since && day(told(one.since));
  return h("tr", null,
    h("td", { "data-name": "For" }, FOR[one.whose] || "Nobody"),
    h("td", { class: "lesson" }, !changing && h("p", null, linked(project, one.text)),
      !changing && one.prevents && h("p", { class: "none" }, "Prevents: ", one.prevents), form),
    h("td", { "data-name": "From" }, from),
    h("td", { "data-name": "Kept since", "class": "soft" }, since),
    h("td", { "data-name": "Given to", "class": "figure" }, count(one.given, "ticket")),
    h("td", null, !form && acts(project, one, key)));
}

function chapter(project, kept, inside) {
  const key = `${project.id}/lessons/new`, writing = place(key);
  const heads = ["For", "Lesson", "From", "Kept since", "Given to", ""];
  return h("section", { "class": "list", "aria-label": project.name },
    h("header", null,
      h("h2", null, inside ? count(kept.length, "lesson")
        : h("a", { href: to.lessons(project.id) }, project.name)),
      !inside && h("span", null, count(kept.length, "lesson")),
      !writing && opener("Write a lesson", key,
        () => writes(project, NEW, "Add the lesson", LONG), inside ? null : `for ${project.name}`)),
    writing,
    kept.length > 0 ? h("table", { class: "lessons" },
      h("thead", null, h("tr", null, heads.map((name) =>
        h("th", { scope: "col", "class": name === "Given to" && "figure" }, name)))),
      h("tbody", null, kept.map((one) => row(project, one))))
      : !writing && h("p", { class: "none" }, "This project keeps no lesson yet."));
}

export function lessons(shown, inside) {
  const all = shown.reduce((sum, one) => sum + lessonsOf(one).length, 0);
  return h("div", { class: "text" },
    !inside && h("p", { class: "lead" }, h("b", null, count(all, "lesson")),
      shown.length > 1 && ` in ${count(shown.length, "project")}`),
    h("p", { class: "none" }, "What earlier work taught. A tester or a coder is given those that",
      " fit their ticket."),
    shown.map((project) => chapter(project, lessonsOf(project), inside)));
}
