"use strict";
// Supplier GUI. Everything shown from files or the model is inserted as text, never as HTML.

const T = {
  en: {
    title: "Your bid", s1: "Auction", s2: "Your offer in your own words", s3: "Translate", s4: "Check", s5: "Sign and export",
    lead: "Write your offer in your own words. A language model running on this machine with your key turns it into a bid; a program checks it; you read it back and sign exactly that bid. Nothing leaves this machine until you export it.",
    addAuction: "Add an announcement", add: "Add", item: "Item", demand: "Demand", bidderId: "Your bidder id",
    save: "Save", planHelp: "The translation runs as a checked procedure. Read what it may do, then approve it once.",
    showPlan: "Show the procedure", approve: "I approve this procedure, hash", translate: "Translate my offer",
    running: "Translating … this takes a few seconds.", questionsHelp: "The translation needs answers first. Answer them in your offer (step 2) and translate again.",
    prices: "Base prices", unitPrice: "Price per unit", max: "At most", rules: "Rules", chart: "What you receive, by quantity",
    examples: "Examples", quantities: "Quantities", receive: "You receive", applied: "Rules applied",
    hashIs: "Hash of this bid:", typeHash: "To sign exactly this bid, type the first 8 characters after sha256:",
    sign: "Sign this bid", signed: "Signed:", export: "Download bid.json and confirm.txt",
    restart: "Start a new bid for this auction", noRules: "No rules: the base prices apply to every quantity.",
    none: "none", saved: "Saved.", totalLegend: "total", unitLegend: "per unit", exclusive: "At most one of these applies:",
    announcementPh: "Paste the auction.json you received from the buyer", requestPh: "e.g. Munich to Vienna 950 euros per load, up to 20 loads a week. From 10 loads, every load is 50 euros cheaper.",
    noAuction: "No auction yet: add the announcement you received.", confirmRestart: "Move the current result into the history and start again?",
    invalid: "The translation left an invalid bid:",
  },
  de: {
    title: "Ihr Gebot", s1: "Ausschreibung", s2: "Ihr Angebot in eigenen Worten", s3: "Übersetzen", s4: "Prüfen", s5: "Unterschreiben und exportieren",
    lead: "Schreiben Sie Ihr Angebot in eigenen Worten. Ein Sprachmodell auf diesem Rechner, mit Ihrem Schlüssel, macht daraus ein Gebot; ein Programm prüft es; Sie lesen es zurück und unterschreiben genau dieses Gebot. Nichts verlässt diesen Rechner, bevor Sie es exportieren.",
    addAuction: "Ausschreibung hinzufügen", add: "Hinzufügen", item: "Position", demand: "Bedarf", bidderId: "Ihre Bieter-Kennung",
    save: "Speichern", planHelp: "Die Übersetzung läuft als geprüftes Verfahren. Lesen Sie, was es darf, und geben Sie es einmal frei.",
    showPlan: "Verfahren anzeigen", approve: "Ich gebe dieses Verfahren frei, Hash", translate: "Angebot übersetzen",
    running: "Übersetze … das dauert einige Sekunden.", questionsHelp: "Die Übersetzung braucht zuerst Antworten. Beantworten Sie sie in Ihrem Angebot (Schritt 2) und übersetzen Sie erneut.",
    prices: "Grundpreise", unitPrice: "Preis je Einheit", max: "Höchstens", rules: "Regeln", chart: "Was Sie erhalten, nach Menge",
    examples: "Beispiele", quantities: "Mengen", receive: "Sie erhalten", applied: "Angewandte Regeln",
    hashIs: "Hash dieses Gebots:", typeHash: "Um genau dieses Gebot zu unterschreiben, tippen Sie die ersten 8 Zeichen nach sha256:",
    sign: "Gebot unterschreiben", signed: "Unterschrieben:", export: "bid.json und confirm.txt herunterladen",
    restart: "Neues Gebot für diese Ausschreibung", noRules: "Keine Regeln: Die Grundpreise gelten für jede Menge.",
    none: "keine", saved: "Gespeichert.", totalLegend: "gesamt", unitLegend: "je Einheit", exclusive: "Höchstens eine davon gilt:",
    announcementPh: "auction.json einfügen, die Sie vom Einkauf erhalten haben", requestPh: "z. B. München–Wien 950 Euro je Ladung, bis zu 20 Ladungen pro Woche. Ab 10 Ladungen ist jede Ladung 50 Euro günstiger.",
    noAuction: "Noch keine Ausschreibung: Fügen Sie die erhaltene Ausschreibung hinzu.", confirmRestart: "Aktuelles Ergebnis in die Historie verschieben und neu beginnen?",
    invalid: "Die Übersetzung hat ein ungültiges Gebot hinterlassen:",
  },
};

