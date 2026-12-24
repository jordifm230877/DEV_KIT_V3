// Writing. A form is one element from its opening until it is saved or cancelled: it is kept
// here under its key, and a redraw only gives it its place.
import { h } from "./draw.js";
import { changed, now } from "./state.js";

const forms = new Map(); // by key: the form's `node`, and `unsaved`, what to say when it is left

export const place = (key) => forms.has(key) && h("div", { "data-form": key });
export const formsOf = (at) => [...forms.keys()].filter((key) => key.startsWith(`${at}/`));
export const unsaved = (key) => forms.get(key).unsaved;
export const drop = (keys) => keys.forEach((key) => forms.delete(key));

const isWritten = (box) => (box.tagName === "SELECT" ? !box.selectedOptions[0].defaultSelected
  : box.tagName !== "BUTTON" && box.value !== box.defaultValue);
// Only what stands on the page counts: what a form was about may be gone meanwhile.
export function written(key) {
  const { node } = forms.get(key);
  return node.isConnected && [...node.elements].some(isWritten);
}

// Those in a part of the page that is left, unless something is written in them.
export const dropUnwritten = (within) =>
  drop([...forms.keys()].filter((key) => within.contains(forms.get(key).node) && !written(key)));
export const dropAllBut = (kept) => drop([...forms.keys()].filter((key) => key !== kept));

// Puts each form in its place, once the page is drawn.
export function seat(within) {
  for (const spot of within.querySelectorAll("[data-form]")) {
    const { node } = forms.get(spot.dataset.form);
    if (spot.firstChild !== node) spot.replaceChildren(node);
  }
}

// The form somebody is writing in, unless they already wrote: its key, to take it back.
export function idle() {
  const key = [...forms.keys()].find((one) => forms.get(one).node.contains(document.activeElement));
  return key && !written(key) ? key : "";
}

export function cancel(key) {
  forms.delete(key);
  Object.assign(now, { told: null, focus: key });
  changed();
}

// One of a single row holds one line, and Enter there saves it.
function writingBox({ value = "", rows = 2, code, caret = 0 }, key) {
  const saves = (event) => {
    const whole = rows === 1 || event.ctrlKey || event.metaKey;
    if (event.key !== "Enter" || !whole || event.isComposing) return;
    event.preventDefault();
    event.target.form.requestSubmit();
  };
  const box = h("textarea", { rows, class: code && "code", spellcheck: code && "false",
    style: `min-height: calc(${rows}lh + 18px)`, "data-key": key, onkeydown: saves }, value);
  box.setSelectionRange(caret, caret);
  return box;
}

// A box to write in; what is `secret` is not shown, and `choices` are a list to choose from.
function boxOf(field, key) {
  const { value, choices, secret } = field;
  if (secret) return h("input", { "type": "password", autocomplete: "off", "data-key": key });
  return !choices ? writingBox(field, key) : h("select", { "data-key": key },
    choices.map(([says, words]) => h("option", { value: says, selected: says === value }, words)));
}

// Sends what is written. The form ends when that is done, and stays with the reason when it was
// refused.
async function send(key, node, boxes, save) {
  if (node.hasAttribute("aria-busy")) return;
  const error = node.querySelector(".error");
  now.told = null;
  error.textContent = "";
  node.setAttribute("aria-busy", "true");
  try {
    await save(...boxes.map((box) => box.value));
    if (forms.get(key)?.node === node) forms.delete(key);
    now.focus ||= key;
  } catch (problem) {
    error.textContent = problem.message;
    if (!now.focus) (boxes.find((box) => !box.value.trim()) || boxes[0])?.focus();
  }
  node.removeAttribute("aria-busy");
  changed();
}

// Opens a form, unless it is open, and gives its place. `save` is given what each field says.
export function form(key, about) {
  if (forms.has(key)) return place(key);
  const { fields = [], says, words, save, quits = "Cancel", look = "save" } = about;
  const boxes = fields.map((field, n) => boxOf(field, n ? null : `${key}/box`));
  const error = h("p", { class: "error", role: "alert" });
  const again = () => {
    error.textContent = "";
  };
  const node = h("form", { class: "writing", oninput: again },
    fields.map(({ label, note }, n) =>
      h("label", null, label, note && h("small", null, note), boxes[n])),
    says && h("p", null, says),
    h("div", { class: "acts" },
      h("button", { "class": `button ${look}`, "data-key": boxes.length ? null : `${key}/box` },
        words),
      quits && h("button", { type: "button", class: "quiet", onclick: () => cancel(key) }, quits),
      error));
  node.addEventListener("submit", (event) => {
    event.preventDefault();
    send(key, node, boxes, save);
  });
  forms.set(key, { node, unsaved: about.unsaved });
  return place(key);
}

// A button that opens a form, and gets the focus back when the form ends. `how` is asked when
// it is pressed, for what stands there then.
export const opener = (words, key, how, about) => h("button", {
  "class": "quiet",
  "data-key": key,
  "aria-label": about && `${words} ${about}`,
  onclick: () => {
    form(key, how());
    now.focus = `${key}/box`;
    changed();
  },
}, words);
