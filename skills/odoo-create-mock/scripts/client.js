// Loaded BEFORE Odoo's own code, in the live copy only. It plays the server: Odoo's real client runs on top of it.
// Every backend call goes through XMLHttpRequest or fetch in 17.0 to 20.0, so those two are all that is replaced.
(() => {
"use strict";
const M = window.MOCK, X = window.MOCK_ODOO, S = X.session, V = X.major;
const UID = S.uid, CURRENCIES = structuredClone(S.currencies || {});   // Odoo deletes both from the session once read
const log = [];
const note = (text) => { if (!log.includes(text)) { log.push(text); } };

// ---------------------------------------------------------------- sample data
let DB, seq;
const fieldsOf = (model) => X.fields[model] || {};
const table = (model) => (DB[model] ||= new Map());
const label = (model, rec) => !rec ? "" : rec.display_name || rec[X.rec_names[model] || "name"] || rec.name || `${model} ${rec.id}`;
const find = (model, key) => typeof key === "number" ? table(model).get(key)
    : [...table(model).values()].find((r) => r._key === key) || [...table(model).values()].find((r) => label(model, r) === key);
const empty = (f) => !f ? false : /2many$/.test(f.type) ? [] : ["integer", "float", "monetary"].includes(f.type) ? 0 : f.store === false && ["char", "text"].includes(f.type) ? "" : false;

function refId(model, value) {
    if (value === false || value === null || value === undefined || value === "") { return false; }
    if (typeof value === "number") { return value; }
    if (Array.isArray(value)) { return value[0]; }
    if (typeof value === "object") { return value.id || insert(model, value).id; }
    return (find(model, value) || insert(model, { [X.rec_names[model] || "name"]: value, _named: true })).id;   // only named so far, "records" may still describe it
}
function insert(model, values, base = {}) {
    const name = values._key || values[X.rec_names[model] || "name"] || values.name, fields = fieldsOf(model);
    const named = !values._named && name && [...table(model).values()].find((r) => r._named && label(model, r) === name);   // mentioned before it was described: the same record
    const rec = named || { id: ++seq };
    delete rec._named;
    table(model).set(rec.id, rec);
    if (fields.currency_id) { rec.currency_id = X.currency_id; }
    if (fields.company_id) { rec.company_id = 1; }
    if (fields.active) { rec.active = true; }
    apply(model, rec, evalAll(M.defaults?.[model], model, rec));
    apply(model, rec, { ...base, ...values });
    for (const [name, f] of Object.entries(fields)) { if (f.type === "selection" && f.required && !rec[name] && f.selection?.length) { rec[name] = f.selection[0][0]; } }
    return rec;
}
function apply(model, rec, values) {
    const fields = fieldsOf(model);
    for (const [name, value] of Object.entries(values || {})) {
        const f = fields[name];
        if (f?.type === "many2one") {
            rec[name] = refId(f.relation, value);
        } else if (f && /2many$/.test(f.type)) {
            let ids = value?.length && !value.some(Array.isArray) ? [] : [...(rec[name] || [])];   // a plain list replaces what was there, Odoo's commands change it
            const back = f.type === "one2many" && f.relation_field ? { [f.relation_field]: rec.id } : {};
            for (const item of value || []) {
                if (!Array.isArray(item)) { ids.push(typeof item === "object" ? insert(f.relation, item, back).id : refId(f.relation, item)); continue; }
                const [cmd, id, vals] = item;
                if (cmd === 0) { ids.push(insert(f.relation, vals, back).id); }
                if (cmd === 1) { const line = table(f.relation).get(id); if (line) { apply(f.relation, line, vals); } }
                if (cmd === 2 || cmd === 3) { ids = ids.filter((i) => i !== id); }
                if (cmd === 4 && !ids.includes(id)) { ids.push(id); }
                if (cmd === 5) { ids = []; }
                if (cmd === 6) { ids = [...vals]; }
            }
            rec[name] = [...new Set(ids)];
        } else { rec[name] = value; }
    }
}
// Odoo's form never sends a read-only field, a real server computes it again. So on saving, `onchange` runs too, but only for the fields that were not sent.
function save(model, rec, sent, fresh = false) {
    const fields = fieldsOf(model), was = fresh ? {} : { ...rec }, lines = [], known = {};
    if (fresh) { apply(model, was, Object.fromEntries(Object.entries(evalAll(M.defaults?.[model], model, rec)).filter(([n]) => !/2many$/.test(fields[n]?.type)))); }
    for (const [n, v] of Object.entries(sent || {})) {
        if (!/2many$/.test(fields[n]?.type)) { continue; }
        const to = fields[n].relation; known[n] = new Set(fresh ? [] : table(to).keys());
        for (const [cmd, id, vals] of (v || []).filter(Array.isArray)) { const line = cmd === 1 && table(to).get(id); if (line) { lines.push([to, line, { ...line }, vals]); } }
    }
    if (!fresh) { apply(model, rec, sent); }
    for (const [n, ids] of Object.entries(known)) {
        const added = (rec[n] || []).filter((id) => !ids.has(id));
        for (const [cmd, , vals] of (sent[n] || []).filter(Array.isArray)) { const line = cmd === 0 && table(fields[n].relation).get(added.shift()); if (line) { save(fields[n].relation, line, vals, true); } }
    }
    for (const line of lines) { follow(...line); }
    follow(model, rec, was, sent);
}
function follow(model, rec, was, sent) {
    for (const [n, targets] of Object.entries(M.onchange?.[model] || {})) {
        if (!(n in (sent || {})) || (/2many$/.test(fieldsOf(model)[n]?.type) ? !sent[n]?.length : (rec[n] || false) === (was[n] || false))) { continue; }
        for (const [target, code] of Object.entries(targets)) { if (!(target in sent)) { apply(model, rec, { [target]: evalAll({ v: "=" + code }, model, rec).v }); } }
    }
}

// ---------------------------------------------------------------- expressions: "=..." in mock.json
const view = (model, rec) => new Proxy(rec, { get(target, name) {
    const f = fieldsOf(model)[name], value = target[name];
    if (name === "display_name") { return label(model, target); }
    if (f?.type === "many2one") { const r = value && table(f.relation).get(value); return r ? view(f.relation, r) : false; }
    if (f && /2many$/.test(f.type)) { return (value || []).map((id) => table(f.relation).get(id)).filter(Boolean).map((r) => view(f.relation, r)); }
    return value === undefined ? empty(f) : value;
} });
const money = (n) => { const c = CURRENCIES[X.currency_id], t = Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return !c ? t : c.position === "after" ? `${t} ${c.symbol}` : `${c.symbol} ${t}`; };
const helpers = { money, next: (n = 4) => String(seq).padStart(n, "0"), today: () => M.today || "2026-01-15",
    sum: (rows, f) => rows.reduce((total, r) => total + (Number(r[f]) || 0), 0),
    records: (model) => [...table(model).values()].map((r) => view(model, r)) };
function evaluate(code, model, rec, parent, how = "run") {   // expression.js reads them: never eval or Function
    try { return window.MOCK_EXPRESSION[how](code, { r: rec && view(model, rec), parent, ...helpers }); }
    catch (e) { note(`EXPRESSION ${code}: ${e.message}`); return false; }
}
const text = (value, model, rec, parent) => typeof value === "string" && value.includes("${") ? evaluate(value, model, rec, parent, "fill") : value;
const evalAll = (values, ...args) => Object.fromEntries(Object.entries(values || {}).map(([k, v]) => {
    v = typeof v === "string" && v.startsWith("=") ? evaluate(v.slice(1), ...args) : text(v, ...args);
    return [k, v && typeof v === "object" && !Array.isArray(v) && "id" in v ? v.id : v]; }));

function recompute(model, rec, up = true) {
    const fields = fieldsOf(model);
    for (const [name, f] of Object.entries(fields)) {
        if (f.type === "one2many" && M.compute?.[f.relation]) { for (const id of rec[name] || []) { const l = table(f.relation).get(id); if (l) { recompute(f.relation, l, false); } } }
    }
    for (const [name, code] of Object.entries(M.compute?.[model] || {})) { apply(model, rec, { [name]: evaluate(code, model, rec) }); }
    if (up) { for (const [name, f] of Object.entries(fields)) { const p = f.type === "many2one" && M.compute?.[f.relation] && table(f.relation).get(rec[name]); if (p) { recompute(f.relation, p, false); } } }
}
function reset(patches = []) {
    DB = {}; seq = 100;
    table("res.company").set(1, { id: 1, name: M.company || "Example Company", _named: true });
    table("res.users").set(UID, { id: UID, name: M.user || "Demo User", _named: true });
    for (const [id, c] of Object.entries(CURRENCIES)) { table("res.currency").set(+id, { id: +id, name: c.name || c.symbol, symbol: c.symbol, rounding: 0.01, inverse_rate: 1, rate: 1 }); }
    for (const [model, rows] of Object.entries(M.records || {})) { for (const row of rows) { insert(model, row); } }
    for (const { model, record, values } of patches) { const rec = find(model, record); if (rec) { apply(model, rec, evalAll(values, model, rec)); } else { note(`STEP DATA: no ${model} "${record}"`); } }
    for (const model of Object.keys(M.records || {})) { for (const rec of table(model).values()) { recompute(model, rec); } }
}

// ---------------------------------------------------------------- reading
function totals(rec) {
    const total = rec.amount_total || 0, untaxed = rec.amount_untaxed ?? total, tax = total - untaxed, c = X.currency_id;
    if (V < 18) { return { amount_untaxed: untaxed, amount_total: total, formatted_amount_untaxed: money(untaxed), formatted_amount_total: money(total), groups_by_subtotal: tax ? { "Untaxed Amount": [{ group_key: 1, tax_group_id: 1, tax_group_name: M.tax_label || "Taxes", tax_group_amount: tax, tax_group_base_amount: untaxed, formatted_tax_group_amount: money(tax), formatted_tax_group_base_amount: money(untaxed) }] } : {},
        subtotals: tax ? [{ name: "Untaxed Amount", amount: untaxed, formatted_amount: money(untaxed) }] : [], subtotals_order: tax ? ["Untaxed Amount"] : [], display_tax_base: false }; }
    const sub = tax ? [{ name: "Untaxed Amount", base_amount: untaxed, base_amount_currency: untaxed, tax_amount: tax, tax_amount_currency: tax,
        tax_groups: [{ id: 1, group_name: M.tax_label || "Taxes", involved_tax_ids: [], base_amount: untaxed, base_amount_currency: untaxed, tax_amount: tax, tax_amount_currency: tax, display_base_amount: untaxed, display_base_amount_currency: untaxed }] }] : [];
    return { currency_id: c, currency_pd: 0.01, company_currency_id: c, company_currency_pd: 0.01, has_tax_groups: !!tax, same_tax_base: true, subtotals: sub, base_amount: untaxed, base_amount_currency: untaxed, tax_amount: tax, tax_amount_currency: tax, total_amount: total, total_amount_currency: total };
}
function read(model, rec, spec) {
    const out = { id: rec.id }, fields = fieldsOf(model);
    for (const [name, sub] of Object.entries(spec || {})) {
        const f = fields[name];
        let value = rec[name] === undefined ? empty(f) : rec[name];
        if (name === "display_name") { value = label(model, rec); }
        else if (name === "tax_totals") { value = totals(rec); }
        else if (!f && /(_ids|_line|_lines)$/.test(name)) { value = []; }
        else if (f?.type === "many2one" && value && sub?.fields) { const r = table(f.relation).get(value); value = r ? read(f.relation, r, sub.fields) : false; }
        else if (f && /2many$/.test(f.type)) { const ids = value.filter((id) => table(f.relation).has(id)); value = sub?.fields ? ids.slice(0, sub.limit || undefined).map((id) => read(f.relation, table(f.relation).get(id), sub.fields)) : ids; }
        out[name] = value;
    }
    return out;
}
const plain = (model, rec, names) => { const spec = Object.fromEntries((names?.length ? names : Object.keys(fieldsOf(model))).map((n) => [n, {}])); const out = read(model, rec, spec);
    for (const n of Object.keys(out)) { const f = fieldsOf(model)[n]; if (f?.type === "many2one" && out[n]) { out[n] = [out[n], label(f.relation, table(f.relation).get(out[n]))]; } } return out; };

// lenient: a condition on something the sample record does not mention is taken as met (choice lists ask for flags like sale_ok)
function matches(model, rec, domain, lenient = false) {
    const items = [...(domain || [])];
    const leaf = ([path, op, wanted]) => {
        if (path === 1 || path === 0 || path === "id" && typeof wanted === "undefined") { return !!path; }
        const [name, ...rest] = String(path).split("."), f = fieldsOf(model)[name];
        if (lenient && name !== "id" && rec[name] === undefined) { return true; }
        const value = name === "id" ? rec.id : rec[name] ?? empty(f);
        if (rest.length && f?.relation) { return [].concat(value || []).some((id) => { const r = table(f.relation).get(id); return r && matches(f.relation, r, [[rest.join("."), op, wanted]]); }); }
        const words = f?.relation ? [].concat(value || []).map((id) => label(f.relation, table(f.relation).get(id))).join(" ") : name === "display_name" ? label(model, rec) : String(value || "");
        const list = Array.isArray(value) ? value : [value], want = [].concat(wanted);
        const has = () => list.some((v) => want.includes(v)) || (typeof wanted === "string" && f?.relation && words === wanted) || (!list.length && want.includes(false));
        switch (op) {
            case "=": case "in": return has();
            case "!=": case "<>": case "not in": return !has();
            case "child_of": case "parent_of": return typeof wanted === "string" ? words.toLowerCase().includes(wanted.toLowerCase()) : has();
            case "ilike": case "like": case "=ilike": return words.toLowerCase().includes(String(wanted).toLowerCase());
            case "not ilike": case "not like": return !words.toLowerCase().includes(String(wanted).toLowerCase());
            case ">": return value > wanted; case "<": return value !== false && value < wanted;
            case ">=": return value >= wanted; case "<=": return value !== false && value <= wanted;
            default: return true;
        }
    };
    const next = () => { const t = items.shift(); if (t === "&") { const a = next(), b = next(); return a && b; } if (t === "|") { const a = next(), b = next(); return a || b; } if (t === "!") { return !next(); } return Array.isArray(t) ? leaf(t) : true; };
    let ok = true; while (items.length) { ok = next() && ok; } return ok;
}
function search(model, domain, order, offset = 0, limit, lenient = false) {
    let rows = [...table(model).values()].filter((r) => matches(model, r, domain, lenient) && (r.active !== false || JSON.stringify(domain || []).includes('"active"')));
    const [name, way] = String(order || "").split(",")[0].trim().split(/\s+/);
    if (name && fieldsOf(model)[name]) { const f = fieldsOf(model)[name], key = (r) => f.type === "many2one" ? table(f.relation).get(r[name])?.sequence ?? label(f.relation, table(f.relation).get(r[name])) : r[name] ?? empty(f);
        rows = rows.map((r, i) => [r, i]).sort(([a, i], [b, j]) => { const x = key(a), y = key(b); return (x < y ? -1 : x > y ? 1 : 0) * (/desc/i.test(way) ? -1 : 1) || i - j; }).map(([r]) => r); }
    return { length: rows.length, rows: rows.slice(offset || 0, limit ? (offset || 0) + limit : undefined) };
}
function groups(model, k) {
    const by = [].concat(k.groupby || [])[0], [name, unit] = String(by).split(":"), f = fieldsOf(model)[name];
    const found = search(model, k.domain, k.order).rows, map = new Map();
    const span = (value) => { const d = new Date(value.slice(0, 10) + "T00:00:00Z"), m = unit || "month"; const from = new Date(Date.UTC(d.getUTCFullYear(), m === "year" ? 0 : m === "quarter" ? Math.floor(d.getUTCMonth() / 3) * 3 : d.getUTCMonth(), m === "day" ? d.getUTCDate() : 1)); const to = new Date(from);
        if (m === "day") { to.setUTCDate(to.getUTCDate() + 1); } else { to.setUTCMonth(to.getUTCMonth() + (m === "year" ? 12 : m === "quarter" ? 3 : 1)); } const iso = (x) => x.toISOString().slice(0, 10);
        return { key: iso(from), value: [iso(from), from.toLocaleDateString("en-US", { month: "long", year: "numeric", timeZone: "UTC", ...(m === "day" ? { day: "numeric" } : {}) })], domain: ["&", [name, ">=", iso(from)], [name, "<", iso(to)]] }; };
    if (f?.type === "many2one" && /stage/.test(f.relation)) { for (const s of table(f.relation).values()) { map.set(s.id, { value: [s.id, label(f.relation, s)], domain: [[name, "=", s.id]], rows: [], fold: !!s.fold, seq: s.sequence }); } }
    for (const rec of found) {
        const raw = rec[name] ?? empty(f), dated = raw && ["date", "datetime"].includes(f?.type) ? span(raw) : null, keys = dated ? [dated.key] : Array.isArray(raw) ? raw.length ? raw : [false] : [raw];
        for (const key of keys) { if (!map.has(key)) { map.set(key, { value: dated ? dated.value : f?.relation && key ? [key, label(f.relation, table(f.relation).get(key))] : key, domain: dated ? dated.domain : [[name, "=", key]], rows: [] }); } map.get(key).rows.push(rec); }
    }
    const aggregates = (V >= 19 ? k.aggregates : k.fields) || [];
    const all = [...map.values()].map((g) => {
        const out = { [by]: g.value };
        for (const spec of aggregates) { const [field, how] = String(spec).split(":"); const ff = fieldsOf(model)[field]; if (["integer", "float", "monetary"].includes(ff?.type)) { const total = g.rows.reduce((t, r) => t + (r[field] || 0), 0); out[V >= 19 ? spec : field] = how === "avg" ? total / (g.rows.length || 1) : total; } else if (V >= 19 && spec !== "__count") { out[spec] = how?.startsWith("array_agg") ? [...new Set(g.rows.map((r) => r[field] || false))] : false; } }
        if (V >= 19) { out.__count = g.rows.length; out.__extra_domain = g.domain; if (k.auto_unfold && !g.fold && k.unfold_read_specification) { out.__records = g.rows.slice(0, k.unfold_read_default_limit || 80).map((r) => read(model, r, k.unfold_read_specification)); } if (g.fold) { out.__fold = true; } }
        else { out[`${name}_count`] = out.__count = g.rows.length; out.__domain = ["&", ...g.domain.length > 1 ? g.domain : g.domain, ...(k.domain?.length ? k.domain : [[1, "=", 1]])]; out.__fold = !!g.fold; if (f && ["date", "datetime"].includes(f.type) && g.value) { out.__range = { [by]: { from: g.domain[1][2], to: g.domain[2][2] } }; out[by] = g.value[1]; } }
        return out;
    });
    return { groups: all, length: all.length };
}

// ---------------------------------------------------------------- actions and buttons
const fault = (message) => { throw { mock: message }; };
const notify = (message, type = "info", next) => ({ type: "ir.actions.client", tag: "display_notification", params: { message, type, sticky: false, ...(next ? { next } : {}) } });
const outside = () => notify("This is not part of the mock.", "warning");
const opened = new Set();   // the actions this step used, for record.py
const open = (key, extra = {}) => { const a = X.actions[key]; opened.add(key); if (!a) { note(`ACTION "${key}" is not in mock.json`); return outside(); } return { ...structuredClone(a), ...extra, context: { ...a.context, ...extra.context } }; };
const ruleFor = (model, method, rec, parent) => (M.buttons || []).find((b) => b.model === model && b.method === method && (!b.when || evaluate(b.when, model, rec, parent)));
function press(model, method, ids, context = {}) {
    if (!(M.buttons || []).some((b) => b.model === model && b.method === method)) { note(`BUTTON ${model}.${method} has no rule in mock.json`); return outside(); }
    let result = false;
    for (const id of ids.length ? ids : [false]) {
        const rec = table(model).get(id), up = context.active_model && table(context.active_model).get(context.active_id), parent = up && view(context.active_model, up);
        const rule = ruleFor(model, method, rec, parent);
        if (!rule) { continue; }
        if (rule.error) { fault(text(rule.error, model, rec, parent)); }
        if (rule.set && rec) { apply(model, rec, evalAll(rule.set, model, rec, parent)); recompute(model, rec); }
        if (rule.set_parent && up) { apply(context.active_model, up, evalAll(rule.set_parent, model, rec, parent)); recompute(context.active_model, up); }
        for (const c of [].concat(rule.create || [])) { recompute(c.model, insert(c.model, evalAll(c.values, model, rec, parent))); }
        const close = rule.close ? { type: "ir.actions.act_window_close" } : undefined;
        if (rule.open) { const a = X.actions[rule.open], target = rule.record && a ? find(a.res_model, rule.record) || find(a.res_model, evaluate(rule.record.replace(/^=/, ""), model, rec, parent)) : null;
            result = open(rule.open, { ...(target ? { res_id: target.id, views: a.views.filter((v) => v[1] === "form") } : {}), context: { active_id: id, active_ids: ids, active_model: model } }); }
        else if (rule.notify) { result = notify(text(rule.notify, model, rec, parent), rule.notify_type || "success", close || (rule.set && !document.querySelector(".o_dialog, .modal") ? { type: "ir.actions.act_window_close" } : undefined)); }   // so that the form shows what changed
        else if (close) { result = close; }
    }
    return result;
}
function guard(model, rec) { const rule = ruleFor(model, "save", rec); if (rule?.error) { fault(text(rule.error, model, rec)); } }

// ---------------------------------------------------------------- the server methods the client calls
const byId = (model, ids) => [].concat(ids || []).map((id) => table(model).get(id)).filter(Boolean);
const METHODS = {
    get_views(model, a, k) {
        const views = {}; const asked = k.views || a[0] || [];
        const keys = Object.keys(X.actions).filter((key) => X.actions[key].res_model === model);
        for (const [id, type] of asked) { const t = type === "tree" ? "list" : type, all = keys.map((key) => X.views[`${key}/${t}`]).filter(Boolean); const v = all.find((x) => id && x.id === id) || all[0];
            views[type] = v ? { ...v, ...(t === "search" ? { filters: [] } : {}) } : { arch: `<${type}/>`, id: false, model, ...(t === "search" ? { filters: [] } : {}) }; if (!v && t !== "search") { note(`VIEW ${model} ${t} was not exported`); } }
        const models = {}; const add = (m) => { if (!models[m] && X.fields[m]) { models[m] = V < 18 ? X.fields[m] : { ...X.model_info[m], fields: X.fields[m] }; } };
        add(model); for (const f of Object.values(fieldsOf(model))) { if (/2many$/.test(f.type)) { add(f.relation); for (const g of Object.values(fieldsOf(f.relation))) { if (/2many$/.test(g.type)) { add(g.relation); } } } }
        return { views, models };
    },
    web_search_read(model, a, k) { const r = search(model, k.domain, k.order, k.offset, k.limit); return { length: r.length, records: r.rows.map((x) => read(model, x, k.specification)) }; },
    search_read(model, a, k) { return search(model, k.domain || a[0], k.order, k.offset, k.limit).rows.map((x) => plain(model, x, k.fields || a[1])); },
    web_read(model, a, k) { return byId(model, a[0]).map((x) => read(model, x, k.specification)); },
    read(model, a, k) { return byId(model, a[0]).map((x) => plain(model, x, k.fields || a[1])); },
    search_count: (model, a, k) => search(model, k.domain || a[0]).length,
    web_save(model, a, k) { const before = structuredClone(DB), kept = seq; let recs = byId(model, a[0]);
        try { if (recs.length) { for (const r of recs) { save(model, r, a[1]); } } else { recs = [insert(model, a[1])]; save(model, recs[0], a[1], true); } for (const r of recs) { recompute(model, r); guard(model, r); } }
        catch (e) { DB = before; seq = kept; throw e; }
        return recs.map((r) => read(model, r, k.specification)); },
    write(model, a) { for (const r of byId(model, a[0])) { save(model, r, a[1]); recompute(model, r); guard(model, r); } return true; },
    web_save_multi(model, a, k) { byId(model, a[0]).forEach((r, i) => { save(model, r, a[1][i]); recompute(model, r); }); return METHODS.web_read(model, a, k); },
    create: (model, a) => [].concat(a[0]).map((v) => { const r = insert(model, v); recompute(model, r); return r.id; }),
    unlink(model, a) { for (const id of [].concat(a[0])) { table(model).delete(id); } return true; },
    action_archive(model, a) { for (const r of byId(model, a[0])) { r.active = false; } return true; },
    action_unarchive(model, a) { for (const r of byId(model, a[0])) { r.active = true; } return true; },
    copy: (model, a) => byId(model, a[0]).map((r) => { const { id, ...rest } = structuredClone(r); return insert(model, rest).id; }),
    onchange(model, a, k) {
        const [ids, values, names, spec] = a, before = structuredClone(DB), kept = seq, changed = [].concat(names || []);
        try {
            const first = !ids.length && !changed.length;
            const defaults = Object.fromEntries(Object.entries(k.context || {}).filter(([n]) => n.startsWith("default_")).map(([n, v]) => [n.slice(8), v]));
            const up = k.context?.active_model && table(k.context.active_model).get(k.context.active_id);
            const rec = byId(model, ids)[0] || insert(model, first ? { ...evalAll(M.wizard_defaults?.[model], model, {}, up && view(k.context.active_model, up)), ...defaults } : {});
            const usable = Object.fromEntries(Object.entries(values || {}).map(([n, v]) => { const f = fieldsOf(model)[n];
                if (f?.type === "many2one" && v && typeof v === "object" && !Array.isArray(v)) { const p = v.id ? table(f.relation).get(v.id) : null; if (p) { apply(f.relation, p, v); return [n, p.id]; } return [n, insert(f.relation, v).id]; } return [n, v]; }));
            apply(model, rec, usable);
            const touched = new Set(Object.keys(M.compute?.[model] || {}));
            for (const n of changed) { for (const [target, code] of Object.entries(M.onchange?.[model]?.[n] || {})) { apply(model, rec, { [target]: evalAll({ v: "=" + code }, model, rec).v }); touched.add(target); } }
            recompute(model, rec, false);
            if (first) { const { id, ...value } = read(model, rec, spec); return { value }; }
            touched.add("tax_totals");
            const out = read(model, rec, Object.fromEntries(Object.entries(spec || {}).filter(([n]) => touched.has(n) && !/2many$/.test(fieldsOf(model)[n]?.type)))); delete out.id;
            return { value: out };
        } finally { DB = before; seq = kept; }
    },
    default_get: (model, a) => { const before = structuredClone(DB), kept = seq; const r = plain(model, insert(model, {}), a[0]); DB = before; seq = kept; delete r.id; return r; },
    name_search: (model, a, k) => search(model, k.args || k.domain, "", 0, 0, true).rows.filter((r) => label(model, r).toLowerCase().includes(String(k.name || a[0] || "").toLowerCase())).slice(0, k.limit || 8).map((r) => [r.id, label(model, r)]),
    web_name_search: (model, a, k) => METHODS.name_search(model, a, k).map(([id, display_name]) => ({ ...read(model, table(model).get(id), k.specification), id, display_name, __formatted_display_name: display_name })),
    name_create: (model, a) => { const id = refId(model, a[0]); return [id, a[0]]; },
    web_read_group: (model, a, k) => groups(model, k),
    read_group: (model, a, k) => groups(model, k).groups, formatted_read_group: (model, a, k) => groups(model, k).groups,
    read_progress_bar(model, a, k) { const out = {}, bar = k.progress_bar; for (const r of search(model, k.domain).rows) { const f = fieldsOf(model)[k.group_by], g = f?.relation ? r[k.group_by] || false : r[k.group_by]; const slot = (out[V >= 19 ? String(g) : f?.relation ? label(f.relation, table(f.relation).get(g)) : String(g)] ||= Object.fromEntries(Object.keys(bar.colors).map((c) => [c, 0]))); if (r[bar.field] in slot) { slot[r[bar.field]]++; } } return out; },
    fields_get: (model) => fieldsOf(model), has_group: () => true, has_access: () => true, check_access_rights: () => true,
    get_formview_action: (model, a) => { const key = Object.keys(X.actions).find((n) => X.actions[n].res_model === model && X.actions[n].target !== "new"); return key ? open(key, { res_id: [].concat(a[0])[0], views: X.actions[key].views.filter((v) => v[1] === "form") }) : outside(); },
    systray_get_activities: () => [],
    get_single_product_variant: (model, a) => { const t = table(model).get([].concat(a[0])[0]), id = t && refId("product.product", label(model, t)); return id ? { product_id: id, product_name: label(model, t), is_combo: false, has_optional_products: false } : {}; }, render_public_asset: () => "", autocomplete_by_field: () => [], autocomplete_by_name: () => [], autocomplete_by_vat: () => [],
    get_formview_id: () => false, get_empty_list_help: () => "",
};
function thread(params) { const id = params.thread_id, model = params.thread_model; return { id, model, hasReadAccess: true, hasWriteAccess: true, canPostOnReadonly: false, activities: [], attachments: [], areAttachmentsLoaded: true, isLoadingAttachments: false, followers: [], recipients: [], scheduledMessages: [], suggestedRecipients: [], followersCount: 0, recipientsCount: 0, mainAttachment: false }; }
function mail(url, p) {
    if (/init_messaging$/.test(url)) { return { current_partner: { id: 3, name: M.user || "Demo User" }, odoobot: { id: 2, name: "OdooBot" }, current_user_settings: { id: 1, volume_settings_ids: [["ADD", []]] }, channels: [], shortcodes: [], needaction_inbox_counter: 0, starred_counter: 0 }; }
    if (/messages$/.test(url)) { return V < 18 ? { count: 0, messages: [] } : { count: 0, data: {}, messages: [] }; }
    if (/thread\/data$/.test(url)) { return V < 18 ? { ...thread(p) } : { "mail.thread": [thread(p)], Thread: [thread(p)] }; }
    const found = (p?.fetch_params || []).filter((x) => Array.isArray(x) && x[0] === "mail.thread").map((x) => thread(x[1]));
    return found.length ? { "mail.thread": found } : {};
}
function answer(url, p = {}) {
    const given = /^(get_views?|load_views|fields_view_get|render.*|.*arch.*)$/i.test(p.method || "") ? undefined : M.answers?.[p.method && p.model ? `${p.model}.${p.method}` : url];
    if (given !== undefined) { return given; }
    url = url.replace(/^\w+:\/\/[^/]*/, "").split("?")[0];
    if (url.startsWith("/web/action/load")) { const key = Object.keys(X.actions).find((n) => [X.actions[n].id, X.actions[n].path].includes(p.action_id) || String(X.actions[n].id) === String(p.action_id) || M.actions[n].xmlid === p.action_id); return key ? open(key) : outside(); }
    if (/^\/web\/action\/(run|load_breadcrumbs)/.test(url)) { return url.endsWith("breadcrumbs") ? [] : false; }
    if (/^\/(mail|discuss|bus)\//.test(url)) { return mail(url, p); }
    if (url.includes("load_menus")) { return X.menus; }
    if (url === "/base_setup/data") { return { active_users: 1, pending_count: 0, pending_users: [], action_pending_users: { type: "ir.actions.act_window", name: "Users", res_model: "res.users", views: [[false, "list"]] } }; }   // the settings page asks for both
    if (url === "/base_setup/demo_active") { return false; }
    if (p.method && url.includes("/dataset/")) {
        if (url.includes("call_button")) { return METHODS[p.method] && !(M.buttons || []).some((b) => b.method === p.method) ? METHODS[p.method](p.model, p.args || [], p.kwargs || {}) && false : press(p.model, p.method, [].concat(p.args?.[0] || []), p.kwargs?.context); }
        if (METHODS[p.method]) { return METHODS[p.method](p.model, p.args || [], p.kwargs || {}); }
        if ((M.buttons || []).some((b) => b.model === p.model && b.method === p.method)) { return press(p.model, p.method, [].concat(p.args?.[0] || []), p.kwargs?.context); }
    }
    if (/^\/(html_editor|web_editor|iap|web_tour)\//.test(url)) { return []; }
    note(`UNANSWERED ${url} ${p.model || ""} ${p.method || ""}`.trim());
    return /search|read$|get_\w*s$/.test(p.method || "") ? [] : false;
}

// ---------------------------------------------------------------- the browser around Odoo
let pending = 0;
class FakeRequest extends EventTarget {
    upload = new EventTarget(); status = 0; response = ""; responseText = ""; readyState = 0;
    open(_method, url) { this.url = String(url); } setRequestHeader() {} getResponseHeader() { return null; } getAllResponseHeaders() { return ""; } abort() { this.gone = true; }
    send(body) { let request = {}; try { request = JSON.parse(body); } catch { /* a form upload */ } pending++;
        setTimeout(() => { pending--; if (this.gone) { return; }
            const reply = { jsonrpc: "2.0", id: request.id };
            try { reply.result = structuredClone(answer(this.url, request.params)); }
            catch (e) { if (!e.mock) { note(`BACKEND ${this.url} ${request.params?.method || ""}: ${e.message}`); }
                const message = e.mock || e.message; reply.error = { code: 200, message: "Odoo Server Error", data: { name: "odoo.exceptions.UserError", message, arguments: [message], context: {}, debug: "" } }; }
            Object.assign(this, { status: 200, readyState: 4, response: JSON.stringify(reply), responseText: JSON.stringify(reply) });
            const done = new Event("load"); this.dispatchEvent(done); this.onload?.(done); }, 40); }   // some widgets rely on a reply never being instant
}
window.XMLHttpRequest = FakeRequest;
const reply = (value) => new Response(JSON.stringify(value), { status: 200, headers: { "Content-Type": "application/json" } });
const LANG = { name: "English (US)", code: "en_US", date_format: "%m/%d/%Y", time_format: "%H:%M:%S", short_time_format: "%H:%M", decimal_point: ".", thousands_sep: ",", grouping: "[3,0]", direction: "ltr", week_start: 7 };
window.fetch = async (target) => { const url = String(target?.url || target); return url.includes("load_menus") ? reply(X.menus) : url.includes("translations") ? reply({ lang: "en_US", hash: "mock", lang_parameters: LANG, modules: {}, multi_lang: false }) : reply({}); };
class NoWorker extends EventTarget { port = this; postMessage() {} start() {} close() {} terminate() {} }
window.SharedWorker = window.Worker = NoWorker;
window.WebSocket = class extends EventTarget { send() {} close() {} };
const define = (host, name, value) => { try { Object.defineProperty(host, name, { value, configurable: true }); } catch { note(`cannot replace ${name}`); } };
const sw = Object.assign(new EventTarget(), { addEventListener() {}, register: async () => sw, ready: new Promise(() => {}), getRegistrations: async () => [], getRegistration: async () => undefined, active: null });
define(navigator, "serviceWorker", sw);
const memory = () => { const map = new Map(); return { getItem: (k) => map.has(k) ? map.get(k) : null, setItem: (k, v) => map.set(k, String(v)), removeItem: (k) => map.delete(k), clear: () => map.clear(), key: (i) => [...map.keys()][i] ?? null, get length() { return map.size; } }; };
define(window, "localStorage", memory()); define(window, "sessionStorage", memory());
for (const m of ["pushState", "replaceState"]) { const real = History.prototype[m]; History.prototype[m] = function (state, title) { try { return real.call(this, state, title); } catch { /* file:// */ } }; }
window.open = () => null;
define(navigator, "permissions", { query: async () => Object.assign(new EventTarget(), { state: "denied" }) });
window.Notification = class { static permission = "denied"; static requestPermission = async () => "denied"; };
Object.assign(S, { name: M.user || "Demo User", username: "demo", partner_display_name: M.user || "Demo User", partner_id: 3, db: "mock", "web.base.url": "", home_action_id: false, expiration_date: false, warning: false, browser_cache_secret: false, is_admin: false, is_system: false, tour_enabled: false,
    user_companies: { current_company: 1, allowed_companies: { 1: { id: 1, name: M.company || "Example Company", sequence: 1, child_ids: [], parent_id: false, currency_id: X.currency_id } }, disallowed_ancestor_companies: {} } });
S.user_context = { lang: "en_US", tz: "UTC", uid: UID, allowed_company_ids: [1] };
window.odoo = { csrf_token: "", debug: "", __session_info__: S, reloadMenus: async () => X.menus, loadMenusPromise: Promise.resolve(X.menus) };
addEventListener("unhandledrejection", (e) => e.reason?.data?.name === "odoo.exceptions.UserError" || note(`ERROR ${e.reason?.message || e.reason} ${e.reason?.cause?.message || ""}`.trim()));
addEventListener("error", (e) => { if (e.message) { note(`ERROR ${e.message} ${e.error?.cause?.message || ""}`.trim()); } });
reset();

// ---------------------------------------------------------------- driven by the page shell (shell.js)
let services; const ready = new Promise((resolve) => { window.MOCK_READY = (s) => { services = s; resolve(); }; });
const idle = async () => { let quiet = 0; for (let i = 0; i < 400 && quiet < 4; i++) { await new Promise((r) => setTimeout(r, 25)); quiet = pending ? 0 : quiet + 1; } };
window.MOCK_CLIENT = { log, ready, idle, opened: () => [...opened],
    async show(step) {
        await ready; reset(step.data); opened.clear();
        document.querySelectorAll(".o_notification_close").forEach((b) => b.click());
        await services.action.doAction({ type: "ir.actions.act_window_close", infos: { noReload: true } });   // a popup the last step left open: closed without this, Odoo opens no form any more, and says nothing
        services.dialog?.closeAll?.();
        const a = X.actions[step.action], options = { clearBreadcrumbs: true };
        const form = step.view === "form" || step.record || step.new, kind = form && a.views.some((v) => v[1] !== "form") ? a.views.find((v) => v[1] !== "form")[1] : form ? "form" : step.view || a.views[0][1];
        const rec = step.record && find(a.res_model, step.record);
        if (step.record && !rec) { note(`STEP "${step.title}": no ${a.res_model} "${step.record}"`); }
        await services.action.doAction(open(step.action, { context: step.context || {} }), { ...options, viewType: kind, ...(form && kind === "form" && rec ? { props: { resId: rec.id } } : {}) }); await idle();
        if (form && kind !== "form") { const ids = search(a.res_model, a.domain).rows.map((r) => r.id); await services.action.switchView("form", { resId: rec ? rec.id : false, resIds: ids }); await idle(); }
        if (form && !document.querySelector(".o_action_manager .o_form_view, .modal .o_form_view")) { note(`STEP "${step.title}": the form did not open, so nothing on it can be found. Look at its first screenshot, and at the lines with ERROR`); }
        const app = X.menus[a.app_id]; if (app) { services.menu.setCurrentMenu(app); await idle(); }
    } };
})();