let lang = "en";
try { lang = localStorage.getItem("lang") || (navigator.language.startsWith("de") ? "de" : "en"); } catch (e) { /* storage unavailable */ }
let current = null;      // state of the selected auction
let planHash = null;     // hash shown for the procedure

const $ = (id) => document.getElementById(id);
const t = (k) => (T[lang] && T[lang][k]) || T.en[k] || k;

function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-t]").forEach((el) => { el.textContent = t(el.dataset.t); });
  document.querySelectorAll("[data-tp]").forEach((el) => { el.placeholder = t(el.dataset.tp); });
  if (current) render(current);
}

function showError(msg) {
  const e = $("error");
  e.textContent = msg || "";
  e.hidden = !msg;
  if (msg) e.scrollIntoView({ behavior: "smooth", block: "center" });
}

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

function money(cents, a) {
  const neg = cents < 0, v = Math.abs(cents), d = 10 ** a.minorUnits;
  const units = Math.floor(v / d).toLocaleString("en-US");
  const minor = a.minorUnits ? "." + String(v % d).padStart(a.minorUnits, "0") : "";
  return `${neg ? "-" : ""}${units}${minor} ${a.currency}`;
}

async function loadAuctions(select) {
  const list = await api("GET", "/api/auctions");
  const s = $("auction-select");
  s.replaceChildren();
  for (const a of list) {
    const o = el("option", `${a.id} (${a.status})`);
    o.value = a.id;
    s.appendChild(o);
  }
  if (!list.length) {
    current = null;
    $("items").querySelector("tbody").replaceChildren();
    showError(t("noAuction"));
    return;
  }
  s.value = select && list.some((a) => a.id === select) ? select : list[0].id;
  await loadState();
}

async function loadState() {
  const id = $("auction-select").value;
  if (!id) return;
  current = await api("GET", `/api/auction/${encodeURIComponent(id)}`);
  render(current);
}

function refreshStatus() {
  const o = [...$("auction-select").options].find((x) => current && x.value === current.auction.id);
  if (o) o.textContent = `${current.auction.id} (${current.status})`;
}

function render(s) {
  const a = s.auction;
  const tb = $("items").querySelector("tbody");
  tb.replaceChildren();
  for (const it of a.items) {
    const tr = el("tr");
    tr.appendChild(el("td", `${it.name} [${it.id}]`));
    tr.appendChild(el("td", `${it.quantity} ${it.unit}`, "num"));
    tb.appendChild(tr);
  }
  if (document.activeElement !== $("request")) $("request").value = s.request || "";
  if (document.activeElement !== $("bidder") && s.bidder) $("bidder").value = s.bidder;
  const locked = s.status === "confirmed";
  $("request").disabled = locked;
  $("save-request").disabled = locked;
  $("show-plan").disabled = locked || !s.request;

  const hasResult = ["questions", "bid", "confirmed", "invalid"].includes(s.status);
  $("s-result").hidden = !hasResult;
  $("questions").hidden = s.status !== "questions";
  $("invalid").hidden = s.status !== "invalid";
  $("bid").hidden = !s.bid;
  if (s.status === "questions") $("questions-text").textContent = s.questions;
  if (s.status === "invalid") $("invalid-text").textContent = t("invalid") + "\n" + s.invalid.join("\n");
  if (s.bid) renderBid(s.bid, a);

  $("s-confirm").hidden = !(s.status === "bid" || s.status === "confirmed" || hasResult);
  $("to-confirm").hidden = s.status !== "bid";
  $("confirmed").hidden = s.status !== "confirmed";
  if (s.bid) $("bid-hash").textContent = s.bid.hash;
  refreshStatus();
  if (s.status === "confirmed") {
    $("confirmed-hash").textContent = s.confirmed;
    $("export").href = `/api/auction/${encodeURIComponent(a.id)}/export`;
  }
  checkPrefix();
}

