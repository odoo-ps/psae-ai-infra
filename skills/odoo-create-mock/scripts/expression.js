// The expressions of mock.json: a small safe subset of JavaScript, read and run here. Nothing is handed to eval or Function, so a
// mock.json from someone else can compute values and nothing more.
(() => {
"use strict";
const METHODS = {
    string: ["toUpperCase", "toLowerCase", "trim", "includes", "startsWith", "endsWith", "slice", "padStart", "padEnd", "split", "replace", "indexOf"],
    array: ["filter", "map", "find", "some", "every", "reduce", "includes", "join", "slice", "concat", "indexOf", "at"],
    number: ["toFixed", "toString"], math: ["round", "floor", "ceil", "min", "max", "abs"],
};
const MATH = Object.freeze(Object.create(null));
const kind = (o) => o === MATH ? "math" : Array.isArray(o) ? "array" : typeof o;
function member(o, name) {
    if (o === null || o === undefined) { throw new Error(`nothing to read "${String(name)}" from`); }
    name = String(name); const k = kind(o);
    if (METHODS[k]?.includes(name)) { const f = (k === "math" ? Math : o)[name]; return (...args) => f.apply(o, args); }
    if (k === "string" || k === "array") { return name === "length" || /^\d+$/.test(name) ? o[name] : undefined; }
    if (k !== "object" || o === MATH || name in Object.prototype) { return undefined; }
    return o[name];
}
const LEVELS = [["??"], ["||"], ["&&"], ["===", "!==", "==", "!="], ["<=", ">=", "<", ">"], ["+", "-"], ["*", "/", "%"]];
const DO = { "===": (a, b) => a === b, "!==": (a, b) => a !== b, "==": (a, b) => a == b, "!=": (a, b) => a != b, "<=": (a, b) => a <= b, ">=": (a, b) => a >= b,
    "<": (a, b) => a < b, ">": (a, b) => a > b, "+": (a, b) => a + b, "-": (a, b) => a - b, "*": (a, b) => a * b, "/": (a, b) => a / b, "%": (a, b) => a % b };
const WORDS = { true: true, false: false, null: null, undefined: undefined };

function reader(src) {   // every function returns (scope) => value
    let i = 0, depth = 0;
    const fail = (what = "not supported here") => { throw new Error(`${what}: "${src.slice(i, i + 20)}"`); };
    const match = (re) => { re.lastIndex = i; const m = re.exec(src); if (m) { i = re.lastIndex; } return m; };
    const space = () => match(/\s*/y);
    const eat = (s) => { space(); if (src.startsWith(s, i)) { i += s.length; return true; } return false; };
    const need = (s) => { if (!eat(s)) { fail(`expected "${s}"`); } };
    const items = (end) => { const all = []; if (eat(end)) { return all; } do { all.push(expr()); } while (eat(",")); need(end); return all; };
    function template(end) {   // text with ${...}, up to `end` or the end of the source
        const out = []; let from = i;
        while (i < src.length && src[i] !== end) { if (src.startsWith("${", i)) { out.push(src.slice(from, i)); i += 2; out.push(expr()); need("}"); from = i; } else { i++; } }
        out.push(src.slice(from, i)); if (end) { if (src[i] !== end) { fail("text not closed"); } i++; }
        return (s) => out.map((p) => typeof p === "string" ? p : String(p(s))).join("");
    }
    function expr() {
        if (++depth > 60) { fail("too deep"); }
        space(); const arrow = match(/(?:([A-Za-z_$][\w$]*)|\(\s*((?:[A-Za-z_$][\w$]*\s*,\s*)*(?:[A-Za-z_$][\w$]*)?)\s*\))\s*=>/y);
        let out;
        if (arrow) { const names = (arrow[1] || arrow[2] || "").split(",").map((n) => n.trim()).filter(Boolean), body = expr();
            out = (s) => (...args) => body({ __proto__: s, ...Object.fromEntries(names.map((n, k) => [n, args[k]])) }); }
        else { const test = level(0); if (eat("?")) { const yes = expr(); need(":"); const no = expr(); out = (s) => test(s) ? yes(s) : no(s); } else { out = test; } }
        depth--; return out;
    }
    function level(n) {
        if (n === LEVELS.length) { return unary(); }
        let left = level(n + 1);
        for (;;) {
            space(); const op = LEVELS[n].find((o) => src.startsWith(o, i)); if (!op) { return left; }
            i += op.length; const a = left, b = level(n + 1);
            left = op === "||" ? (s) => a(s) || b(s) : op === "&&" ? (s) => a(s) && b(s) : op === "??" ? (s) => a(s) ?? b(s) : (s) => DO[op](a(s), b(s));
        }
    }
    function unary() {
        if (++depth > 200) { fail("too deep"); }
        try { if (eat("!")) { const v = unary(); return (s) => !v(s); } if (eat("-")) { const v = unary(); return (s) => -v(s); } if (eat("+")) { const v = unary(); return (s) => +v(s); } return postfix(); } finally { depth--; }
    }
    function postfix() {
        let v = primary();
        for (;;) {
            space(); const o = v, dot = match(/(\?)?\.(?!\d)\s*([A-Za-z_$][\w$]*)/y);
            if (dot) { v = (s) => { const t = o(s); return dot[1] && (t === null || t === undefined) ? undefined : member(t, dot[2]); }; }
            else if (eat("[")) { const key = expr(); need("]"); v = (s) => member(o(s), key(s)); }
            else if (eat("(")) { const args = items(")"); v = (s) => { const f = o(s); if (typeof f !== "function") { throw new Error("this cannot be called"); } return f(...args.map((a) => a(s))); }; }
            else { return v; }
        }
    }
    function primary() {
        space(); let m;
        if ((m = match(/\d+(?:\.\d+)?|\.\d+/y))) { const n = Number(m[0]); return () => n; }
        if ((m = match(/"((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)'/y))) { const t = (m[1] ?? m[2]).replace(/\\(.)/g, (_, c) => ({ n: "\n", t: "\t" })[c] || c); return () => t; }
        if (eat("`")) { return template("`"); }
        if (eat("(")) { const v = expr(); need(")"); return v; }
        if (eat("[")) { const all = items("]"); return (s) => all.map((v) => v(s)); }
        if (eat("{")) { const all = []; if (!eat("}")) { do { space(); const k = match(/([A-Za-z_$][\w$]*)|"([^"\\]*)"|'([^'\\]*)'/y) || fail(); need(":"); all.push([k[1] ?? k[2] ?? k[3], expr()]); } while (eat(",")); need("}"); } return (s) => Object.fromEntries(all.map(([k, v]) => [k, v(s)])); }
        if ((m = match(/[A-Za-z_$][\w$]*/y))) { const name = m[0]; if (Object.hasOwn(WORDS, name)) { return () => WORDS[name]; } if (name === "Math") { return () => MATH; }
            return (s) => { if (name in s) { return s[name]; } throw new Error(`"${name}" is not known here`); }; }
        return fail();
    }
    return { whole() { const v = expr(); space(); if (i < src.length) { fail(); } return v; }, text: () => template(null) };
}
const cache = new Map(), read = (src, how) => { const key = how + src; if (!cache.has(key)) { cache.set(key, reader(String(src))[how]()); } return cache.get(key); };
const scope = (values) => Object.assign(Object.create(null), values);
globalThis.MOCK_EXPRESSION = { run: (code, values) => read(code, "whole")(scope(values)), fill: (text, values) => read(text, "text")(scope(values)) };
})();
