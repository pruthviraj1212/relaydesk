let busy = false,
  timer,
  pending = new Map();
function notice(text) {
  clearTimeout(timer);
  $("toast").textContent = text;
  timer = setTimeout(() => ($("toast").textContent = ""), 3200);
}
function requestBody(payload) {
  const signature = JSON.stringify(payload);
  if (!pending.has(signature)) pending.set(signature, crypto.randomUUID());
  return JSON.stringify({ ...payload, key: pending.get(signature) });
}

let data,
  id = 1;
const $ = (s) => document.getElementById(s),
  esc = (s) =>
    String(s)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;");
async function sync(payload) {
  if (busy) return;
  if (payload && data.role === "viewer")
    return alert("Viewer access is read only");
  busy = true;
  try {
    let response = await fetch(
        "/api",
        payload
          ? {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: requestBody(payload),
            }
          : {},
      ),
      result = await response.json();
    if (!response.ok) throw Error(result.error);
    data = result;
    $("role").textContent = result.role + " workspace";
    if (payload) {
      pending.delete(JSON.stringify(payload));
      notice("Changes saved");
    }
    if (payload?.action === "Resolve") drafts.delete(payload.id);
    $("modal").close();
    if (payload?.action === "ticket") {
      highOnly = false;
      id = data.tickets[0].id;
      document.body.classList.add("reading");
      $("filter").value = "All";
      $("search").value = "";
    }
    queue(true);
  } catch (e) {
    alert(e.message);
  } finally {
    busy = false;
  }
}
const drafts = new Map();
const ICONS = [
  '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11"/></svg>',
  '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528"/></svg>',
  '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M7 7h10v10"/><path d="M7 17 17 7"/></svg>',
  '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="m16 9-5.5 5.5L8 12"/></svg>',
];

function showInbox() {
  document.body.classList.remove("reading");
}
function openTicket(key) {
  id = key;
  queue();
  document.body.classList.add("reading");
  $("thread").scrollTop = 0;
  $("context").scrollTop = 0;
  if (matchMedia("(max-width: 880px)").matches) window.scrollTo(0, 0);
}
function initials(s) {
  return esc(
    s
      .trim()
      .split(/ +/)
      .slice(0, 2)
      .map((n) => n[0])
      .join(""),
  );
}
function shortcuts() {
  $("modal").innerHTML =
    '<h2>Keyboard shortcuts</h2><p><kbd>/</kbd> Search tickets</p><p><kbd>J</kbd> Next ticket</p><p><kbd>K</kbd> Previous ticket</p><p><kbd>R</kbd> Edit reply</p><button onclick="modal.close()">Close</button>';
  $("modal").showModal();
}
document.addEventListener("keydown", (e) => {
  if (
    !data ||
    e.ctrlKey ||
    e.metaKey ||
    e.altKey ||
    $("modal").open ||
    e.target.matches("input,textarea,select")
  )
    return;
  const k = e.key.toLowerCase();
  if (!["/", "j", "k", "r"].includes(k)) return;
  e.preventDefault();
  if (k === "/") {
    showInbox();
    $("search").focus();
  }
  if (k === "r" && $("reply")) {
    document.body.classList.add("reading");
    $("reply").focus();
  }
  if (k === "j" || k === "k") {
    const el = $("list").querySelector(".active");
    const next =
      k === "j" ? el?.nextElementSibling : el?.previousElementSibling;
    if (next) {
      next.click();
      $("list").querySelector(".active")?.scrollIntoView({ block: "nearest" });
    }
  }
});
let highOnly = false;

