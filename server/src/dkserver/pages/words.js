// How the page puts numbers, names and times into words, and what the browser remembers.

export const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const capital = (words) => words.charAt(0).toUpperCase() + words.slice(1);
export const listed = (names) => (names.length < 2 ? names.join("")
  : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`);

// So many tokens, in three figures at most: 950, 34k, 1.2M, 13B.
export function short(n) {
  const units = [["B", 1e9], ["M", 1e6], ["k", 1e3]];
  const [unit, size] = units.find(([, each]) => n >= 0.9995 * each) || ["", 1];
  const some = n / size;
  return `${unit && some < 9.95 ? some.toFixed(1).replace(".0", "") : Math.round(some)}${unit}`;
}

// The server tells every time in UTC and the reader reads it on their own clock. When an agent
// began is told as the clock of its computer says it, which is read as if it were theirs.
export const told = (at) => new Date(`${at.replace(" ", "T")}Z`);
export const begun = (since) => new Date(since.replace(" ", "T"));

export const hour = (date) =>
  date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });

export function day(date) {
  const year = date.getFullYear() === new Date().getFullYear() ? undefined : "numeric";
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year });
}

export const lately = (date) => (date.toDateString() === new Date().toDateString() ? hour(date)
  : `${day(date)} ${hour(date)}`);

export function lasted(seconds) {
  const minutes = Math.round(seconds / 60);
  if (minutes < 1) return `${seconds} s`;
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

// A private window keeps nothing: there what is chosen lasts while the page is open.
export function remember(name, value) {
  try {
    localStorage.setItem(name, JSON.stringify(value));
  } catch { /* nothing is kept */ }
}

export function recall(name, otherwise) {
  try {
    return JSON.parse(localStorage.getItem(name)) ?? otherwise;
  } catch {
    return otherwise;
  }
}
