// Remarks on the mock itself. Developer copy, "Review": click a field, button, column or tab, say what should change, and send the
// whole list to the Claude session that made the mock. Sending needs the published page's `comments` capability; without it the list can
// be copied. The customer copy uses only the first part, which tells what was clicked: its remarks are sticky notes (sticky.js).
(() => {
"use strict";
const S = window.MOCK_SHELL, root = document.getElementById("mock-shell").shadowRoot, steps = window.MOCK_PAGE.steps, LIMIT = 3900;
let on = false, list = [], open = null, moving = null, api = null, message = "", draft = null, reviews = null, news = [], anchors = null, threads = [], commenting = false;
const shown = (el) => el && el.getBoundingClientRect().width > 0;
const words = (el) => (el?.textContent || "").replace(/\s+/g, " ").trim().slice(0, 60);
const css = (v) => CSS.escape(v);

// ---------------------------------------------------------------- what was clicked
const popup = () => [...document.querySelectorAll(".modal")].filter(shown).at(-1);
const scope = () => popup() || document.body;
function cells(widget) {   // a field with its label: one box, or two cells next to each other, depending on version and width
    const box = widget.closest(".o_wrap_field"), cell = widget.closest(".o_wrap_input"), before = cell?.previousElementSibling;
    return box ? [box] : before?.matches(".o_wrap_label") ? [before, cell] : [widget]; }
function labelOf(widget) { const input = widget.querySelector("[id]");
    return cells(widget)[0].querySelector("label") || (input && scope().querySelector(`label[for="${css(input.id)}"]`)) || null; }
function find(key) { if (S.state().at < 0) { return key.startsWith("criterion:") ? root.getElementById(key.slice(10)) : root.querySelector("h1"); }
    const cut = key.indexOf(":"), kind = key.slice(0, cut), name = key.slice(cut + 1), r = scope();
    if (kind === "field") { return [...r.querySelectorAll(`.o_field_widget[name="${css(name)}"]`)].find((el) => !el.closest("td.o_data_cell") && shown(el)); }
    if (kind === "column") { return r.querySelector(`th[data-name="${css(name)}"]`); }
    if (kind === "button") { return [...r.querySelectorAll(`button[name="${css(name)}"]`)].find(shown); }
    if (kind === "tab") { return [...r.querySelectorAll(".o_notebook .nav-link")].find((el) => words(el) === name); }
    if (kind === "text") { return [...r.querySelectorAll("*")].reverse().find((el) => shown(el) && words(el).slice(0, 30) === name) || null; }
    return null; }
function spot(el) {
    if (S.state().at < 0) { const id = el.closest("tr")?.querySelector("b[id]")?.id; return { key: id ? "criterion:" + id : "text:first page", label: id || "First page", only: true }; }
    const cell = el.closest("th[data-name], td.o_data_cell[name]"), button = el.closest("button[name]"), tab = el.closest(".o_notebook .nav-link");
    if (button) { return { key: "button:" + button.getAttribute("name"), label: words(button) }; }
    if (cell) { const name = cell.dataset.name || cell.getAttribute("name"); return { key: "column:" + name, label: words(find("column:" + name)) || name }; }
    if (tab) { return { key: "tab:" + words(tab), label: words(tab) }; }
    const label = el.closest("label"), target = label?.htmlFor && document.getElementById(label.htmlFor);
    const field = el.closest(".o_field_widget[name]") || target?.closest?.(".o_field_widget[name]") || (label?.closest(".o_wrap_label")?.nextElementSibling || el.closest(".o_wrap_field"))?.querySelector(".o_field_widget[name]");
    if (field) { const own = labelOf(field), text = own && [...own.childNodes].find((n) => n.nodeType === 3 && n.data.trim()); return { key: "field:" + field.getAttribute("name"), label: text ? text.data.trim() : words(own) || field.getAttribute("name") }; }
    const text = words(el).slice(0, 30) || "this screen"; return { key: "text:" + text, label: text, only: true };
}
const place = () => { if (S.state().at < 0) { return "first page"; } const p = popup(); return p ? `popup "${words(p.querySelector(".modal-title"))}"` : document.querySelector(".o_form_view") ? "form" : document.querySelector(".o_kanban_view") ? "kanban" : "list"; };

if (!window.MOCK_PAGE.internal) { window.MOCK_REVIEW = { spot, find, place, on: false, painted() {} }; return; }

// ---------------------------------------------------------------- preview on the recorded screen
function setText(el, value) { const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); while (walk.nextNode()) { if (walk.currentNode.data.trim()) { walk.currentNode.data = value; return; } } }
function preview() {
    if (S.state().at < 0) { return; }
    for (const c of list) {
        if (c.action !== steps[S.state().at].action || c.place !== place()) { continue; }
        const el = find(c.key); if (!el) { continue; }
        const boxes = c.key.startsWith("field:") ? cells(el) : [el];
        if (c.name) { const text = c.key.startsWith("field:") ? labelOf(el) : el; if (text) { setText(text, c.name); } }
        if (c.move && /^(field|button):/.test(c.key) && c.move.key.split(":")[0] === c.key.split(":")[0]) { const to = find(c.move.key), dest = to && (c.key.startsWith("field:") ? cells(to) : [to]); if (dest && !boxes.some((b) => b.contains(dest[0]))) { c.move.where === "after" ? dest.at(-1).after(...boxes) : dest[0].before(...boxes); } }
        for (const box of boxes) { if (c.state === "hide") { box.style.opacity = ".3"; } }
        el.style.setProperty("outline", "2px dashed #d9822b", "important"); el.style.outlineOffset = "2px";
    }
}
const repaint = async () => { const s = S.state(); if (s.at >= 0) { await S.go(s.at, s.sub); } };

// ---------------------------------------------------------------- the message for Claude
const STATES = { hide: "hide it", readonly: "make it read-only", required: "make it required" };
const says = (c) => [c.name && `rename to "${c.name}"`, c.move && `move ${c.move.where} ${c.move.key} "${c.move.label}"`, STATES[c.state], c.comment && `comment: ${c.comment.replace(/\s+/g, " ")}`].filter(Boolean).join("; ");
const stepName = (i) => i < 0 ? "First page" : `Step ${i + 1} "${steps[i].title}"`;
const line = (c) => `${stepName(c.step)}, ${c.place}, ${c.key} "${c.label}": ${says(c)}`;
const size = (text) => new TextEncoder().encode(text).length;
function pack(ref) { let text = `Mock review${ref ? ` ${ref}` : ""}. Please apply these changes to the mock and update this page:`, n = 0; for (const c of list) { const more = `\n${n + 1}. ${line(c)}`; if (size(text + more) > LIMIT) { break; } text += more; n++; } return { text, n }; }

// ---------------------------------------------------------------- panel
const style = document.createElement("style"); style.textContent = `#review{position:fixed;right:16px;bottom:80px;width:340px;max-height:calc(100vh - 110px);overflow:auto;background:#fff;color:#1f2937;border:1px solid #d1d5db;border-radius:8px;box-shadow:0 10px 30px #0003;padding:14px;font-size:14px;z-index:2147482006}
#review[hidden]{display:none}#review h3{margin:0 0 8px;font-size:15px}#review label{display:block;margin:10px 0 0;font-weight:600;font-size:13px}#review input,#review select,#review textarea{display:block;box-sizing:border-box;width:100%;margin-top:4px;padding:7px;border:1px solid #cbd5e1;border-radius:4px;font:inherit;font-weight:400;background:#fff;color:inherit}
#review .row{display:flex;gap:8px;margin-top:12px;align-items:center}#review button{padding:7px 12px;border:1px solid #cbd5e1;border-radius:4px;background:#fff;color:inherit;font:inherit;cursor:pointer}#review button.main{background:#714b67;border-color:#714b67;color:#fff}#review button:disabled{opacity:.5;cursor:default}
#review ol{margin:8px 0;padding-left:20px}#review li{margin:6px 0}#review li button{padding:1px 7px;font-size:12px}#review .muted{color:#6b7280;font-size:13px}.dots button.said{background:#d9822b!important;box-shadow:0 0 0 3px #d9822b44}nav button.on{background:#d9822b!important;border-color:#d9822b!important;color:#fff!important}
#news{position:fixed;left:16px;bottom:76px;max-width:min(440px,calc(100vw - 32px));z-index:2147482005;display:flex;gap:10px;align-items:center;background:#fff;color:#1f2937;border:1px solid #d1d5db;border-radius:8px;box-shadow:0 6px 20px #0003;padding:10px 14px;font-size:14px;line-height:1.35}
#news.here{background:#fff4e0;border-color:#d9822b}#news i{flex:none;width:12px;height:12px;border-radius:50%;background:#d9822b}#news.work i{background:none;border:2px solid #d9822b;border-right-color:transparent;animation:turn 1s linear infinite}#news.done i{background:#2e7d32}
.dots button.doing{background:#d9822b!important;animation:blink 1.2s ease-in-out infinite}.dots button.queued{outline:2px dashed #d9822b;outline-offset:2px}@keyframes turn{to{transform:rotate(1turn)}}@keyframes blink{50%{opacity:.3}}@media(prefers-reduced-motion:reduce){#news i,.dots button.doing{animation:none!important}}`;
const panel = document.createElement("div"); panel.id = "review"; panel.hidden = true;
const toggle = document.createElement("button"); toggle.id = "reviewing"; toggle.textContent = "Review";
const banner = document.createElement("div"), told = document.createElement("span"); banner.id = "news"; banner.hidden = true; banner.setAttribute("role", "status"); banner.append(document.createElement("i"), told);
root.append(style, panel, banner); root.querySelector("nav .ctl").append(toggle);
const make = (tag, props = {}, ...kids) => { const el = Object.assign(document.createElement(tag), props); el.append(...kids); return el; };
async function render() {
    draft = null;
    toggle.classList.toggle("on", on); toggle.textContent = list.length ? `Review (${list.length})` : "Review"; panel.hidden = !on; document.documentElement.style.cursor = on ? "crosshair" : "";
    if (!on) { return; }
    if (moving) { return panel.replaceChildren(make("h3", { textContent: `Move "${open.label}"` }), make("p", { className: "muted", textContent: "Click the field, button, column or tab it should go next to." }), make("button", { textContent: "Cancel", onclick: () => { moving = null; render(); } })); }
    if (open) { return form(); }
    panel.replaceChildren(make("h3", { textContent: "Review" }), make("p", { className: "muted", textContent: S.state().at < 0 ? "Click a criterion to comment on it, or press Get started and click anything on a screen to change it." : "Click a field, button, column or tab to change it. Next and Previous still work." }));
    if (list.length) { panel.append(make("ol", {}, ...list.map((c) => make("li", {}, `${c.label}: ${says(c)} `, make("button", { textContent: "Edit", onclick: async () => { if (S.state().at !== c.step) { await S.go(c.step, c.sub); } open = c; render(); } }), " ", make("button", { textContent: "Undo", onclick: async () => { list = list.filter((x) => x !== c); await repaint(); render(); } }))))); }
    if (message) { panel.append(make("p", { textContent: message })); }
    if (!list.length) { return; }
    const send = make("button", { className: "main", textContent: "Send to Claude", disabled: true, onclick: () => submit(send) }), why = make("p", { className: "muted" });
    panel.append(make("div", { className: "row" }, send, make("button", { textContent: "Copy", onclick: async (e) => { const all = list.map((c, i) => `${i + 1}. ${line(c)}`).join("\n"); try { await navigator.clipboard.writeText("Mock review. Please apply these changes to the mock:\n" + all); e.target.textContent = "Copied"; } catch { why.textContent = "Copying is not allowed here."; } } })), why);
    let can = "off"; try { can = api ? await api.canSendToClaude() : "off"; } catch { /* stays off */ }
    send.disabled = can !== "available";
    why.textContent = { available: news.some(running) ? "Claude is busy with another review. You can send this one now: it is next." : "", writers_only: "Only people who can edit this page can send to Claude. Copy the list and give it to the consultant.", no_session: "The Claude session that made this mock is not running. Your changes stay here; start it, or copy the list." }[can] ?? "Sending works from the claude.ai link. Here, copy the list and paste it into Claude.";
}
function form() {
    const c = open, name = make("input", { value: c.name || c.label }), state = make("select", {}, ...[["", "No change"], ["hide", "Hide it"], ["readonly", "Read-only"], ["required", "Required"]].map(([value, textContent]) => make("option", { value, textContent }))), note = make("textarea", { rows: 3, value: c.comment || "", placeholder: "Anything else, in your own words" });
    state.value = c.state || "";
    const typed = () => ({ ...(c.only ? {} : { name: name.value.trim() && name.value.trim() !== c.label ? name.value.trim() : "", state: state.value }), comment: note.value.trim() }), keep = () => Object.assign(c, typed());
    draft = () => ({ ...c, ...typed() });   // what is typed and not in the list yet, for a reload
    panel.replaceChildren(make("h3", { textContent: c.label }));
    if (!c.only) {
        const move = make("div", { className: "row" }, make("span", { className: "muted", textContent: c.move ? `${c.move.where} "${c.move.label}"` : "Same place" }), make("button", { textContent: "Move…", onclick: () => { keep(); moving = "after"; render(); } }));
        if (c.move) { move.append(make("button", { textContent: c.move.where === "after" ? "Put before" : "Put after", onclick: () => { keep(); c.move.where = c.move.where === "after" ? "before" : "after"; render(); } }), make("button", { textContent: "Reset", onclick: () => { keep(); c.move = null; render(); } })); }
        panel.append(make("label", {}, "Name", name), move);
        if (!/^tab:/.test(c.key)) { if (/^button:/.test(c.key)) { state.options[3].remove(); state.options[2].remove(); } panel.append(make("label", {}, "Show it", state)); }
    }
    panel.append(make("label", {}, "Comment", note), make("div", { className: "row" }, make("button", { className: "main", textContent: "Add to list", onclick: async () => { keep(); list = list.filter((x) => x !== c); if (says(c)) { list.push(c); } open = null; message = ""; await repaint(); render(); } }), make("button", { textContent: "Cancel", onclick: () => { open = null; render(); } })));
}
async function submit(button) {
    const entry = reviews?.doc(), { text, n } = pack(entry?.id), about = [...new Set(list.slice(0, n).map((c) => c.step + 1))]; button.disabled = true; button.textContent = "Sending…";
    if (!n) { message = "This comment is too long to send. Please shorten it."; return render(); }
    // before sending, and not waited for: everybody sees it at once, and Claude finds it when it starts
    const noted = entry?.set({ state: "sent", steps: about, count: n, at: new Date().toISOString() }).then(() => true, () => false);
    try { await api.sendToClaude({ anchor: await api.anchorFor(document.body), text }); list = list.slice(n); message = list.length ? "Sent. The rest did not fit in one message: send again." : "Sent. You can go on and send more: Claude takes them after this one. The page reloads by itself when it is updated."; await repaint(); }
    catch (e) { noted?.then((ok) => ok && entry.delete().catch(() => {})); message = { consent_required: "Not sent: this page needs your permission to comment. Press Send again and allow it.", claude_unavailable: "Not sent: the Claude session is not running. Your changes are kept.", rate_limited: "Not sent: too many messages. Wait a minute and try again.", forbidden: "Not sent: you cannot comment on this page." }[e?.code] || "This may not have been sent. Look in the comments before sending again."; }
    render();
}
toggle.onclick = () => { on = !on; open = moving = null; render(); };

window.MOCK_REVIEW = {
    spot, find, place,   // for sticky.js
    get on() { return on || commenting; }, painted() { preview(); pins(); tell(); if (on && !open) { render(); } }, line, list: () => list,
    click(el) {
        const s = S.state(), hit = spot(el);
        if (anchors && commenting) { return comment(hit, el); }
        if (moving) { if (hit.only || hit.key === open.key) { return; } open.move = { where: moving, key: hit.key, label: hit.label }; moving = null; return render(); }
        const action = steps[s.at]?.action, old = list.find((c) => c.key === hit.key && c.action === action && c.place === place());
        open = old || { ...hit, step: s.at, title: steps[s.at]?.title || "", sub: s.sub, action, place: place() }; render();
    },
};

// ---------------------------------------------------------------- the page's own comments, tied to a step
// The screens are redrawn at every step, so each comment hangs on a small marker whose id says which step, screen and spot it is about.
const coded = (key) => key.replace(/\W/g, (c) => `-${c.charCodeAt(0).toString(16)}-`), decoded = (id) => id.replace(/-([0-9a-f]+)-/g, (_, c) => String.fromCharCode(parseInt(c, 16)));
async function comment(hit, el) {
    const s = S.state(), id = `mock-${s.at + 1}-${s.sub}--${coded(hit.key)}`, box = el.getBoundingClientRect();
    let mark = document.getElementById(id);
    if (!mark) { mark = document.createElement("i"); mark.id = id; mark.style.cssText = "position:fixed;width:1px;height:1px;pointer-events:none"; document.documentElement.append(mark); }
    mark.style.left = box.left + Math.min(box.width / 2, 60) + "px"; mark.style.top = box.top + box.height / 2 + "px";
    try { const [anchor, at] = anchors.domAnchor(mark); await anchors.compose(anchor, at, { label: `${stepName(s.at)}: ${hit.label}`, detail: `${place()}, ${hit.key}, after ${s.sub} action(s)` }); }
    catch { anchors = null; commenting = false; on = true; open = { ...hit, only: true, step: s.at, sub: s.sub, action: steps[s.at]?.action, place: place() }; message = "Comments are not available here. Write them in this list and copy it."; render(); }
}
const about = (t) => { const m = /mock-(\d+)-(\d+)--([\w-]+)/.exec(t.anchor); return m && { step: m[1] - 1, sub: +m[2], key: decoded(m[3]) }; };
function pins() {
    if (!anchors) { return; } const s = S.state(), map = {};
    for (const t of threads) { const a = about(t); if (!a || a.step !== s.at || (s.at >= 0 && a.sub !== s.sub)) { continue; } const b = find(a.key)?.getBoundingClientRect(); map[t.id] = b?.width ? { x: b.right, y: b.top } : { x: 40, y: 120 }; }
    try { anchors.placed(map); } catch { /* pins only */ }
    const count = {}; for (const t of threads) { const a = !t.resolved && about(t); if (a) { count[a.step] = (count[a.step] || 0) + 1; } }
    root.querySelectorAll(".dots button").forEach((b, i) => { const n = count[i - 1]; b.classList.toggle("said", !!n); b.title = `${i ? steps[i - 1].title : "First page"}${n ? ` (${n} comment${n > 1 ? "s" : ""})` : ""}`; });
}
root.addEventListener("click", (e) => { if (!(on || commenting) || S.state().at >= 0 || !e.target.closest("#cover") || e.target.closest("button")) { return; } window.MOCK_REVIEW.click(e.target); });
addEventListener("resize", pins);
async function connect(c) {
    api = c;
    try { anchors = await c?.customAnchors?.({ mode: (v) => { commenting = v; if (v) { on = false; } else { threads = []; pins(); } render(); }, threads: (l) => { threads = l; pins(); }, reveal: async (id) => { const t = threads.find((x) => x.id === id), a = t && about(t); if (a) { await S.go(a.step, a.sub); pins(); } } }) || null; } catch { anchors = null; }
    if (on && !open && !moving) { render(); }
}

// ---------------------------------------------------------------- what happens with the reviews, for everybody who has the page open
// One entry per review in the published page's `db`: { state, steps (1 is the first step, 0 the first page), count, note, at }. The page writes "sent",
// Claude writes the rest: working, then done, question or failed.
const MINUTE = 60000, age = (r) => (Date.now() - Date.parse(r.at)) / MINUTE, running = (r) => r.state === "working" && age(r) < 180, waiting = (r) => r.state === "sent" && age(r) < 180;
const clock = (r) => new Date(r.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const stepsOf = (all) => [...new Set(all.flatMap((r) => Array.isArray(r.steps) ? r.steps : []))].filter((n) => Number.isInteger(n) && n >= 0 && n <= steps.length).sort((a, b) => a - b);
function named(list) { const n = list.filter((x) => x); if (!list.length) { return "the mock"; } if (list.length > 5) { return `${list.length} screens`; }
    const text = n.length > 1 ? `steps ${n.slice(0, -1).join(", ")} and ${n.at(-1)}` : n.length ? `step ${n[0]}` : ""; return [list.includes(0) && "the first page", text].filter(Boolean).join(" and "); }
function tell() {
    const work = news.filter(running), queue = news.filter(waiting), last = news.filter((r) => /^(done|question|failed)$/.test(r.state)).sort((a, b) => Date.parse(b.at) - Date.parse(a.at)), asks = last.find((r) => r.state !== "done" && age(r) < 1440), done = last.find((r) => r.state === "done" && age(r) < 10);
    const now = S.state().at + 1, doing = stepsOf(work), next = stepsOf(queue), more = queue.length === 1 ? "1 more review is waiting." : `${queue.length} more reviews are waiting.`; let text = "", kind = "";
    if (work.length) {
        const newest = work.reduce((a, b) => Date.parse(a.at) > Date.parse(b.at) ? a : b), note = typeof newest.note === "string" && newest.note ? ` (${newest.note.slice(0, 80)})` : "";
        if (age(newest) > 20) { text = `No news from Claude since ${clock(newest)}. Its session may have stopped: ask the consultant.`; }
        else { kind = "work"; text = (doing.includes(now) ? "Claude is updating this screen. You still see the old version" : `Claude is updating ${named(doing)}`) + `${note}.`; }
        if (queue.length) { text += ` ${more}`; }
    } else if (queue.length) {
        const oldest = Math.max(...queue.map(age));
        text = oldest > 5 ? "Claude has not started on the review yet. It may be busy, or its session is closed." : `${queue.length > 1 ? `${queue.length} reviews were` : "A review was"} sent to Claude for ${named(next)}. Waiting for it to start.`;
    } else if (asks) { text = asks.state === "question" ? "Claude has a question about a review. See the comments." : "Claude could not finish a review. See the comments."; }
    else if (done) { kind = "done"; text = `Updated at ${clock(done)}: ${named(stepsOf([done]))}.`; }
    banner.hidden = !text; banner.className = `${kind}${kind === "work" && doing.includes(now) ? " here" : ""}`; if (told.textContent !== text) { told.textContent = text; }
    root.querySelectorAll(".dots button").forEach((b, i) => { b.classList.toggle("doing", kind === "work" && doing.includes(i)); b.classList.toggle("queued", next.includes(i) && !(kind === "work" && doing.includes(i))); });
}
window.claude?.use?.("db").then((db) => { if (!db) { return; } reviews = db.collection("reviews");
    reviews.onSnapshot((s) => { const was = news.some(running); news = s.docs.map((d) => d.data()).filter((r) => r && Number.isFinite(Date.parse(r.at))); tell(); if (was !== news.some(running) && on && !open && !moving) { render(); } }, () => { reviews = null; news = []; tell(); }); }, () => {});
setInterval(tell, 15000);

// a new version reloads the page: come back to the same screen with what was not sent yet, also what is still being typed
const hot = window.claude?.hot;
hot?.snapshot?.(() => ({ ...S.state(), title: steps[S.state().at]?.title, on, list, open: draft ? draft() : open, edits: list.indexOf(open) }));
const follow = (at, title) => { const i = at >= 0 && title && steps[at]?.title !== title ? steps.findIndex((s) => s.title === title) : -1; return i >= 0 ? i : at; };   // steps were added or moved
hot?.ready?.(async (d) => { if (!d) { return; } const kept = (c) => ({ ...c, step: follow(c.step, c.title) }); list = Array.isArray(d.list) ? d.list.map(kept) : []; if (d.open) { open = kept(d.open); if (list[d.edits]) { Object.assign(list[d.edits], open); open = list[d.edits]; } if (open.step >= steps.length) { open = null; } } list = list.filter((c) => c.step < steps.length); on = !!d.on; d = { ...d, at: follow(d.at, d.title) }; if (d.at >= 0 && steps[d.at]) { await S.go(d.at, Math.min(d.sub || 0, (steps[d.at].do || []).length)); } render(); });
window.claude?.use?.("comments").then(connect, () => {});
})();
