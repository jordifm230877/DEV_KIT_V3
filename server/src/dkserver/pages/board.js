// The board of one project: what waits for the reader, the agents of the computers working
// on it now, and its epics with their tickets. Drawn with what `page.js` holds.

function extra(ticket) {
  if (ticket.worker) return `${ticket.worker} since ${ticket.since.slice(11)}`;
  if (ticket.waits.length) return `waits for ${ticket.waits.map((n) => `#${n}`).join(", ")}`;
  return ticket.attempts ? `${ticket.attempts} attempt${ticket.attempts > 1 ? "s" : ""}` : "";
}

function row(ticket) {
  const step = ["done", "cancelled", "proposed"].includes(ticket.kind) ? "" : ` at ${ticket.step}`;
  return h("a", { class: "row", href: inside(`/ticket/${ticket.id}`) },
    h("span", { class: "id" }, `#${ticket.id}`), state(ticket),
    h("span", {}, ticket.title, h("span", { class: "extra" }, step)),
    h("span", { class: "extra" }, extra(ticket)));
}

// Have an epic's behaviour tests go on to the coder unapproved, or wait for the reader again.
function trusting(one) {
  const words = one.trusted ? "Withdraw trust" : "Trust";
  const sure = `Trust ${one.name}? The behaviour tests of its tickets will go on to the coder `
    + "once a verifier approves them, without your approval.";
  const press = h("button", { class: "small", type: "button" }, words);
  press.addEventListener("click", async (event) => {
    event.preventDefault(); // it sits in the line that opens and closes the epic
    if (!one.trusted && !confirm(sure)) return;
    await order({ do: "trust", epic: one.name, given: !one.trusted });
    if (told.bad) alert(told.text);
  });
  return press;
}

// The line that opens and closes an epic: its name, what is so of it, and how far it is.
function heading(one, total) {
  return h("summary", {},
    h("span", { class: "name" }, one.name || "Without an epic"),
    one.closed && h("span", { class: "chip" }, "closed"),
    one.trusted && h("span", { class: "chip" }, "trusted"),
    one.name && !one.closed && trusting(one),
    one.follows.map((name) => h("span", { class: "chip" }, `after ${name}`)),
    progress(one.done, total));
}

function epic(one) {
  const total = one.tickets.filter((ticket) => ticket.kind !== "cancelled").length;
  const open = folded.has(one.name) ? folded.get(one.name) : !one.closed && one.done < total;
  const card = h("details", { class: "epic card", open }, heading(one, total),
    one.description && h("div", { class: "about" }, prose(one.description)),
    one.tickets.map(row));
  card.addEventListener("toggle", () => folded.set(one.name, card.open));
  return card;
}

// An agent and the computer it is on; one that is on a ticket leads to what it is doing.
function agent(one, titles) {
  const name = `${one.name} · on ${one.computer}`;
  return h("div", { class: `agent card ${one.ticket ? "busy" : ""}` },
    one.ticket ? h("a", { class: "name", href: worked(one) }, name)
      : h("div", { class: "name" }, name),
    h("div", { class: "doing" }, one.ticket
      ? [link(one.ticket), ` ${titles.get(one.ticket) || ""}, since ${one.since.slice(11)}`]
      : "free"),
    one.spent && h("div", { class: "spent" }, one.spent));
}

function board(data) {
  const tickets = data.epics.flatMap((one) => one.tickets);
  const titles = new Map(tickets.map((ticket) => [ticket.id, ticket.title]));
  const yours = ["stopped", "proposed"].flatMap((kind) => tickets.filter((ticket) => ticket.kind === kind));
  where.textContent = `${tickets.length} tickets, ${yours.length} waiting for you`;
  return [
    h("h2", {}, "Needs you"),
    yours.length ? yours.map((ticket) => waiting(ticket)) : empty("Nothing is waiting for you."),
    h("h2", {}, "Agents"),
    data.agents.length
      ? h("div", { class: "agents" }, data.agents.map((one) => agent(one, titles)))
      : empty("No computer is working on this project now."),
    h("h2", {}, "Epics and tickets"),
    data.epics.length ? data.epics.map(epic) : empty("No tickets yet."),
  ];
}
