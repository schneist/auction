"use strict";
// Shared by both GUI pages: DOM helpers, API calls, money formatting, charts.
// Everything shown from files or the model is inserted as text, never as HTML.

const $ = (id) => document.getElementById(id);

async function api(method, path, body) {
  const opts = { method, headers: {} };
  if (method === "POST") {
    opts.headers["Content-Type"] = "application/json";
    opts.headers["X-Auction-Gui"] = "1";
    opts.body = JSON.stringify(body || {});
  }
  const r = await fetch(path, opts);
  const data = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
  return data;
}

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = String(text);
  if (cls) e.className = cls;
  return e;
}


// Copied from app.js (supplier page) so both pages format amounts and rules alike; to be merged
// when app.js moves onto common.js.
// Amounts are integers in minor units, sent as strings of digits (a JSON number above 2**53 loses
// digits) and computed with BigInt; only their notation follows the language
// (in German "1,000.00" would read as one euro).
function money(cents, a) {
  const [group, dec] = lang === "de" ? [".", ","] : [",", "."];
  const c = BigInt(typeof cents === "number" ? Math.round(cents) : cents);
  const neg = c < 0n, v = neg ? -c : c, d = 10n ** BigInt(a.minorUnits);
  const units = String(v / d).replace(/\B(?=(\d{3})+(?!\d))/g, group);
  const minor = a.minorUnits ? dec + String(v % d).padStart(a.minorUnits, "0") : "";
  return `${neg ? "-" : ""}${units}${minor} ${a.currency}`;
}

// ---- rules in German, from the same data explain's English sentences come from
const itemsText = (items) => items.map((i) => `${i.name} [${i.id}]`).join(" + ");
function unitText(items) {
  const u = new Set(items.map((i) => i.unit));
  return u.size === 1 ? [...u][0] : "Einheiten";
}
// "Auftragswert": what the buyer pays for these items in this award, base prices with the
// per-unit discounts and markups on them (explain: "spend on").
function conditionDe(c, a) {
  if (c.kind === "MinQuantity") return `mindestens ${c.atLeast} ${unitText(c.items)} von ${itemsText(c.items)}`;
  if (c.kind === "MinSpend") return `Auftragswert für ${itemsText(c.items)} mindestens ${money(c.atLeast, a)}`;
  return null;
}
function effectDe(e, a) {
  switch (e.kind) {
    case "TotalQuantityDiscount":
      return `${money(e.perUnit, a)} Nachlass auf JEDE Einheit von ${itemsText(e.items)} (Mengenrabatt auf alle Einheiten)`;
    case "IncrementalDiscount":
      return `${money(e.perUnit, a)} Nachlass auf jede Einheit von ${itemsText(e.items)} ÜBER ${e.above} (Staffelrabatt nur auf die Einheiten darüber)`;
    case "Markup": {
      const where = e.above === 0 ? "jede Einheit" : `jede Einheit über ${e.above}`;
      return `${money(e.perUnit, a)} MEHR für ${where} von ${itemsText(e.items)} (Aufschlag, gilt immer, wenn die Bedingung erfüllt ist)`;
    }
    case "LumpSumDiscount":
      return `${money(e.amount, a)} Nachlass auf die Gesamtsumme (Pauschalrabatt)`;
    case "LumpSumMarkup":
      return `${money(e.amount, a)} zusätzlich auf die Gesamtsumme (Pauschalaufschlag, gilt immer, wenn die Bedingung erfüllt ist)`;
    default:
      return null;
  }
}
function ruleText(r, a) {
  const en = `if ${r.if.join(" and ")}: ${r.then}`;  // explain's sentences, word for word
  if (lang !== "de") return en;
  const conds = r.conditions.map((c) => conditionDe(c, a)), eff = effectDe(r.effect, a);
  // a kind this page does not know is shown in explain's English rather than guessed
  return conds.includes(null) || eff === null ? en : `wenn ${conds.join(" und ")}: ${eff}`;
}


const SVG = "http://www.w3.org/2000/svg";
function svg(tag, attrs, text) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, String(v));
  if (text !== undefined) e.textContent = text;
  return e;
}

function chart(o, a, labels) {
  // total price (left axis) and price per unit (right axis) when only this item is awarded
  const W = 640, H = 240, L = 70, R = 70, Tp = 16, B = 32;
  const pts = o.curve.filter((p) => p.q > 0);
  const maxTotal = Math.max(...pts.map((p) => p.price), 1);
  const units = pts.map((p) => p.price / p.q);
  const maxUnit = Math.max(...units, 1);
  const x = (q) => L + (q / o.max) * (W - L - R);
  const yT = (v) => H - B - (v / maxTotal) * (H - B - Tp);
  const yU = (v) => H - B - (v / maxUnit) * (H - B - Tp);
  const box = el("div", null, "chart");
  box.appendChild(el("h4", `${o.name} [${o.item}]`));
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${o.name}: price by quantity` });
  s.appendChild(svg("line", { x1: L, y1: H - B, x2: W - R, y2: H - B, class: "axis" }));
  s.appendChild(svg("line", { x1: L, y1: Tp, x2: L, y2: H - B, class: "axis" }));
  s.appendChild(svg("line", { x1: W - R, y1: Tp, x2: W - R, y2: H - B, class: "axis" }));
  s.appendChild(svg("polyline", { class: "total", points: pts.map((p) => `${x(p.q)},${yT(p.price)}`).join(" ") }));
  s.appendChild(svg("polyline", { class: "unit", points: pts.map((p, i) => `${x(p.q)},${yU(units[i])}`).join(" ") }));
  s.appendChild(svg("text", { x: L - 6, y: Tp + 4, "text-anchor": "end" }, money(maxTotal, a).split(" ")[0]));
  s.appendChild(svg("text", { x: L - 6, y: H - B, "text-anchor": "end" }, "0"));
  s.appendChild(svg("text", { x: W - R + 6, y: Tp + 4 }, money(Math.round(maxUnit), a).split(" ")[0]));
  s.appendChild(svg("text", { x: L, y: H - 10 }, "1"));
  s.appendChild(svg("text", { x: W - R, y: H - 10, "text-anchor": "end" }, `${o.max} ${o.unit}`));
  box.appendChild(s);
  const legend = el("div", null, "legend");
  legend.appendChild(el("span", `${labels.total} (${a.currency})`, "t"));
  legend.appendChild(el("span", `${labels.unit} (${a.currency})`, "u"));
  box.appendChild(legend);
  return box;
}


async function poll(job) {
  for (;;) {
    await new Promise((r) => setTimeout(r, 1500));
    const j = await api("GET", `/api/job/${job}`);
    if (j.state === "running") continue;
    if (j.state === "failed") throw new Error(j.error + (j.log ? "\n" + j.log : ""));
    return j;
  }
}

function bars(rows, labels) {
  // horizontal bars: rows = [{label, value, text, max?}]; a row with max is drawn relative to its own
  // max (e.g. awarded of demand), the others relative to the largest value
  const box = el("div", null, "bars");
  const largest = Math.max(1, ...rows.map((r) => r.value));
  for (const r of rows) {
    const row = el("div", null, "bar-row");
    row.appendChild(el("span", r.label, "bar-label"));
    const track = el("span", null, "bar-track");
    const fill = el("span", null, "bar-fill" + (r.warn ? " warn" : ""));
    const top = r.max || largest;
    fill.style.width = `${Math.max(0, Math.min(100, (r.value / top) * 100))}%`;
    track.appendChild(fill);
    row.appendChild(track);
    row.appendChild(el("span", r.text, "bar-text"));
    box.appendChild(row);
  }
  return box;
}
