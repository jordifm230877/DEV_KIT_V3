// The page's talk with its server. Every two seconds it asks again for what is being shown, and
// it passes on what the reader decides. Both go with the code the reader once typed.
import { changed } from "./state.js";
import { capital } from "./words.js";

const EVERY = 2000, LONG = 20_000; // milliseconds between two looks, and for one answer to come
const MOST = 40; // answers kept: what was seen a moment ago is drawn at once when it is back
const answers = new Map();
// `lost` while it does not answer, `at` when it last did, `busy` from an order until the page has
// what it changed
export const server = { locked: false, refused: false, lost: false, at: null, busy: false };

let code = "", wanted = () => [], last = 0, next = 0;
try {
  code = localStorage.getItem("code") || "";
} catch { /* a private window keeps nothing */ }

const send = (what, sent = {}) => fetch(`api/${what}`, {
  ...sent,
  headers: { "Content-Type": "application/json", "X-Code": code },
  signal: AbortSignal.timeout(LONG),
});

// Opens the page with a code, or locks it with none. Whatever a header cannot carry is not one
// of the server's codes: sent, it would look as if the server were not answering.
export async function unlock(typed, refused = false) {
  const known = /^[\x21-\x7e]+$/.test(typed);
  code = known ? typed : "";
  server.locked = !known;
  server.refused = refused || Boolean(typed && !known);
  answers.clear();
  try {
    if (known) localStorage.setItem("code", code);
    else localStorage.removeItem("code");
  } catch { /* it lasts while the page is open */ }
  if (known) await look();
  else changed();
}

// What was last answered to a question: { ok, data, at }, or nothing yet. One that was refused
// has why as `data.error`.
export const answered = (what) => answers.get(what);

async function asked([what, every]) {
  const before = answers.get(what);
  if (before && Date.now() - before.at < every) return [what, before];
  const answer = await send(what);
  if (answer.status === 401) return [what, null];
  return [what, { ok: answer.ok, data: await answer.json(), at: Date.now() }];
}

// Asks for all that is wanted now, and once more some time after it came. What a later look
// overtook is too old to be drawn: it was asked before an order, or at another address.
export async function look() {
  clearTimeout(next);
  if (!code) return;
  last += 1;
  const mine = last;
  try {
    const found = await Promise.all(wanted().map(asked));
    if (mine !== last) return;
    if (found.some(([, answer]) => !answer)) {
      unlock("", true);
      return;
    }
    for (const [what, answer] of found) {
      answers.delete(what); // the ones asked last stay the longest
      answers.set(what, answer);
    }
    for (const what of [...answers.keys()].slice(0, -MOST)) answers.delete(what);
    server.lost = false;
    server.at = new Date();
  } catch {
    if (mine !== last) return;
    server.lost = true;
  }
  next = setTimeout(look, EVERY);
  changed();
}

// Begins to look. `questions` says what the page needs now: a list of [what, how many
// milliseconds an answer to it is good for].
export function begin(questions) {
  wanted = questions;
  // Locked, or opened, in one tab of the browser it is so in all of them
  addEventListener("storage", ({ key, newValue }) => key === "code" && unlock(newValue || ""));
  unlock(code);
}

async function carriedOut(project, what) {
  const about = { method: "POST", body: JSON.stringify(what) };
  let answer, words;
  try {
    answer = await send(`p/${encodeURIComponent(project)}/order`, about);
    words = await answer.json();
  } catch {
    throw new Error("The server did not answer. See whether it was done before you try again.");
  }
  if (answer.status === 401) unlock("", true);
  if (!answer.ok) throw new Error(capital(words.error));
  return words.said;
}

// Asks the server to do something in a project. Gives what it says once the page has what
// it changed, or throws an Error with why it was not done. `moves` goes first to where what
// was changed is found from now on.
export async function order(project, what, moves = () => {}) {
  server.busy = true;
  changed();
  try {
    const said = await carriedOut(project, what);
    moves();
    await look();
    return said;
  } finally {
    server.busy = false;
  }
}