function renderBid(b, a) {
  const tb = $("offers").querySelector("tbody");
  tb.replaceChildren();
  for (const o of b.offers) {
    const tr = el("tr");
    tr.appendChild(el("td", `${o.name} [${o.item}]`));
    tr.appendChild(el("td", `${o.priceText} / ${o.unit}`, "num"));
    tr.appendChild(el("td", `${o.max} ${o.unit}`, "num"));
    tb.appendChild(tr);
  }
  const ul = $("rules");
  ul.replaceChildren();
  if (!b.rules.length) ul.appendChild(el("li", t("noRules")));
  for (const r of b.rules) {
    const li = el("li", null, r.markup ? "markup" : "");
    li.appendChild(el("strong", r.id + ": "));
    li.appendChild(document.createTextNode(`if ${r.if.join(" and ")}: ${r.then}`));
    ul.appendChild(li);
  }
  for (const g of b.exclusive) ul.appendChild(el("li", `${t("exclusive")} ${g.join(", ")}`));

  const charts = $("charts");
  charts.replaceChildren();
  for (const o of b.offers) charts.appendChild(chart(o, a));

  const ex = $("examples").querySelector("tbody");
  ex.replaceChildren();
  for (const e of b.examples) {
    const tr = el("tr");
    tr.appendChild(el("td", Object.entries(e.quantities).map(([i, q]) => `${q} ${i}`).join(", ")));
    tr.appendChild(el("td", e.priceText, "num"));
    tr.appendChild(el("td", e.rules.length ? e.rules.join(", ") : t("none")));
    ex.appendChild(tr);
  }
}

const SVG = "http://www.w3.org/2000/svg";
function svg(tag, attrs, text) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, String(v));
  if (text !== undefined) e.textContent = text;
  return e;
}

function chart(o, a) {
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
  legend.appendChild(el("span", `${t("totalLegend")} (${a.currency})`, "t"));
  legend.appendChild(el("span", `${t("unitLegend")} (${a.currency})`, "u"));
  box.appendChild(legend);
  return box;
}

function checkPrefix() {
  const h = current && current.bid ? current.bid.hash.replace("sha256:", "").slice(0, 8) : null;
  $("confirm").disabled = !h || $("hash-prefix").value.trim() !== h;
}

async function guard(fn) {
  showError("");
  try { await fn(); } catch (e) { showError(e.message); }
}

function wire() {
  $("lang-en").addEventListener("click", () => { lang = "en"; try { localStorage.setItem("lang", lang); } catch (e) {} applyLang(); });
  $("lang-de").addEventListener("click", () => { lang = "de"; try { localStorage.setItem("lang", lang); } catch (e) {} applyLang(); });
  $("auction-select").addEventListener("change", () => guard(loadState));
  $("create-auction").addEventListener("click", () => guard(async () => {
    const r = await api("POST", "/api/auctions", { announcement: $("announcement").value });
    $("announcement").value = "";
    await loadAuctions(r.id);
  }));
  $("save-request").addEventListener("click", () => guard(async () => {
    current = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/request`,
      { request: $("request").value, bidder: $("bidder").value.trim() });
    render(current);
  }));
  $("show-plan").addEventListener("click", () => guard(async () => {
    $("plan").hidden = true;
    const p = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/plan`, { bidder: $("bidder").value.trim() });
    planHash = p.hash;
    $("plan-text").textContent = p.explain;
    $("plan-hash").textContent = p.hash;
    $("approve").checked = false;
    $("translate").disabled = true;
    $("plan").hidden = false;
  }));
  $("approve").addEventListener("change", () => { $("translate").disabled = !$("approve").checked; });
  $("translate").addEventListener("click", () => guard(async () => {
    $("translate").disabled = true;
    $("running").hidden = false;
    try {
      const { job } = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/translate`,
        { bidder: $("bidder").value.trim(), approvedHash: planHash });
      for (;;) {
        await new Promise((r) => setTimeout(r, 1500));
        const j = await api("GET", `/api/job/${job}`);
        if (j.state === "running") continue;
        if (j.state === "failed") throw new Error(j.error + (j.log ? "\n" + j.log : ""));
        break;
      }
      await loadState();
      $("s-result").scrollIntoView({ behavior: "smooth" });
    } finally {
      $("running").hidden = true;
      $("translate").disabled = !$("approve").checked;
    }
  }));
  $("hash-prefix").addEventListener("input", checkPrefix);
  $("confirm").addEventListener("click", () => guard(async () => {
    current = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/confirm`, { hash: current.bid.hash });
    $("hash-prefix").value = "";
    render(current);
  }));
  $("restart").addEventListener("click", () => guard(async () => {
    if (!window.confirm(t("confirmRestart"))) return;
    current = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/restart`, {});
    $("plan").hidden = true;
    render(current);
  }));
}

wire();
applyLang();
guard(() => loadAuctions());
