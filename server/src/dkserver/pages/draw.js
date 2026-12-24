// How the page is drawn: elements built from their words, and a redraw that touches only what
// changed, because a selection, the caret and a place scrolled to live in the elements.

const DRAWN = ["svg", "path"];
const does = new WeakMap(); // what each element does when something happens to it, by what

// An element listens once and does what is kept for it here: a redraw puts there what the
// fresh one does, so that nothing acts on what was true when it was first drawn.
function hears(node, type, action) {
  if (!does.has(node)) does.set(node, {});
  const all = does.get(node);
  if (!(type in all)) node.addEventListener(type, (event) => all[type]?.(event));
  all[type] = action;
}

const OWN = ["value", "checked"]; // what a box holds is no attribute of it once it was used
const nothing = (one) => one === null || one === undefined || one === false;

// h("button", { class: "main", onclick: f }, "Words", child). Text stays text: what somebody
// wrote is never read as markup. What is null, undefined or false is left out; lists are opened.
export function h(tag, attrs, ...children) {
  const node = DRAWN.includes(tag) ? document.createElementNS("http://www.w3.org/2000/svg", tag)
    : document.createElement(tag);
  node.append(...children.flat(9).filter((child) => !nothing(child)));
  for (const [name, value] of Object.entries(attrs || {})) {
    if (nothing(value)) continue;
    if (name.startsWith("on")) hears(node, name.slice(2), value);
    else if (OWN.includes(name) && tag !== "option") node[name] = value;
    else node.setAttribute(name, value === true ? "" : value);
  }
  return node;
}

const PATHS = {
  fold: "M2 4l4 4 4-4",
  into: "M1 6h9M6.5 2.5L10 6 6.5 9.5",
  close: "M2 2l8 8M10 2l-8 8",
  pause: "M4 2v8M8 2v8",
  pen: "M2 10l.6-2.6L8.4 1.6l2 2L4.6 9.4z",
};
export const mark = (name) => h("svg",
  { "class": "mark", viewBox: "0 0 12 12", "aria-hidden": "true" }, h("path", { d: PATHS[name] }));

// Has an element look like the fresh one and do what it does.
function settleItself(old, fresh) {
  for (const { name } of [...old.attributes]) {
    if (!fresh.hasAttribute(name)) old.removeAttribute(name);
  }
  for (const { name, value } of fresh.attributes) {
    if (old.getAttribute(name) !== value) old.setAttribute(name, value);
  }
  const acts = does.get(fresh) || {};
  for (const type of Object.keys({ ...does.get(old), ...acts })) hears(old, type, acts[type]);
}

function settleInside(old, fresh) {
  const next = [...fresh.childNodes];
  [...old.childNodes].forEach((child, n) => (next[n] ? settle(child, next[n]) : child.remove()));
  old.append(...next.slice(old.childNodes.length));
  for (const name of OWN) if (old[name] !== fresh[name]) old[name] = fresh[name];
}

// Has what is drawn become the fresh drawing. Two elements are the same one when their tag and
// their key agree. One with `data-form` holds a form, which belongs to who is writing in it.
export function settle(old, fresh) {
  if (old.nodeName !== fresh.nodeName || old.dataset?.key !== fresh.dataset?.key) {
    old.replaceWith(fresh);
  } else if (old.nodeType === Node.TEXT_NODE) {
    if (old.data !== fresh.data) old.data = fresh.data;
  } else {
    settleItself(old, fresh);
    if (!old.dataset.form) settleInside(old, fresh);
  }
}
