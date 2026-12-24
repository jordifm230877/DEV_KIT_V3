// What was merged and spent: today, this week, this month and this year, each beside the
// periods before it. Pointing at one of those, or going to it with the arrows, has its line
// say that one instead.
import { h } from "./draw.js";
import { UNITS, called, periods, today } from "./periods.js";
import { answered } from "./server.js";
import { changed, now } from "./state.js";
import { small } from "./team.js";
import { capital, short } from "./words.js";

export const NUMBERS = `numbers/${Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC"}`;

function read(unit, back) {
  if ((now.period?.unit === unit ? now.period.back : 0) === back) return;
  now.period = back ? { unit, back } : null;
  changed();
}

// A row of bars, one for each period and the last for this one. Its scale is its own.
function strip(unit, all, of, chosen, acts) {
  const most = Math.max(...all.map(({ sums }) => sums[of]), 1);
  return h("span", { class: "strip", ...acts }, all.map(({ back, sums }) =>
    h("i", { class: back === chosen && "read" }, sums[of] > 0
      && h("b", { style: `height: ${Math.max(8, 100 * sums[of] / most)}%` }))));
}

// What the pointer is over; on a touch screen what was touched stays until something else is.
const pointing = (unit, all) => {
  const over = ({ currentTarget, clientX }) => {
    const { left, width } = currentTarget.getBoundingClientRect();
    const n = Math.floor((clientX - left) / width * all.length);
    read(unit, all[Math.max(0, Math.min(all.length - 1, n))].back);
  };
  const leaves = ({ pointerType }) => pointerType !== "touch" && read(unit, 0);
  return { onpointermove: over, onpointerdown: over, onpointerleave: leaves };
};

function keys(unit, all, chosen) {
  const last = all[0].back;
  const to = { ArrowLeft: chosen + 1, ArrowRight: chosen - 1, Home: last, End: 0 };
  return (event) => {
    if (!(event.key in to)) return;
    event.preventDefault();
    read(unit, Math.max(0, Math.min(last, to[event.key])));
  };
}

function line(unit, days) {
  const all = periods(days, unit, today(), small.matches ? 9 : 14);
  const chosen = now.period?.unit === unit ? Math.min(now.period.back, all[0].back) : 0;
  const one = all.find(({ back }) => back === chosen), name = called(unit, one);
  const [merged, sent, written] = one.sums, over = pointing(unit, all);
  const says = `${name}: ${merged} merged, ${short(sent)} tokens in, ${short(written)} out`;
  const slides = { ...over, role: "slider", tabindex: 0, "data-key": `numbers/${unit}`,
    "aria-label": `Merged and spent, by ${unit}`, "aria-valuemin": -all[0].back, "aria-valuemax": 0,
    "aria-valuenow": -chosen, "aria-valuetext": says, onkeydown: keys(unit, all, chosen),
    onblur: () => read(unit, 0) };
  return h("tr", { class: chosen > 0 && "before" }, h("th", { scope: "row" }, name),
    h("td", null, strip(unit, all, 0, chosen, slides)), h("td", { class: "figure" }, merged),
    h("td", { "aria-hidden": "true" }, strip(unit, all, 1, chosen, over)),
    h("td", { class: "figure" }, short(sent)), h("td", { class: "figure" }, short(written)));
}

// The numbers of the projects that are shown, added up.
export function numbers(shown) {
  const { ok, data } = answered(NUMBERS);
  if (!ok) return h("p", { class: "none" }, `${capital(data.error)}.`);
  const days = shown.flatMap(({ id }) => data.projects[id] || []);
  return h("section", { class: "numbers", "aria-label": "Merged and spent" }, h("table", null,
    h("thead", null, h("tr", null,
      h("th", { scope: "col" }, h("h2", null, "Merged and spent")),
      h("th", { scope: "col", colspan: 2, title: "Tickets whose work joined their project" },
        "PRs merged"),
      h("th", { scope: "col", colspan: 2,
        title: "What the agents were sent, with what they were sent again at every step" },
      "Tokens in"),
      h("th", { scope: "col", title: "What the agents wrote" }, "Tokens out"))),
    h("tbody", null, UNITS.map((unit) => line(unit, days)))));
}
