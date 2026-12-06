// The front page: what waits for the reader in every project first, then the agents that
// are working now, then the projects. Drawn with what `page.js` holds.

const many = (count, one) => `${count} ${one}${count === 1 ? "" : "s"}`;

// An agent that is on a ticket; its card leads to what it is doing there.
function working(agent, one) {
  return h("div", { class: "agent card busy" },
    h("a", { class: "name", href: worked(agent, one.id) }, agent.name), " ",
    h("span", { class: "chip" }, one.name),
    h("div", { class: "doing" }, link(agent.ticket, one.id),
      ` ${agent.title} (${agent.step}) · on ${agent.computer} since ${agent.since.slice(11)}`),
    agent.spent && h("div", { class: "spent" }, agent.spent));
}

// The line of one project, which leads to its board.
function listing(one) {
  const needs = one.needs.length;
  return h("a", { class: "row project", href: inside("", one.id) },
    h("span", { class: "name" }, one.name),
    needs > 0 && h("span", { class: "chip hot" }, `${needs} need${needs === 1 ? "s" : ""} you`),
    one.computers.length
      ? h("span", { class: "chip on" }, `working on ${one.computers.join(", ")}`)
      : h("span", { class: "chip" }, "nobody working"),
    progress(one.done, one.total));
}

function home(data) {
  const all = data.projects;
  const needs = all.flatMap((one) => one.needs.map((ticket) => waiting(ticket, one.id, one.name)));
  const agents = all.flatMap((one) => one.working.map((agent) => working(agent, one)));
  where.textContent = `${many(all.length, "project")}, ${many(needs.length, "ticket")} waiting for you`;
  if (!all.length) return [empty("No projects yet.")];
  return [
    h("h2", {}, "Needs you"),
    needs.length ? needs : empty("Nothing is waiting for you."),
    h("h2", {}, "Working now"),
    agents.length ? h("div", { class: "agents" }, agents) : empty("Nobody is working now."),
    h("h2", {}, "Projects"),
    h("div", { class: "card" }, all.map(listing)),
  ];
}
