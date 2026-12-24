// What the reader did on the page that the server is not told of, and the way to have the
// page drawn again after it changes.
import { recall, remember } from "./words.js";

export const opened = new Set(); // the lists that were unfolded
export const folded = new Set(recall("folded", [])); // the projects whose rows were folded
export const picked = new Set(recall("picked", [])); // the only projects to show; none is all

// Of the moment: the key of what takes the focus after the next redraw, what the last decision
// said, which decision waits for a yes, and the period the numbers are read at.
export const now = { focus: "", told: null, sure: "", period: null };

let draw = () => {}, waiting = false;
export const drawnBy = (whole) => { draw = whole; };

export function changed() {
  if (waiting) return;
  waiting = true;
  queueMicrotask(() => {
    waiting = false;
    draw();
  });
}

// Puts a key in a set, or takes it out; what was pressed keeps the focus.
export function flip(set, key, { currentTarget }) {
  if (!set.delete(key)) set.add(key);
  now.focus = currentTarget.dataset.key;
  changed();
}

export function fold(id, event) {
  flip(folded, id, event);
  remember("folded", [...folded]);
}

// Shows a project or hides it; with all of them picked there is nothing to hide.
export function pick(id, all) {
  if (!picked.delete(id)) picked.add(id);
  if (all.every((one) => picked.has(one))) picked.clear();
  remember("picked", [...picked]);
  changed();
}

export function pickAll() {
  picked.clear();
  remember("picked", []);
  changed();
}

export const shownOf = (projects) => {
  const some = projects.filter((one) => picked.has(one.id));
  return some.length ? some : projects;
};
