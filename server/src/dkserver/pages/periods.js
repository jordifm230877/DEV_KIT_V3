// The days, weeks, months and years that end with today, and what each adds up to. A day is
// written "2026-12-25": such days compare as text, and no clock or time zone touches them.

const two = (n) => String(n).padStart(2, "0");
export const today = (now = new Date()) =>
  `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;

// Moves a date to the first day of its period, or of the one so many before it.
const FIRST = {
  day: (date, back) => date.setUTCDate(date.getUTCDate() - back),
  week: (date, back) => date.setUTCDate(date.getUTCDate() - (date.getUTCDay() + 6) % 7 - 7 * back),
  month: (date, back) => date.setUTCMonth(date.getUTCMonth() - back, 1),
  year: (date, back) => date.setUTCFullYear(date.getUTCFullYear() - back, 0, 1),
};
export const UNITS = Object.keys(FIRST);

function first(unit, last, back) {
  const date = new Date(`${last}T00:00Z`);
  FIRST[unit](date, back);
  return date.toISOString().slice(0, 10);
}

// The last periods of a unit, the oldest first, each with the `day` it began and its `sums`. They
// go back to the first day anything is known of, and are `most` at most.
export function periods(days, unit, last, most = 14) {
  const known = days.reduce((least, [day]) => (day < least ? day : least), last);
  const found = [];
  for (let back = 0; back < most; back += 1) {
    const from = first(unit, last, back);
    const until = back ? first(unit, last, back - 1) : "9999";
    const inside = days.filter(([day]) => from <= day && day < until);
    const sums = [1, 2, 3].map((n) => inside.reduce((sum, line) => sum + line[n], 0));
    found.unshift({ back, day: from, sums });
    if (from <= known) break;
  }
  return found;
}

const NOW = { day: "Today", week: "This week", month: "This month", year: "This year" };
const BEFORE = { day: "Yesterday", week: "Last week", month: "Last month", year: "Last year" };
const SHAPE = {
  day: { weekday: "short", day: "numeric", month: "short" },
  week: { day: "numeric", month: "short" },
  month: { month: "long", year: "numeric" },
  year: { year: "numeric" },
};

export function called(unit, { back, day }) {
  if (back < 2) return (back ? BEFORE : NOW)[unit];
  const date = new Date(`${day}T00:00Z`);
  const words = date.toLocaleDateString("en-GB", { ...SHAPE[unit], timeZone: "UTC" });
  return unit === "week" ? `Week of ${words}` : words;
}
