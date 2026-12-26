// Writing. A form is one element from its opening until it is saved or cancelled: it is kept
// here under its key, and a redraw only gives it its place.
import { h } from "./draw.js";
import { changed, now } from "./state.js";

// By key: the form's `node`, `unsaved`, what to say when it is left, and whether one `quits` it
const forms = new Map();

export const place = (key) => forms.has(key) && h("div", { "data-form": key });
export const formsOf = (at) => [...forms.keys()].filter((key) => key.startsWith(`${at}/`));
export const unsaved = (key) => forms.get(key).unsaved;
export const drop = (keys) => keys.forEach((key) => forms.delete(key));

function isWritten(box) {
  if (box.type === "checkbox") return box.checked !== box.defaultChecked;
  if (box.tagName === "SELECT") return !box.selectedOptions[0].defaultSelected;
  return box.tagName !== "BUTTON" && box.value !== box.defaultValue;
}
export const isBegun = (key) =>
  forms.has(key) && [...forms.get(key).node.elements].some(isWritten);
// Only what stands on the page counts: what a form was about may be gone meanwhile.
export const written = (key) => isBegun(key) && forms.get(key).node.isConnected;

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

// The form somebody is in and can take back, as nothing is written in it yet: its key.
export const idle = () => [...forms.keys()].find((key) => {
  const { node, quits } = forms.get(key);
  return quits && node.contains(document.activeElement) && !isBegun(key);
});

// Whether the reader went on to write somewhere else than in a form: there the focus stays.
export const wentOn = (node) => document.activeElement.matches("textarea, input, select")
  && !node?.contains(document.activeElement);

// Stops what a form would write over what somebody else wrote since it was opened on `before`.
export function still(before, is, ...parts) {
  if (parts.every((part) => is[part] === before[part])) return;
  throw new Error("Somebody changed it since you began. Cancel to see what it says now.");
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

// Tickets to choose any number of, in `groups` with a name. What it says is their numbers.
function manyOf({ groups, value }, key) {
  const line = ({ id, title }) => {
    const box = h("input", { type: "checkbox", value: id });
    box.defaultChecked = value.includes(id);
    return h("label", null, box, h("span", null, `#${id} ${title}`));
  };
  const sends = (event) => event.key === "Enter" && event.preventDefault();
  return h("div", { "class": "many", "data-key": key, onkeydown: sends },
    groups.map(({ name, some }) => [h("p", null, name), some.map(line)]),
    !groups.length && h("p", null, "There is no ticket to wait for."));
}
const isMany = (box) => box.matches(".many");
const saidIn = (box) => (!isMany(box) ? box.value
  : [...box.querySelectorAll(":checked")].map(({ value }) => Number(value)));

// A box to write in; what is `secret` is not shown, and `choices` are a list to choose from.
function boxOf(field, key) {
  const { value, choices, secret } = field;
  if (field.groups) return manyOf(field, key);
  if (secret) return h("input", { "type": "password", autocomplete: "off", "data-key": key });
  return !choices ? writingBox(field, key) : h("select", { "data-key": key },
    choices.map(([says, words]) => h("option", { value: says, selected: says === value }, words)));
}

// While what is written is on its way nothing is added to it.
function busy(node, boxes, is) {
  if (is) node.setAttribute("aria-busy", "true");
  else node.removeAttribute("aria-busy");
  for (const box of boxes) box[isMany(box) ? "inert" : "readOnly"] = is;
}

// Where one goes on in a form that was refused: the first box with nothing in it.
const goesOn = (boxes) => boxes.find((box) => box.value?.trim() === "") || boxes[0];

// Sends what is written. The form ends when that is done, and stays with the reason when it was
// refused.
async function send(key, node, boxes, save) {
  if (node.hasAttribute("aria-busy")) return;
  const error = node.querySelector(".error");
  now.told = null;
  error.textContent = "";
  busy(node, boxes, true);
  try {
    await save(...boxes.map(saidIn));
    if (forms.get(key)?.node === node) forms.delete(key);
    now.focus ||= key;
  } catch (problem) {
    error.textContent = problem.message;
    if (!now.focus && !wentOn(node)) goesOn(boxes)?.focus();
  }
  if (wentOn(node)) now.focus = "";
  busy(node, boxes, false);
  changed();
}

// Opens a form, unless it is open, and gives its place. `save` is given what each field says.
// One with nothing to write in asks for a yes: it begins at the way out, so that a key pressed
// twice is no yes.
export function form(key, about) {
  if (forms.has(key)) return place(key);
  const { fields = [], says, words, save, quits = "Cancel", look = "save" } = about;
  const first = `${key}/box`, boxes = fields.map((field, n) => boxOf(field, n ? null : first));
  const error = h("p", { class: "error", role: "alert" });
  const again = () => {
    error.textContent = "";
  };
  const node = h("form", { class: "writing", oninput: again },
    fields.map(({ label, note, groups }, n) => h(...(groups
      ? ["fieldset", null, h("legend", null, label)] : ["label", null, label]),
    note && h("small", null, note), boxes[n])),
    says && h("p", null, says),
    h("div", { class: "acts" },
      h("button", { class: `button ${look}` }, words),
      quits && h("button", { "type": "button", "class": "quiet", onclick: () => cancel(key),
        "data-key": boxes.length ? null : first }, quits),
      error));
  node.addEventListener("submit", (event) => {
    event.preventDefault();
    send(key, node, boxes, save);
  });
  forms.set(key, { node, unsaved: about.unsaved, quits });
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