function queue(reset) {
  const tickets = data.tickets,
    open = tickets.filter((t) => t.status !== "Resolved");
  $("metrics").innerHTML = [
    ["All tickets", tickets.length, "All"],
    ["High priority", open.filter((t) => t.priority === "High").length, "High"],
    [
      "Escalated",
      tickets.filter((t) => t.status === "Escalated").length,
      "Escalated",
    ],
    ["Resolved", tickets.length - open.length, "Resolved"],
  ]
    .map(
      ([label, n, f], i) =>
        `<button class="metric ${(highOnly ? f === "High" : f === $("filter").value) ? "chosen" : ""}" onclick="highOnly='${f}'==='High';$('filter').value=highOnly?'All':'${f}';$('search').value='';showInbox();queue(true)">${ICONS[i]}<span>${label}</span><b>${n}</b></button>`,
    )
    .join("");

  let items = data.tickets
    .filter(
      (t) => !highOnly || (t.priority === "High" && t.status !== "Resolved"),
    )
    .filter(
      (t) =>
        ($("filter").value === "All" || $("filter").value === t.status) &&
        [t.name, t.subject, t.body, t.owner]
          .join(" ")
          .toLowerCase()
          .includes($("search").value.toLowerCase()),
    )
    .sort((a, b) => a.id - b.id);
  if (reset && !items.some((t) => t.id === id)) id = items[0]?.id;
  $("list").innerHTML =
    items
      .map(
        (t) =>
          `<button class="${t.id === id ? "active" : ""}" onclick="openTicket(${t.id})"><div class=row><span class=portrait>${initials(t.name)}</span>${esc(t.name)}<small class=push>#${4200 + t.id}</small></div><b>${esc(t.subject)}</b><span class=excerpt>${esc(t.body)}</span><div class=meta>${t.priority === "High" ? '<span class=urgent><svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528"/></svg> High</span>' : ""}<span>${t.status}</span> · ${esc(t.owner)}</div></button>`,
      )
      .join("") || "No matches";
  let t = items.find((t) => t.id === id);
  if (!t) {
    showInbox();
    $("context").innerHTML = "";
    $("thread").textContent = "Select a conversation";
    return;
  }
  let closed = t.status === "Resolved";
  $("thread").innerHTML =
    `<div class="row tools"><button class=back onclick="showInbox()"><svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg> Inbox</button><small>Ticket #${4200 + t.id}</small><em>${t.status}</em>${closed ? "" : `<select class=priority aria-label="Priority" onchange="sync({action:'Priority',id:${t.id},version:${t.version},priority:this.value})">${["High", "Normal", "Low"].map((p) => "<option " + (p === t.priority ? "selected" : "") + ">" + p + "</option>").join("")}</select>`}<button class=push onclick="act('${closed ? "Reopen" : "Assign"}')">${closed ? "Reopen" : "Assign"}</button></div>
<h1>${esc(t.subject)}</h1><div class=row><span class=avatar>${esc(
      t.name
        .split(" ")
        .slice(0, 2)
        .map((n) => n[0])
        .join(""),
    )}</span><div><b>${esc(t.name)}</b><br><small>Customer message</small></div></div>
<article>${esc(t.body)}</article>
${t.events.map((e) => `<article><small>${e.action} · ${e.stamp} UTC</small><br>${esc(e.note)}</article>`).join("")}
${closed ? "" : `<div class=composer><div class=row><b><svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13 21h8"/><path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/></svg>Reply draft</b><em class=push><svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z"/><path d="M20 2v4"/><path d="M22 4h-4"/><circle cx="4" cy="20" r="2"/></svg> ${t.draft ? "Source 01" : "Manual review"}</em></div><textarea id=reply oninput="drafts.set(${t.id},this.value)" aria-label="Reply draft" maxlength=3000 placeholder="Write a reply after checking the request">${esc(drafts.get(t.id) ?? t.draft)}</textarea><div class=row><button onclick="act('Note')"><svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 9a2.4 2.4 0 0 0-.706-1.706l-3.588-3.588A2.4 2.4 0 0 0 15 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2z"/><path d="M15 3v5a1 1 0 0 0 1 1h5"/></svg> Note</button><button onclick="act('Escalate')">Escalate</button><button class="primary push" onclick="act('Resolve')">Approve & resolve <svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg></button></div></div><small><svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg> Approved replies stay in this workspace.</small>`}`;
  $("context").innerHTML =
    `<h2><svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z"/><path d="M20 2v4"/><path d="M22 4h-4"/><circle cx="4" cy="20" r="2"/></svg>Reply assistant</h2><small>Knowledge sources · ${t.sources.length}</small>${!t.draft ? "<p>Insufficient or conflicting evidence. Check the knowledge base or escalate.</p>" : ""}${t.sources.map((a, i) => `<div class=card><small><svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/><path d="M14 2v5a1 1 0 0 0 1 1h5"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/></svg>Source 0${i + 1}</small><h3>${esc(a.title)}</h3><p>${esc(a.body)}</p><button class=insert ${closed ? "hidden" : ""} onclick="insertSource(${i})"><svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 4v7a4 4 0 0 1-4 4H4"/><path d="m9 10-5 5 5 5"/></svg> Insert in reply</button><small>Matched terms</small><div class=row>${a.hits.map((h) => "<em>" + h + "</em>").join("")}</div></div>`).join("")}<div class=card><small><svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 0 0-16 0"/></svg>Assigned to</small><br><b>${esc(t.owner)}</b><hr><small>Local search · BM25</small></div>`;
}
function popup(title, fields, save) {
  $("modal").innerHTML =
    `<form><h2>${title}</h2>${fields.map(([k, label, max]) => `<label>${label}${max > 150 ? `<textarea rows=5 name=${k} maxlength=${max} required></textarea>` : `<input name=${k} maxlength=${max} required>`}</label>`).join("")}<button type=button onclick="$('modal').close()">Cancel</button> <button class=primary>Save</button></form>`;
  $("modal").querySelector("form").onsubmit = (e) => {
    e.preventDefault();
    save(Object.fromEntries(new FormData(e.target)));
  };
  $("modal").showModal();
}
function createItem(action) {
  popup(
    "New " + action,
    action === "ticket"
      ? [
          ["name", "Customer", 60],
          ["subject", "Subject", 120],
          ["body", "Message", 3000],
        ]
      : [
          ["title", "Article title", 100],
          ["body", "Approved response", 1800],
        ],
    (fields) => sync({ action, ...fields }),
  );
}
function act(action) {
  const payload = {
    action,
    id,
    version: data.tickets.find((t) => t.id === id).version,
  };
  if (action === "Resolve" || action === "Reopen")
    return sync({ ...payload, note: $("reply")?.value });
  popup(
    action,
    [
      action === "Assign"
        ? ["owner", "Team or agent", 40]
        : ["note", "Internal note", 3000],
    ],
    (fields) => sync({ ...payload, ...fields }),
  );
}
function knowledge() {
  $("modal").innerHTML =
    `<button onclick="$('modal').close()">Close</button> <button class=primary onclick="createItem('article')">Add article</button>${data.articles.map((a) => `<details class=card><summary>${esc(a.title)}</summary>${esc(a.body)}</details>`).join("")}`;
  $("modal").showModal();
}
sync();

function insertSource(index) {
  const box = $("reply");
  if (!box) return;
  const text = data.tickets.find((t) => t.id === id).sources[index].body;
  box.setRangeText(text, box.selectionStart, box.selectionEnd, "end");
  box.dispatchEvent(new Event("input"));
  box.focus();
}
