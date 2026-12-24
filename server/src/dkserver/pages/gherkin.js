// A file of behaviour tests as scenarios that are changed one by one. The file is kept line by
// line: what is not touched stays as its writer left it.

const HEAD = new RegExp("^\\s*(Feature|Rule|Background|Scenario Outline|Scenario Template"
  + "|Scenario|Example)\\s*:(.*)$");
const TABLE = /^\s*(Examples|Scenarios)\s*:(.*)$/;
const QUOTES = /^\s*("""|```)/;
const STEP = /^\s*(Given|When|Then|And|But|\*)(?:\s+(.*))?$/;
const plain = (name) => name.trim().replace(/\s+/g, " ");
export const blank = (line) => !line.trim();
const above = (line) => /^\s*[@#]/.test(line); // a tag or a comment: of what comes after it

// The lines of a text, each with whether it is inside a quoted text, where no word is Gherkin's.
// Only the marks that began one end it: a script it quotes may hold the others.
function quoted(lines) {
  let by = "";
  return lines.map((line) => {
    const [, marks] = QUOTES.exec(line) || [];
    if (!marks || (by && marks !== by)) return by !== "";
    by = by ? "" : marks;
    return true;
  });
}

// Where what is of a heading begins: at the first of the tags and comments above it.
function startOf(lines, head) {
  let from = head;
  for (let n = head - 1; n >= 0 && (blank(lines[n]) || above(lines[n])); n -= 1) {
    if (above(lines[n])) from = n;
  }
  return from;
}

// Where it ends, before the `next` one: after its last words, which are at least the heading.
function endOf(lines, next) {
  let to = next;
  while (blank(lines[to - 1])) to -= 1;
  return to;
}

// What a file is made of: each heading with its lines.
function partsOf(lines) {
  const parts = [], quotes = quoted(lines);
  lines.forEach((line, n) => {
    const [, word, name] = (!quotes[n] && HEAD.exec(line)) || [];
    if (word) parts.push({ word, title: plain(name), from: startOf(lines, n), head: n });
  });
  parts.forEach((part, n) => {
    part.to = endOf(lines, parts[n + 1]?.from ?? lines.length);
  });
  return parts;
}

// A file: the part that names its `feature`, the `background` of all, and its `groups`: first
// what is under no rule, then each rule; `start` is the line where a group's scenarios begin.
export function read(text) {
  const lines = text.split("\n");
  const file = { lines, feature: null, background: null,
    groups: [{ rule: null, background: null, scenarios: [], start: 0 }] };
  for (const part of partsOf(lines)) {
    const group = file.groups.at(-1);
    if (part.word === "Rule") {
      file.groups.push({ rule: part, background: null, scenarios: [], start: part.to });
    } else if (part.word === "Feature" || part.word === "Background") {
      if (part.word === "Feature") file.feature = part;
      else (group.rule ? group : file).background = part;
      group.start = part.to;
    } else group.scenarios.push(part);
  }
  return file;
}

const lead = (line) => /^\s*/.exec(line)[0];

// Lines without the space they all begin with.
export function flat(lines) {
  const least = Math.min(...lines.filter((line) => !blank(line)).map((line) => lead(line).length));
  return lines.map((line) => line.slice(Math.min(least, lead(line).length))).join("\n");
}

const set = (text, space) =>
  text.trim().split("\n").map((line) => (blank(line) ? "" : space + line));
const joined = (lines) => `${lines.join("\n").trimEnd()}\n`;

// The text of the file with other words in place of a scenario's.
export function changed({ lines }, { from, to, head }, text) {
  return joined([...lines.slice(0, from), ...set(text, lead(lines[head])), ...lines.slice(to)]);
}

// The text of the file without a scenario; none at all when it was the last one.
export function removed(file, one) {
  if (file.groups.flatMap((group) => group.scenarios).length < 2) return "";
  let { to } = one;
  while (to < file.lines.length && blank(file.lines[to])) to += 1;
  return joined([...file.lines.slice(0, one.from), ...file.lines.slice(to)]);
}

// The text of the file with a scenario after a line, and an empty line around it unless it is
// to stand `close`. One in a rule stands two spaces inside it.
export function added(file, group, at, text, close = false) {
  const like = group.scenarios[0], heading = group.rule || file.feature;
  const space = like ? lead(file.lines[like.head])
    : `${heading ? lead(file.lines[heading.head]) : ""}  `;
  const after = file.lines.slice(at), apart = close ? [] : [""];
  return joined([...file.lines.slice(0, at), ...apart, ...set(text, space),
    ...(blank(after[0] || "") ? [] : apart), ...after]);
}

// What a file says when none of its scenarios is left: where the reader's first one goes.
export function bare(text) {
  const { lines, groups } = read(text);
  const gone = groups.flatMap((group) => group.scenarios);
  return joined(lines.filter((_, n) => !gone.some(({ from, to }) => from <= n && n < to)));
}

export const TEMPLATE = "Scenario: \n  Given \n  When \n  Then ";
export const titleOf = (text) => partsOf(text.split("\n"))[0]?.title || "";

const isOdd = (line) => ![STEP, TABLE, /^\s*\|/].some((known) => known.test(line));
const isBare = (line) => STEP.test(line) && !STEP.exec(line)[2];

// What keeps a text from being a scenario, by the parts it has and its `words`, the lines that
// say something; and what is told of each.
const FAULTS = [
  [(parts, words) => !/^(Scenario.*|Example)$/.test(parts[0]?.word) || !HEAD.test(words[0]),
    "Begin with “Scenario:” and what it shows."],
  [([one]) => !one.title, "Give the scenario a name after “Scenario:”."],
  [(parts) => parts.length > 1, "Write one scenario at a time."],
  [(_, words) => words.slice(1).some(isOdd),
    (words) => `This line begins with no word of Gherkin: “${plain(words.slice(1).find(isOdd))}”.`],
  [(_, words) => words.some(isBare), "One line has only its first word."],
  [(_, words) => !words.some((line) => /^\s*Then\s/.test(line)),
    "Say what the user sees, in a line that begins with “Then”."],
  [([one], words) => /(Outline|Template)$/.test(one.word)
    && !words.some((line) => TABLE.test(line)), "An outline needs its “Examples:” table."],
];

// Why a text is not one scenario that can be kept, or "".
export function wrong(text) {
  const lines = text.trim().split("\n"), parts = partsOf(lines);
  const quotes = quoted([...lines, ""]);
  if (quotes.at(-1)) return "A quoted text has no end: close it with the marks that begin it.";
  const words = lines.filter((line, n) => !quotes[n] && !blank(line) && !above(line));
  const [, says] = FAULTS.find(([is]) => is(parts, words)) || ["", ""];
  return typeof says === "string" ? says : says(words);
}

// What the cells of a line say, where “\\|” is a bar of theirs.
const cellsOf = (line) => line.trim().replace(/^\||(?<!\\)\|$/g, "").split(/(?<!\\)\|/)
  .map((cell) => cell.replaceAll("\\|", "|"));

// The lines under a heading as the page draws them, each with its `kind` and its words.
export function linesOf(lines) {
  const quotes = quoted(lines);
  return lines.map((line, n) => {
    if (quotes[n]) return { kind: "quote", line };
    if (/^\s*\|/.test(line)) return { kind: "cells", cells: cellsOf(line) };
    const [, word, rest = ""] = STEP.exec(line) || TABLE.exec(line) || [];
    if (word) return { kind: "step", word, rest };
    return { kind: HEAD.test(line) ? "head" : blank(line) ? "blank" : "note", line: line.trim() };
  }).filter(({ kind }) => !["head", "blank"].includes(kind));
}
