// Remarks on the mock itself. Developer copy, "Review": click a field, button, column or tab, say what should change, and send the
// whole list to the Claude session that made the mock. Customer copy, "Comment": click a spot and write. The comments stay in
// that file: "Save file" writes a copy that holds them, and whoever opens it sees them on the screens. Nothing goes to Claude.
// Sending needs the published page's `comments` capability; without it the list can be copied.
(() => {
"use strict";
const S = window.MOCK_SHELL, root = document.getElementById("mock-shell").shadowRoot, steps = window.MOCK_PAGE.steps, STAFF = window.MOCK_PAGE.internal, NAME = STAFF ? "Review" : "Comment", LIMIT = 3900;
let on = false, list = [], open = null, moving = null, api = null, message = "", anchors = null, threads = [], commenting = false;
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

// ---------------------------------------------------------------- customer copy: comments live in the file
const parts = [...document.scripts].filter((s) => s.closest("body") && s.id !== "mock-comments"), store = `mock-comments:${window.MOCK_PAGE.title}:${window.MOCK_PAGE.stamp}`;
const layer = document.createElement("div"); let by = "";
function remember() { try { localStorage.setItem(store, JSON.stringify({ by, list })); } catch { /* private window: the saved file still has them */ } }
function restore() { let kept = document.getElementById("mock-comments")?.textContent; const sent = !!kept; try { kept ||= localStorage.getItem(store); } catch { /* none */ }
    try { const d = JSON.parse(kept || "{}"); by = String(d.by || ""); list = (d.list || []).filter((c) => c.step < steps.length && typeof c.comment === "string"); } catch { list = []; }
    if (sent && list.length) { on = true; } }
function saveFile() {
    const head = document.head.cloneNode(true); head.querySelectorAll("#mock-page-style, meta[http-equiv]").forEach((el) => el.remove());
    const data = JSON.stringify({ by, list }).replace(/</g, "\\u003c");
    const html = `<!DOCTYPE html>\n<html lang="en"><head>${head.innerHTML}</head><body class="o_web_client"><script type="application/json" id="mock-comments">${data}</scr` + `ipt>${parts.map((s) => s.outerHTML).join("\n")}</body></html>`;
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([html], { type: "text/html" })); a.download = parts.some((s) => s.src) ? "index.html" : `${window.MOCK_PAGE.title.replace(/[\\/:*?"<>|]/g, " ")} - comments.html`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}
function balloons() {   // numbered, at the spot each comment is about
    const s = S.state(), here = s.busy ? [] : list.map((c, i) => [c, i, c.step === s.at && c.place === place() && find(c.key)]).filter(([, , el]) => shown(el));
    layer.replaceChildren(...here.map(([c, i, el]) => { const b = el.getBoundingClientRect(), pin = make("button", { className: "balloon", textContent: i + 1, title: c.comment, onclick: () => { on = true; open = c; render(); } }); pin.style.left = Math.min(b.right - 8, innerWidth - 30) + "px"; pin.style.top = Math.max(b.top - 12, 2) + "px"; pin.hidden = b.top > innerHeight - 80; return pin; }));
    const count = {}; for (const c of list) { count[c.step] = (count[c.step] || 0) + 1; }
    root.querySelectorAll(".dots button").forEach((b, i) => b.classList.toggle("said", !!count[i - 1]));
}

// ---------------------------------------------------------------- the message for Claude
const STATES = { hide: "hide it", readonly: "make it read-only", required: "make it required" };
const says = (c) => [c.name && `rename to "${c.name}"`, c.move && `move ${c.move.where} ${c.move.key} "${c.move.label}"`, STATES[c.state], c.comment && `comment: ${c.comment.replace(/\s+/g, " ")}`].filter(Boolean).join("; ");
const stepName = (i) => i < 0 ? "First page" : `Step ${i + 1} "${steps[i].title}"`;
const line = (c) => `${stepName(c.step)}, ${STAFF ? `${c.place}, ${c.key} ` : ""}"${c.label}": ${STAFF ? says(c) : c.comment}`;
const size = (text) => new TextEncoder().encode(text).length;
function pack() { let text = "Mock review. Please apply these changes to the mock and update this page:", n = 0; for (const c of list) { const more = `\n${n + 1}. ${line(c)}`; if (size(text + more) > LIMIT) { break; } text += more; n++; } return { text, n }; }

// ---------------------------------------------------------------- panel
const style = document.createElement("style"); style.textContent = `#review{position:fixed;right:16px;bottom:80px;width:340px;max-height:calc(100vh - 110px);overflow:auto;background:#fff;color:#1f2937;border:1px solid #d1d5db;border-radius:8px;box-shadow:0 10px 30px #0003;padding:14px;font-size:14px;z-index:30}
#review[hidden]{display:none}#review h3{margin:0 0 8px;font-size:15px}#review label{display:block;margin:10px 0 0;font-weight:600;font-size:13px}#review input,#review select,#review textarea{display:block;box-sizing:border-box;width:100%;margin-top:4px;padding:7px;border:1px solid #cbd5e1;border-radius:4px;font:inherit;font-weight:400;background:#fff;color:inherit}
#review .row{display:flex;gap:8px;margin-top:12px;align-items:center}#review button{padding:7px 12px;border:1px solid #cbd5e1;border-radius:4px;background:#fff;color:inherit;font:inherit;cursor:pointer}#review button.main{background:#714b67;border-color:#714b67;color:#fff}#review button:disabled{opacity:.5;cursor:default}
.balloon{position:fixed;z-index:20;width:24px;height:24px;padding:0;border:2px solid #fff;border-radius:50% 50% 50% 4px;background:#d9822b;color:#fff;font:700 12px/20px sans-serif;cursor:pointer;box-shadow:0 1px 4px #0006}.balloon[hidden]{display:none}#review ol{margin:8px 0;padding-left:20px}#review li{margin:6px 0}#review li button{padding:1px 7px;font-size:12px}#review .muted{color:#6b7280;font-size:13px}.dots button.said{background:#d9822b!important;box-shadow:0 0 0 3px #d9822b44}nav button.on{background:#d9822b!important;border-color:#d9822b!important;color:#fff!important}`;
const panel = document.createElement("div"); panel.id = "review"; panel.hidden = true;
const toggle = document.createElement("button"); toggle.id = "reviewing"; toggle.textContent = NAME;
root.append(style, layer, panel); root.querySelector("nav .ctl").append(toggle);
const make = (tag, props = {}, ...kids) => { const el = Object.assign(document.createElement(tag), props); el.append(...kids); return el; };
async function render() {
    if (!STAFF) { remember(); balloons(); }
    toggle.classList.toggle("on", on); toggle.textContent = list.length ? `${NAME} (${list.length})` : NAME; panel.hidden = !on; document.documentElement.style.cursor = on ? "crosshair" : "";
    if (!on) { return; }
    if (moving) { return panel.replaceChildren(make("h3", { textContent: `Move "${open.label}"` }), make("p", { className: "muted", textContent: "Click the field, button, column or tab it should go next to." }), make("button", { textContent: "Cancel", onclick: () => { moving = null; render(); } })); }
    if (open) { return form(); }
    panel.replaceChildren(make("h3", { textContent: NAME }), make("p", { className: "muted", textContent: !STAFF ? "Click anything on the screen, or a line of the acceptance criteria, to leave a comment. Next and Previous still work." : S.state().at < 0 ? "Click a criterion to comment on it, or press Get started and click anything on a screen to change it." : "Click a field, button, column or tab to change it. Next and Previous still work." }));
    if (list.length) { panel.append(make("ol", {}, ...list.map((c) => make("li", {}, `${c.label}: ${STAFF ? says(c) : c.comment} `, make("button", { textContent: STAFF ? "Edit" : "Show", onclick: async () => { if (S.state().at !== c.step) { await S.go(c.step, c.sub); } open = c; render(); } }), " ", make("button", { textContent: STAFF ? "Undo" : "Delete", onclick: async () => { list = list.filter((x) => x !== c); await repaint(); render(); } }))))); }
    if (message) { panel.append(make("p", { textContent: message })); }
    if (!list.length) { return; }
    const send = make("button", { hidden: !STAFF, className: "main", textContent: "Send to Claude", disabled: true, onclick: () => submit(send) }), why = make("p", { className: "muted" });
    if (!STAFF) { const name = make("input", { value: by, placeholder: "So we know who to ask", oninput: () => { by = name.value; remember(); } }); panel.append(make("label", {}, "Your name", name)); }
    panel.append(make("div", { className: "row" }, make("button", { hidden: STAFF, className: "main", textContent: "Save file", onclick: () => { saveFile(); why.textContent = "Saved in your downloads. Send that file to your Odoo consultant: your comments are inside it."; } }), send, make("button", { textContent: "Copy", onclick: async (e) => { const all = list.map((c, i) => `${i + 1}. ${line(c)}`).join("\n"); try { await navigator.clipboard.writeText((STAFF ? "Mock review. Please apply these changes to the mock:\n" : `Comments on "${window.MOCK_PAGE.title}":\n`) + all); e.target.textContent = "Copied"; } catch { why.textContent = "Copying is not allowed here."; } } })), why);
    if (!STAFF) { why.textContent = "Press Save file, then send the saved file to your Odoo consultant. Copy gives only the text."; return; }
    let can = "off"; try { can = api ? await api.canSendToClaude() : "off"; } catch { /* stays off */ }
    send.disabled = can !== "available";
    why.textContent = { available: "", writers_only: "Only people who can edit this page can send to Claude. Copy the list and give it to the consultant.", no_session: "The Claude session that made this mock is not running. Your changes stay here; start it, or copy the list." }[can] ?? "Sending works from the claude.ai link. Here, copy the list and paste it into Claude.";
}
function form() {
    const c = open; if (!STAFF) { c.only = true; } const name = make("input", { value: c.name || c.label }), state = make("select", {}, ...[["", "No change"], ["hide", "Hide it"], ["readonly", "Read-only"], ["required", "Required"]].map(([value, textContent]) => make("option", { value, textContent }))), note = make("textarea", { rows: 3, value: c.comment || "", placeholder: "Anything else, in your own words" });
    state.value = c.state || "";
    const keep = () => { if (!c.only) { c.name = name.value.trim() && name.value.trim() !== c.label ? name.value.trim() : ""; c.state = state.value; } c.comment = note.value.trim(); };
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
    const { text, n } = pack(); button.disabled = true; button.textContent = "Sending…";
    if (!n) { message = "This comment is too long to send. Please shorten it."; return render(); }
    try { await api.sendToClaude({ anchor: await api.anchorFor(document.body), text }); list = list.slice(n); message = list.length ? "Sent. The rest did not fit in one message: send again." : "Sent. Claude updates this page and answers in the comments. The page reloads by itself."; await repaint(); }
    catch (e) { message = { consent_required: "Not sent: this page needs your permission to comment. Press Send again and allow it.", claude_unavailable: "Not sent: the Claude session is not running. Your changes are kept.", rate_limited: "Not sent: too many messages. Wait a minute and try again.", forbidden: "Not sent: you cannot comment on this page." }[e?.code] || "This may not have been sent. Look in the comments before sending again."; }
    render();
}
toggle.onclick = () => { on = !on; open = moving = null; render(); };

window.MOCK_REVIEW = {
    spot, find, place,   // for sticky.js
    get on() { return on || commenting; }, painted() { preview(); pins(); if (on && !open) { render(); } }, line, list: () => list,
    click(el) {
        const s = S.state(), hit = spot(el);
        if (anchors && commenting) { return comment(hit, el); }
        if (moving) { if (hit.only || hit.key === open.key) { return; } open.move = { where: moving, key: hit.key, label: hit.label }; moving = null; return render(); }
        const action = steps[s.at]?.action, old = list.find((c) => c.key === hit.key && c.action === action && c.place === place());
        open = old || { ...hit, step: s.at, sub: s.sub, action, place: place() }; render();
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

// a new version reloads the page: come back to the same screen with what was not sent yet
if (!STAFF) { restore(); setInterval(balloons, 400); render(); return; }
const hot = window.claude?.hot;
hot?.snapshot?.(() => ({ ...S.state(), on, list }));
hot?.ready?.(async (d) => { if (!d) { return; } list = Array.isArray(d.list) ? d.list.filter((c) => c.step < steps.length) : []; on = !!d.on; if (d.at >= 0 && steps[d.at]) { await S.go(d.at, Math.min(d.sub || 0, (steps[d.at].do || []).length)); } render(); });
window.claude?.use?.("comments").then(connect, () => {});
})();
