// The steps a ticket goes through and the states an epic is in, in the words of the page. The
// server says where each ticket is and what it is to the reader; the rest is worked out here.

export const STEPS = [
  { name: "proposed", title: "Proposed", who: "you",
    says: "An agent suggests it. You accept it or turn it down." },
  { name: "specify", title: "Specify", who: "tester",
    says: "A tester writes its behaviour tests." },
  { name: "vet", title: "Vet", who: "verifier", says: "A verifier reads the behaviour tests." },
  { name: "approve", title: "Approve", who: "you",
    says: "You approve the behaviour tests, change them or send them back." },
  { name: "code", title: "Code", who: "coder", says: "A coder builds it." },
  { name: "check", title: "Check", who: "program", says: "The program runs the project's checks." },
  { name: "verify", title: "Verify", who: "verifier", says: "A verifier judges the work." },
  { name: "merge", title: "Merge", who: "program", says: "The work joins the project." },
];

// Work on the whole project has steps of its own; each stands where its like is done.
const LIKE = { audit: "code", report: "merge", document: "code", correct: "code",
  publish: "merge", weigh: "verify", learn: "code", confirm: "verify", keep: "merge",
  suite: "check", triage: "code" };
export const column = (ticket) => LIKE[ticket.step] || ticket.step;

// What a ticket is to the reader, by the kind the server gives it.
export const KINDS = { proposed: "Proposed", yours: "Waits for your approval",
  stopped: "Stopped: needs your answer", paused: "Paused by you", working: "Being worked on",
  held: "Waits for other tickets", queued: "In the queue", done: "Done", cancelled: "Given up" };
export const over = (ticket) => ["done", "cancelled"].includes(ticket.step);
export const needs = (ticket) => ["yours", "stopped"].includes(ticket.kind);

// Every ticket the board has of a project, with the epic it is in, or null.
export const tickets = (project) => [
  ...project.epics.flatMap((epic) => epic.tickets.map((ticket) => ({ project, epic, ticket }))),
  ...project.loose.map((ticket) => ({ project, epic: null, ticket })),
];

// The states of an epic, in order, and what each says. “Ready to close” stands over the last two.
export const STATES = ["Proposed", "Preparing", "Building", "Closing", "Closed"];
export const READY = "Ready to close";
const SAYS = {
  Proposed: "None of its tickets has been accepted yet.",
  Preparing: "Its first tickets are getting their behaviour tests.",
  Building: "Its tickets are being built.",
  Closing: "The project’s whole test suite is run; the epic closes once it passes.",
  [READY]: "Nothing in it is left to do; nobody has closed it yet.",
  Closed: "Complete. It takes no more tickets.",
};

// The state of an epic: its `title`, what it `says`, and `at` which of STATES it is.
export function stateOf(epic) {
  const open = epic.tickets.filter((one) => !over(one));
  const past = STEPS.findIndex((step) => step.name === "code");
  const built = (one) => one.step === "done"
    || STEPS.findIndex((step) => step.name === column(one)) >= past;
  const title = epic.closed ? "Closed"
    : !open.length && epic.tickets.length ? READY
      : open.some((one) => one.step === "suite") ? "Closing"
        : open.every((one) => one.step === "proposed") && !epic.tickets.some(built) ? "Proposed"
          : epic.tickets.some(built) ? "Building" : "Preparing";
  return { title, says: SAYS[title], at: STATES.indexOf(title === READY ? "Closing" : title) };
}

export const progress = (epic) => ({
  done: epic.tickets.filter((one) => one.step === "done").length,
  total: epic.tickets.filter((one) => one.step !== "cancelled").length,
});

// What is still being written of an epic after it was closed.
export function writing({ what, kind, computer }) {
  const [now, noun] = what === "lessons" ? ["lessons being drawn", "lessons"]
    : ["documentation being written", "documentation"];
  if (kind === "working") return computer ? `${now} on ${computer}` : now;
  return kind === "stopped" ? `${noun} stopped, needs your answer` : `${noun} to come`;
}

// What the reader wants to know of a project at a glance.
export function about(project) {
  const all = tickets(project).map((one) => one.ticket);
  const computers = [...new Set(project.agents.map((one) => one.computer))];
  const busy = new Set(project.agents.filter((one) => one.ticket).map((one) => one.computer));
  return {
    yours: all.filter(needs).length,
    proposals: all.filter((one) => one.kind === "proposed").length,
    working: project.agents.filter((one) => one.ticket).length,
    busy: computers.filter((one) => busy.has(one)),
    idle: computers.filter((one) => !busy.has(one)),
  };
}
