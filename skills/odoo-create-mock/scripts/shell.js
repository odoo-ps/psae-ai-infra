// The page around the Odoo screens, shared by the live and the customer copy: first page, step bar, numbered notes, highlights.
(() => {
"use strict";
const P = window.MOCK_PAGE, live = window.MOCK_CLIENT, FR = window.MOCK_FRAMES;
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const lines = (s) => esc(s).replace(/\n/g, "<br>");

// ---------------------------------------------------------------- finding things on an Odoo screen
const shown = (el) => { const b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0; };
function locate(at) {
    if (!at) { return null; }
    const cut = at.indexOf(":"), kind = at.slice(0, cut), name = at.slice(cut + 1);
    const css = kind === "field" ? `.o_field_widget[name="${name}"], th[data-name="${name}"]` : kind === "button" ? `button[name="${name}"]` : kind === "tab" ? ".o_notebook .nav-link" : kind === "record" ? "tr.o_data_row, .o_kanban_record" : kind === "text" ? "button, a, .dropdown-item, .nav-link, th, label, td" : at;
    const byText = ["tab", "record", "text"].includes(kind), dialogs = [...document.querySelectorAll(".modal")].filter(shown), roots = dialogs.length ? [dialogs.at(-1), document] : [document];
    for (const root of roots) {
        const hits = [...root.querySelectorAll(css)].filter((el) => shown(el) && !host.contains(el));
        const hit = byText ? hits.find((el) => el.textContent.trim() === name) || hits.find((el) => el.textContent.includes(name)) : hits[0];
        if (hit) { return hit; }
    }
    return null;
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const until = async (fn, ms = 4000) => { for (const end = Date.now() + ms; Date.now() < end; await wait(40)) { const v = fn(); if (v) { return v; } } return null; };
function click(el) { el.scrollIntoView({ block: "nearest" }); const o = { bubbles: true, cancelable: true, view: window, button: 0 };
    el.dispatchEvent(new PointerEvent("pointerdown", o)); el.dispatchEvent(new MouseEvent("mousedown", o)); el.focus?.(); el.dispatchEvent(new PointerEvent("pointerup", o)); el.dispatchEvent(new MouseEvent("mouseup", o)); el.click(); }
function type(input, value) { input.focus(); input.value = value; input.dispatchEvent(new InputEvent("input", { bubbles: true, data: value })); }
async function perform(act) {   // one action of a step, in the live copy
    const target = act.click || act.fill || act.pick, name = !act.click && target.startsWith("field:") && target.slice(6);
    const edited = () => [...document.querySelectorAll(".o_field_widget")].find((w) => w.getAttribute("name") === name && w.querySelector("input, textarea, select"));
    const el = name && await until(edited, 1500) || await until(() => locate(target));   // in a list the column header has the same name
    if (!el) { live.log.push(`STEP ACTION: nothing found for ${target}`); return false; }
    if (act.click) { click(kindTarget(target, el)); }
    else { const input = el.matches("input, textarea, select") ? el : el.querySelector("input, textarea, select");
        if (!input) { live.log.push(`STEP ACTION: ${target} cannot be edited`); return false; }
        if (act.fill) { type(input, act.value); input.dispatchEvent(new Event("change", { bubbles: true })); input.blur(); }
        else if (input.tagName === "SELECT") { input.value = [...input.options].find((o) => o.textContent.trim() === act.value)?.value; input.dispatchEvent(new Event("change", { bubbles: true })); }
        else { click(input); type(input, act.value); const item = await until(() => [...document.querySelectorAll(".o-autocomplete--dropdown-item, .o_select_menu_item")].find((o) => shown(o) && o.textContent.trim() === act.value));
            if (!item) { live.log.push(`STEP ACTION: "${act.value}" is not offered in ${target}`); return false; } click(item.querySelector("a") || item); } }
    await live.idle(); await wait(60); await live.idle();
    const invalid = [...document.querySelectorAll(".o_field_invalid[name]")].filter(shown).map((el) => el.getAttribute("name"));
    if (invalid.length) { live.log.push(`STEP ${at + 1}: Odoo marks ${[...new Set(invalid)].join(", ")} as missing or invalid; give the sample record a value`); }
    return true;
}
const kindTarget = (at, el) => at.startsWith("record:") ? el.querySelector("td.o_data_cell:not(.o_handle_cell)") || el : el;

// ---------------------------------------------------------------- the page
const host = document.createElement("div"); host.id = "mock-shell"; document.documentElement.append(host);
const root = host.attachShadow({ mode: "open" });
const steps = P.steps, byId = Object.fromEntries((P.criteria || []).map((c) => [c.id, c]));
const stepOf = (id) => steps.findIndex((s) => (s.criteria || []).includes(id));
const chip = (id) => byId[id] ? `<button class="chip" data-ac="${esc(id)}" title="${esc(byId[id].then)}">${esc(id)}</button>` : "";
const dev = P.technical;
const rows = (head, body) => body.length ? `<table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${body.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>` : "";
const list = (title, items) => items?.length ? `<h3>${title}</h3><ul>${items.map((i) => `<li>${lines(i)}</li>`).join("")}</ul>` : "";
root.innerHTML = `<style>${P.css}</style>
<main id="cover"><header><div class="kicker"><img src="${P.icon}" alt=""> Odoo ${esc(P.version)}${P.internal ? live ? " · Live copy" : " · Developer copy" : ""}</div><img class="logo" src="${P.logo}" alt="Odoo"><h1>${esc(P.title)}</h1><p>${lines(P.summary)}</p></header>
<section>
<div class="callout"><b>Interactive mock.</b> Press <b>Get started</b>, then <b>Next</b>. ${live ? "The screens are real Odoo screens on sample data: you can also type, save and open records. Each step starts again from the sample data." : "On each screen the highlighted spot shows where to click; clicking it, or Next, moves on."}</div>
<div class="callout"><b>Numbered notes</b> <span class="pin still">1</span> explain part of a screen. Click one to read it. What this solution adds is outlined in <span class="pink">pink</span>. Both can be hidden from the bar below.</div>
${P.internal && !live ? `<div class="callout"><b>Developer:</b> give Claude this page (its link, folder or zip) with <code>/odoo-acceptance</code>. It takes over the criteria below, already approved, and builds until each one passes.</div><div class="callout"><b>Something to change?</b> Press <b>Review</b> in the bar below, click it on the screen, and send all your changes to Claude at once.</div><div class="callout"><b>A note for a colleague?</b> Press <b>Sticky note</b> and click where it should go. It stays there for everyone who can open this page, and is not sent to Claude.</div>` : ""}${P.internal ? "" : `<div class="callout"><b>Any remarks?</b> Press <b>Sticky note</b> in the bar below, click where it belongs, on a screen or on a line of the acceptance criteria, and write. When you are done, press <b>Save file</b> and send us that file: your notes are inside it.</div>`}
<h2>Workflow</h2>${rows(["#", "Step", "Shows"], steps.map((s, i) => [`<button class="num" data-go="${i}">${i + 1}</button>`, `<b>${esc(s.title)}</b><br>${lines(s.text)}`, (s.criteria || []).map(chip).join(" ")]))}
${P.criteria?.length ? `<h2>Acceptance criteria</h2><p class="muted">The solution is accepted when every line below is true.</p>${rows(["ID", "Given", "When", "Then", "Must not", ...(P.internal ? ["Check"] : []), "Step"], P.criteria.map((c) => [`<b id="${esc(c.id)}">${esc(c.id)}</b>`, lines(c.given), lines(c.when), lines(c.then), lines(c.must_not || ""), ...(P.internal ? [esc(c.check || "")] : []), stepOf(c.id) >= 0 ? `<button class="num" data-go="${stepOf(c.id)}">${stepOf(c.id) + 1}</button>` : `<span class="muted">${esc(c.no_screen || "")}</span>`]))}` : ""}
${list("Not included", P.out_of_scope)}
${P.decisions?.length ? `<h2>Decisions</h2>${rows(["Area", "Question", "Answer"], P.decisions.map((d) => [esc(d.area), lines(d.question || d.open || ""), d.open ? "<b>Open: settle before building</b>" : d.skip ? `<span class="muted">Not applicable: ${esc(d.skip)}</span>` : lines(d.answer)]))}` : ""}
${dev ? `<h2>For the developer</h2>${list("What exists already", dev.standard)}${dev.fields?.length ? "<h3>Fields</h3>" + rows(["Model", "Proposed name", "Label", "Type", "Notes"], dev.fields.map((f) => [f.model, `<code>${esc(f.name)}</code>`, esc(f.label), esc(f.type + (f.relation ? ` → ${f.relation}` : "")), lines(f.note || f.help)].map((c, i) => i ? c : `<code>${esc(c)}</code>`))) : ""}${list("New models", dev.models)}${list("Access rights", dev.access)}${list("Logic", dev.logic)}${list("Undo paths", dev.undo)}${list("Existing data", dev.data)}${list("Open questions", dev.questions)}` : ""}
</section></main>
<div id="layer"></div><div id="hot"></div><div id="tip" hidden></div>
<nav><div class="ctl"><button id="prev">Previous</button><button id="next" class="main">Next</button></div>
<div class="step"><b id="title"></b><span id="text"></span></div><div class="dots">${["", ...steps].map((_, i) => `<button data-go="${i - 1}" title="${i ? esc(steps[i - 1].title) : "First page"}"></button>`).join("")}</div>
<label><input type="checkbox" id="notes" checked> Notes</label><label><input type="checkbox" id="pink" checked> Additions</label></nav>`;
const $ = (id) => root.getElementById(id);
const pink = (kind, end, css) => P.additions?.[kind]?.length ? P.additions[kind].map((s) => `html.mock-pink ${s}${end}`).join(",") + `{${css}}` : "";
// claude.ai puts the page inside a page of its own: the Odoo styles are then in the body, where the first change of step would delete them
document.head.append(...document.body.querySelectorAll(":scope > style, :scope > link[rel=stylesheet]"));
const page = document.createElement("style"); page.id = "mock-page-style";
page.textContent = `html{height:100%!important;overflow:hidden!important}body{height:calc(100vh - 64px)!important;max-height:calc(100vh - 64px)!important;overflow:hidden!important;transform:translateZ(0)}.modal-dialog{max-height:calc(100vh - 96px)}` +
    pink("single", "", "outline:2px solid #e0218a!important;outline-offset:1px;border-radius:2px") +
    pink("columns", "", "outline:2px solid #e0218a!important;outline-offset:-3px;border-radius:4px") + pink("tables", " th", "outline:none!important") +   // inside the cell: a table cuts off what sticks out
    pink("tables", "", "position:relative") + pink("tables", "::after", 'content:"";position:absolute;inset:0;border:2px solid #e0218a;border-radius:2px;pointer-events:none;z-index:5');
document.head.append(page); document.documentElement.classList.add("mock-pink");

let at = -1, sub = 0, busy = false;
const acts = () => steps[at]?.do || [];
function bar() {
    const s = steps[at], act = acts()[sub];
    $("cover").hidden = at >= 0;
    $("title").textContent = s ? `${at + 1}. ${s.title}` : P.title; $("text").textContent = s ? (act?.say || (sub && acts()[sub - 1]?.then) || s.text) : "";
    $("prev").hidden = at < 0; $("next").textContent = at < 0 ? "Get started" : "Next"; $("next").disabled = at === steps.length - 1 && !act;
    root.querySelectorAll(".dots button").forEach((b, i) => b.classList.toggle("on", i === at + 1));
    $("tip").hidden = true;
}
function paint(frame) { const doc = new DOMParser().parseFromString(frame.html, "text/html"); clean(doc.body); document.body.className = frame.body; document.documentElement.className = frame.root + ($("pink").checked ? " mock-pink" : ""); document.body.replaceChildren(...doc.body.childNodes); for (const [i, top] of frame.scroll) { const el = document.body.querySelector(`[data-mock-scroll="${i}"]`); if (el) { el.scrollTop = top; } } }
async function go(i, n = 0) {
    if (busy) { return; } busy = true; host.classList.add("busy"); at = i; sub = n; bar();
    try { if (at >= 0) { if (live) { try { await live.show(steps[at]); for (let k = 0; k < n; k++) { await perform(acts()[k]); } } catch (e) { live.log.push(`STEP ${at + 1} "${steps[at].title}": ${e.cause?.message || e.message}`); } } else { paint(FR[at][Math.min(n, FR[at].length - 1)]); } } }
    finally { busy = false; host.classList.remove("busy"); draw(); window.MOCK_REVIEW?.painted(); }
}
async function next() {
    if (busy) { return; }
    if (at >= 0 && sub < acts().length) { if (!live) { return go(at, sub + 1); } busy = true; const act = acts()[sub]; try { await perform(act); } finally { busy = false; } sub++; bar(); draw(); return; }
    if (at < steps.length - 1) { return go(at + 1); }
}
const prev = () => sub ? go(at, sub - 1) : go(at - 1);
root.addEventListener("click", (e) => { const b = e.target.closest("[data-go], [data-ac]"); if (b?.dataset.go !== undefined) { go(+b.dataset.go); } else if (b?.dataset.ac) { root.getElementById(b.dataset.ac)?.scrollIntoView({ behavior: "smooth", block: "center" }); } });
$("next").onclick = next; $("prev").onclick = prev; $("notes").onchange = draw; $("pink").onchange = (e) => document.documentElement.classList.toggle("mock-pink", e.target.checked);

// notes and the "click here" spot follow the screen
function draw() {
    const layer = $("layer"), s = steps[at]; layer.replaceChildren();
    if (!s || busy) { $("hot").style.display = "none"; return; }
    if ($("notes").checked) { (s.notes || []).forEach((n, i) => { const el = locate(n.at); if (!el) { return; } const b = el.getBoundingClientRect(), pin = document.createElement("button"); pin.className = "pin"; pin.textContent = i + 1; const head = el.tagName === "TH";   // beside a column header is already the next column
        pin.style.left = Math.min(head ? b.left + b.width / 2 - 10 : b.right + 4, innerWidth - 26) + "px"; pin.style.top = Math.max(b.top - (head ? 12 : 8), 2) + "px";
        pin.onclick = (e) => { e.stopPropagation(); const t = $("tip"); t.textContent = n.text; t.hidden = false; t.style.left = Math.min(b.left, innerWidth - 340) + "px"; t.style.top = Math.min(b.bottom + 10, innerHeight - 190) + "px"; }; layer.append(pin); }); }
    const act = acts()[sub], el = act && locate(act.click || act.fill || act.pick);
    if (el && !window.MOCK_REVIEW?.on) { const b = el.getBoundingClientRect(); Object.assign($("hot").style, { display: "block", left: b.left - 4 + "px", top: b.top - 4 + "px", width: b.width + 8 + "px", height: b.height + 8 + "px" }); } else { $("hot").style.display = "none"; }   // never hide and show it again: that restarts its animation
}
setInterval(() => { if (at >= 0 && !busy) { const open = !$("tip").hidden; draw(); $("tip").hidden = !open; } }, 300);
root.addEventListener("click", (e) => { if (!e.target.closest(".pin, #tip")) { $("tip").hidden = true; } });
document.addEventListener("click", (e) => { if (at < 0 || e.composedPath().includes(host)) { return; } $("tip").hidden = true;
    if (window.MOCK_REVIEW?.on) { e.preventDefault(); e.stopPropagation(); window.MOCK_REVIEW.click(e.target); return; }
    if (!live) { e.preventDefault(); e.stopPropagation(); const act = acts()[sub], el = act && locate(act.click || act.fill || act.pick); if (el?.contains(e.target)) { next(); } else { $("hot").classList.remove("pulse"); void $("hot").offsetWidth; $("hot").classList.add("pulse"); } }
    else if (!busy && e.isTrusted) { const act = acts()[sub], el = act?.click && locate(act.click); if (el?.contains(e.target)) { sub++; bar(); } } }, true);
if (!live) { document.addEventListener("submit", (e) => e.preventDefault(), true); }

// Recorded screens hold no script, no handler, no address and no condition from the view. Done when recording and again when showing.
const DROP = "script, iframe, frame, link, style, meta, base, object, embed, animate, set, animateTransform, animateMotion";
const RULES = /^(on.*|action|formaction|srcset|ping|background|target|data-tooltip.*|data-src|data-menu-xmlid|data-section|invisible|column_invisible|domain|context|options|groups|confirm|help|modifiers|decoration-.*|can_.*|t-.*)$/;
function clean(top) {
    top.querySelectorAll(DROP).forEach((el) => el.remove());
    top.querySelectorAll("*").forEach((el) => { for (const { name, value } of [...el.attributes]) {
        const n = name.toLowerCase(), input = el.matches("input, textarea, select");
        if (RULES.test(n) || (/^(readonly|required)$/.test(n) && !input) || (/(^|:)href$/.test(n) && !value.startsWith("#"))) { el.removeAttribute(name); }
        else if (n === "src" && !/^data:image\//.test(value)) { el.setAttribute(name, AV); } } });
    return top; }

// used by record.py
window.MOCK_SHELL = { go, next, locate, missing: () => (steps[at]?.notes || []).filter((n) => !locate(n.at)).map((n) => n.at), state: () => ({ at, sub, busy, acts: acts().length }),
    capture() { const scroll = []; document.body.querySelectorAll("*").forEach((el) => { if (el.scrollTop) { el.setAttribute("data-mock-scroll", scroll.length); scroll.push([String(scroll.length), el.scrollTop]); } });
        document.body.querySelectorAll("input, textarea, select").forEach((el) => { if (el.type === "checkbox" || el.type === "radio") { el.toggleAttribute("checked", el.checked); } else if (el.tagName === "TEXTAREA") { el.textContent = el.value; } else if (el.tagName === "SELECT") { [...el.options].forEach((o) => o.toggleAttribute("selected", o.selected)); } else { el.setAttribute("value", el.value); } });
        const copy = clean(document.body.cloneNode(true));
        return { html: copy.innerHTML, body: document.body.className, root: document.documentElement.className.replace("mock-pink", "").trim(), scroll }; } };
const AV = "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><rect width="40" height="40" fill="#875a7b"/><circle cx="20" cy="15" r="7" fill="#fff"/><path d="M6 38c2-10 26-10 28 0" fill="#fff"/></svg>');
const fix = (img) => { if (img.tagName === "IMG" && !/^(data|blob):/.test(img.getAttribute("src") || "data:")) { img.src = AV; } };
new MutationObserver((all) => { for (const m of all) { if (m.type === "attributes") { fix(m.target); } m.addedNodes.forEach((n) => { if (n.nodeType === 1) { fix(n); n.querySelectorAll?.("img").forEach(fix); } }); } }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["src"] });
bar();
})();
