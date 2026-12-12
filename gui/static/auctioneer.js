"use strict";
// Auctioneer GUI (G2). Helpers ($, el, api, money, chart, bars, poll) come from common.js.

const T = {
  en: {
    title: "Auction", s1: "Announcement", s2: "Bids", s3: "Run the round", s4: "Award",
    lead: "Announce what you need, collect the suppliers' signed bids, run the round and read the award. The award is computed by an open-source solver and checked independently; no language model sees any bid here.",
    new: "New announcement", id: "Id", aTitle: "Title", currency: "Currency", minor: "Decimal places",
    maxRules: "Rules per bid, at most", maxConditions: "Conditions per rule, at most", itemId: "Item id", name: "Name",
    unit: "Unit", demand: "Demand", addItem: "Add item", save: "Save announcement", download: "Download for suppliers",
    locked: "Bids have arrived: the announcement can no longer change.", importHelp: "Add a supplier's bid (the zip their GUI exported):",
    bidder: "Supplier", status: "Status", hash: "Hash", accepted: "accepted", rejected: "rejected", show: "show", remove: "remove",
    roundHelp: "The round runs as a checked procedure without any language model: close, solve, check, report. Read it and approve it once.",
    showPlan: "Show the procedure", approve: "I approve this procedure, hash", run: "Run the round", running: "Solving …",
    stale: "The bids in the inbox differ from the bids of this round.", winners: "Winners", quantities: "Quantities",
    rulesApplied: "Rules applied", payment: "Payment", spend: "Spend by supplier", coverage: "Demand covered",
    report: "Download report", awardFile: "Download award.json", publishTitle: "Publish", publish: "Publish results",
    publishHelp: "Writes what may be public into the repository: the announcement, the award, and the hashes of all bids considered. Bids that did not win appear only as their hash. Commit and push it to update the results page.",
    publishedAt: "Published to", commitHint: "commit and push it to update the results page.",
    s5: "Scenarios and price feedback", scenarioHelp: "What would the award cost under other rules? A scenario adds side constraints and is solved next to the official award, which does not change.",
    maxWinners: "At most this many winners (empty: any)", exclude: "Exclude", minQty: "Min. quantity", maxQty: "Max. quantity", maxSpend: "Max. spend",
    scRun: "Solve this scenario", scWhat: "Scenario", scDiff: "vs. award", askTitle: "Price feedback",
    askHelp: "What lump-sum discount would a supplier have needed to win the quantities it wants?", askRun: "Compute",
    noLimits: "no limits", excluded: "excluded", atMostWinners: "at most {n} winners", spendMax: "spend at most", qtyRange: "quantity",
    scInfeasible: "no award possible", askNeeded: "{b} would have needed a lump-sum discount of {ask} to win {want}. Its bid asks {pay} for that; the total would be {with} instead of {base}.",
    askZero: "{b} already wins exactly {want} in the award: no discount needed.", askImpossible: "No award is possible with {b} winning exactly {want}.",
    badAmount: "amounts: digits with at most {n} decimal places, e.g. 20000 or 20000,50", none: "none", optimal: "optimal", infeasible: "infeasible: the bids cannot cover the demand",
    timeLimit: "best award within the time budget, not proven optimal", gapAt: "at most {g} % above the optimum (at least {b})",
    checkedOk: "checked independently: ok", checkedBad: "independent check FAILED", total: "Total", solver: "Solver", round: "Round",
    noAuction: "No announcement yet: create one.", removeItem: "remove", confirmRemove: "Move this bid out of the inbox?",
    sealedTitle: "Sealed submission (optional)", commitHelp: "Receive a commitment (commit.json):",
    sealedHelp: "Before the deadline suppliers send only a commitment (commit.json); each gets a receipt with its place in the log. Close the deadline, then add the bids they reveal. Between equally cheap awards the earliest commitment wins.",
    commitment: "Commitment", receipt: "Receipt", sealLog: "Close the deadline", downloadReceipt: "download receipt.json",
    confirmSeal: "Close the deadline? No commitment can be received afterwards.",
    openLog: "{n} commitments received; the deadline is open. Bids can be added once it is closed.",
    closedLog: "Deadline closed with {n} commitments; log head {head}. Add the bids the suppliers reveal.",
    clearMode: "This auction collects bids in the clear.", place: "place", ties: "Ties: earliest submission, order",
    badCommit: "This file is not a commitment (JSON expected).",
    noBids: "No bids yet.", of: "of", noRules: "No rules: base prices only.", totalLegend: "total", unitLegend: "per unit",
  },
  de: {
    title: "Ausschreibung", s1: "Ausschreibung", s2: "Gebote", s3: "Runde durchführen", s4: "Zuschlag",
    lead: "Bedarf ausschreiben, die unterschriebenen Gebote der Lieferanten sammeln, die Runde durchführen und den Zuschlag lesen. Der Zuschlag wird von einem Open-Source-Solver berechnet und unabhängig geprüft; kein Sprachmodell sieht hier ein Gebot.",
    new: "Neue Ausschreibung", id: "Kennung", aTitle: "Titel", currency: "Währung", minor: "Nachkommastellen",
    maxRules: "Regeln je Gebot, höchstens", maxConditions: "Bedingungen je Regel, höchstens", itemId: "Positions-Kennung", name: "Bezeichnung",
    unit: "Einheit", demand: "Bedarf", addItem: "Position hinzufügen", save: "Ausschreibung speichern", download: "Für Lieferanten herunterladen",
    locked: "Es sind Gebote eingegangen: Die Ausschreibung kann nicht mehr geändert werden.", importHelp: "Gebot eines Lieferanten hinzufügen (die Zip-Datei aus seiner Oberfläche):",
    bidder: "Lieferant", status: "Status", hash: "Hash", accepted: "angenommen", rejected: "abgelehnt", show: "anzeigen", remove: "entfernen",
    roundHelp: "Die Runde läuft als geprüftes Verfahren ohne Sprachmodell: schließen, lösen, prüfen, berichten. Lesen Sie es und geben Sie es einmal frei.",
    showPlan: "Verfahren anzeigen", approve: "Ich gebe dieses Verfahren frei, Hash", run: "Runde durchführen", running: "Löse …",
    stale: "Die Gebote im Eingang weichen von den Geboten dieser Runde ab.", winners: "Zuschlag", quantities: "Mengen",
    rulesApplied: "Angewandte Regeln", payment: "Zahlung", spend: "Ausgaben je Lieferant", coverage: "Gedeckter Bedarf",
    report: "Bericht herunterladen", awardFile: "award.json herunterladen", publishTitle: "Veröffentlichen", publish: "Ergebnis veröffentlichen",
    publishHelp: "Schreibt, was öffentlich sein darf, ins Repository: die Ausschreibung, den Zuschlag und die Hashes aller berücksichtigten Gebote. Gebote, die nicht gewonnen haben, erscheinen nur als Hash. Committen und pushen Sie es, um die Ergebnisseite zu aktualisieren.",
    publishedAt: "Veröffentlicht nach", commitHint: "committen und pushen Sie es, um die Ergebnisseite zu aktualisieren.",
    s5: "Szenarien und Preis-Feedback", scenarioHelp: "Was würde der Zuschlag unter anderen Regeln kosten? Ein Szenario fügt Nebenbedingungen hinzu und wird neben dem offiziellen Zuschlag gelöst; dieser ändert sich nicht.",
    maxWinners: "Höchstens so viele Gewinner (leer: beliebig)", exclude: "Ausschließen", minQty: "Mindestmenge", maxQty: "Höchstmenge", maxSpend: "Höchstens Ausgaben",
    scRun: "Szenario lösen", scWhat: "Szenario", scDiff: "ggü. Zuschlag", askTitle: "Preis-Feedback",
    askHelp: "Welchen Pauschalrabatt hätte ein Lieferant gebraucht, um die gewünschten Mengen zu gewinnen?", askRun: "Berechnen",
    noLimits: "keine Einschränkung", excluded: "ausgeschlossen", atMostWinners: "höchstens {n} Gewinner", spendMax: "Ausgaben höchstens", qtyRange: "Menge",
    scInfeasible: "kein Zuschlag möglich", askNeeded: "{b} hätte einen Pauschalrabatt von {ask} gebraucht, um {want} zu gewinnen. Sein Gebot verlangt dafür {pay}; die Summe wäre {with} statt {base}.",
    askZero: "{b} gewinnt im Zuschlag bereits genau {want}: kein Rabatt nötig.", askImpossible: "Mit {b} als Gewinner von genau {want} ist kein Zuschlag möglich.",
    badAmount: "Beträge: Ziffern mit höchstens {n} Nachkommastellen, z. B. 20000 oder 20000,50", none: "keine", optimal: "optimal", infeasible: "unlösbar: Die Gebote decken den Bedarf nicht",
    timeLimit: "bester Zuschlag im Zeitbudget, nicht als optimal bewiesen", gapAt: "höchstens {g} % über dem Optimum (mindestens {b})",
    checkedOk: "unabhängig geprüft: in Ordnung", checkedBad: "unabhängige Prüfung FEHLGESCHLAGEN", total: "Summe", solver: "Solver", round: "Runde",
    noAuction: "Noch keine Ausschreibung: Legen Sie eine an.", removeItem: "entfernen", confirmRemove: "Dieses Gebot aus dem Eingang nehmen?",
    sealedTitle: "Verdeckte Abgabe (optional)", commitHelp: "Commitment annehmen (commit.json):",
    sealedHelp: "Vor der Frist senden Lieferanten nur ein Commitment (commit.json); jeder erhält eine Quittung mit seinem Platz im Buch. Schließen Sie die Frist, dann fügen Sie die aufgedeckten Gebote hinzu. Unter gleich billigen Zuschlägen gewinnt das früheste Commitment.",
    commitment: "Commitment", receipt: "Quittung", sealLog: "Frist schließen", downloadReceipt: "receipt.json herunterladen",
    confirmSeal: "Frist schließen? Danach kann kein Commitment mehr angenommen werden.",
    openLog: "{n} Commitments erhalten; die Frist läuft. Gebote können erst nach dem Schließen hinzugefügt werden.",
    closedLog: "Frist geschlossen mit {n} Commitments; Kopf des Buchs {head}. Fügen Sie die aufgedeckten Gebote hinzu.",
    clearMode: "Diese Ausschreibung sammelt Gebote offen.", place: "Platz", ties: "Gleichstand: früheste Abgabe, Reihenfolge",
    badCommit: "Diese Datei ist kein Commitment (JSON erwartet).",
    noBids: "Noch keine Gebote.", of: "von", noRules: "Keine Regeln: nur Grundpreise.", totalLegend: "gesamt", unitLegend: "je Einheit",
  },
};

let lang = "en";
try { lang = localStorage.getItem("lang") || (navigator.language.startsWith("de") ? "de" : "en"); } catch (e) { /* storage unavailable */ }
let current = null;
let planHash = null;
const t = (k) => (T[lang] && T[lang][k]) || T.en[k] || k;

function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-t]").forEach((x) => { x.textContent = t(x.dataset.t); });
  if (current) render(current);
}

function showError(msg) {
  const e = $("error");
  e.textContent = msg || "";
  e.hidden = !msg;
  if (msg) e.scrollIntoView({ behavior: "smooth", block: "center" });
}

async function guard(fn) {
  showError("");
  try { await fn(); } catch (e) { showError(e.message); }
}

// ---------------------------------------------------------------- announcement editor

function itemRow(it) {
  const tr = el("tr");
  for (const [key, type] of [["id", "text"], ["name", "text"], ["unit", "text"], ["quantity", "number"]]) {
    const td = el("td");
    const inp = el("input");
    inp.type = type;
    inp.dataset.key = key;
    if (type === "number") inp.min = "1";
    inp.value = it[key] === undefined ? "" : it[key];
    inp.addEventListener("input", validateSoon);
    td.appendChild(inp);
    tr.appendChild(td);
  }
  const td = el("td");
  const b = el("button", t("removeItem"), "link");
  b.type = "button";
  b.addEventListener("click", () => { tr.remove(); validateSoon(); });
  td.appendChild(b);
  tr.appendChild(td);
  return tr;
}

function fillEditor(a) {
  $("a-id").value = a.id || "";
  $("a-title").value = a.title || "";
  $("a-currency").value = a.currency || "EUR";
  $("a-minor").value = a.minorUnits === undefined ? 2 : a.minorUnits;
  $("a-max-rules").value = a.rules ? a.rules.maxRules : 8;
  $("a-max-conditions").value = a.rules ? a.rules.maxConditions : 3;
  const tb = $("a-items").querySelector("tbody");
  tb.replaceChildren();
  for (const it of a.items || [{}]) tb.appendChild(itemRow(it));
}

function readEditor() {
  const num = (v) => (v === "" ? v : Number(v));
  return {
    id: $("a-id").value.trim(), title: $("a-title").value.trim(), currency: $("a-currency").value.trim(),
    minorUnits: num($("a-minor").value),
    items: [...$("a-items").querySelectorAll("tbody tr")].map((tr) => {
      const v = (k) => tr.querySelector(`[data-key="${k}"]`).value.trim();
      return { id: v("id"), name: v("name"), unit: v("unit"), quantity: num(v("quantity")) };
    }),
    rules: { maxRules: num($("a-max-rules").value), maxConditions: num($("a-max-conditions").value) },
  };
}

function setEditorLocked(locked) {
  document.querySelectorAll("#editor input, #editor button").forEach((x) => { x.disabled = locked; });
  $("locked").hidden = !locked;
}

let validateTimer = null;
function validateSoon() {
  clearTimeout(validateTimer);
  validateTimer = setTimeout(() => guard(async () => {
    const r = await api("POST", "/api/announcement/validate", { announcement: readEditor() });
    const ul = $("a-issues");
    ul.replaceChildren(...r.issues.map((i) => el("li", i)));
    $("save-announcement").disabled = !r.ok || !$("locked").hidden;
  }), 300);
}

// ---------------------------------------------------------------- state

async function loadList(select) {
  const list = await api("GET", "/api/auctions");
  const s = $("auction-select");
  s.replaceChildren();
  for (const a of list) {
    const o = el("option", `${a.id} · ${a.bids} ${t("s2").toLowerCase()}${a.solved ? " · " + t("s4").toLowerCase() : ""}`);
    o.value = a.id;
    s.appendChild(o);
  }
  if (!list.length) {
    current = null;
    newAuction();
    return;
  }
  s.value = select && list.some((a) => a.id === select) ? select : list[0].id;
  await loadState();
}

function newAuction() {
  current = null;
  fillEditor({ items: [{}] });
  setEditorLocked(false);
  $("download-announcement").hidden = true;
  for (const id of ["s-inbox", "s-round", "s-award"]) $(id).hidden = true;
  validateSoon();
}

async function loadState() {
  const id = $("auction-select").value;
  if (!id) return;
  current = await api("GET", `/api/auction/${encodeURIComponent(id)}`);
  render(current);
}

function render(s) {
  const opt = [...$("auction-select").options].find((o) => o.value === s.auction.id);
  if (opt) opt.textContent = `${s.auction.id} · ${s.bids.length} ${t("s2").toLowerCase()}${s.round ? " · " + t("s4").toLowerCase() : ""}`;
  fillEditor(s.auction);
  const locked = s.bids.length > 0 || !!s.round || !!s.commitments;
  setEditorLocked(locked);
  $("save-announcement").disabled = locked;
  $("download-announcement").hidden = false;
  $("download-announcement").href = `/api/auction/${encodeURIComponent(s.auction.id)}/download/announcement`;
  $("a-issues").replaceChildren();

  $("s-inbox").hidden = false;
  const c = s.commitments;
  const clear = !c && s.bids.length > 0;
  $("commit").disabled = !!s.round || clear || (c && c.sealed);
  $("import").disabled = !!s.round || (c && !c.sealed);
  $("commitments").hidden = !c;
  $("seal-log").hidden = !c || c.sealed || !!s.round;
  $("sealed-note").hidden = !c && !clear;
  $("sealed-note").textContent = c ? fill(t(c.sealed ? "closedLog" : "openLog"), { n: c.count, head: c.head.slice(0, 15) + "…" }) : t("clearMode");
  const ctb = $("commitments").querySelector("tbody");
  ctb.replaceChildren();
  for (const e of (c ? c.entries : [])) {
    const tr = el("tr");
    tr.appendChild(el("td", e.n, "num"));
    tr.appendChild(el("td", e.commitment.slice(0, 23) + "…"));
    const td = el("td");
    const a = el("a", t("downloadReceipt"));
    a.href = `/api/auction/${encodeURIComponent(s.auction.id)}/download/receipt-${e.n}`;
    td.appendChild(a);
    tr.appendChild(td);
    ctb.appendChild(tr);
  }
  const tb = $("bids").querySelector("tbody");
  tb.replaceChildren();
  if (!s.bids.length) {
    const tr = el("tr");
    const td = el("td", t("noBids"));
    td.colSpan = 4;
    tr.appendChild(td);
    tb.appendChild(tr);
  }
  for (const b of s.bids) {
    const tr = el("tr");
    tr.appendChild(el("td", b.bidder));
    tr.appendChild(el("td", b.status === "accepted" ? t("accepted") + (b.position ? ` · ${t("place")} ${b.position}` : "")
      : `${t("rejected")}: ${b.reason}`, b.status === "accepted" ? "ok" : "bad"));
    tr.appendChild(el("td", b.hash ? b.hash.slice(0, 15) + "…" : ""));
    const td = el("td");
    if (b.view) {
      const show = el("button", t("show"), "link");
      show.type = "button";
      show.addEventListener("click", () => showBid(b));
      td.appendChild(show);
      td.appendChild(document.createTextNode(" "));
    }
    if (!s.round) {
      const rm = el("button", t("remove"), "link");
      rm.type = "button";
      rm.addEventListener("click", () => guard(async () => {
        if (!window.confirm(t("confirmRemove"))) return;
        current = await api("POST", `/api/auction/${encodeURIComponent(s.auction.id)}/remove`, { bidder: b.bidder });
        render(current);
      }));
      td.appendChild(rm);
    }
    tr.appendChild(td);
    tb.appendChild(tr);
  }
  $("bid-detail").hidden = true;

  const accepted = s.bids.filter((b) => b.status === "accepted").length;
  $("s-round").hidden = !!s.round || accepted === 0;
  $("s-award").hidden = !s.round;
  if (s.round) renderAward(s.round, s.auction);
  renderAnalysis(s);
}

const fill = (s, vars) => s.replace(/\{(\w+)\}/g, (_, k) => vars[k]);

function toMinor(text, a) {
  // an amount typed in currency units -> minor units, exactly (no floating point)
  const v = text.trim();
  if (!v) return null;
  const m = a.minorUnits === 0 ? v.match(/^(\d+)$/) : v.match(new RegExp(`^(\\d+)(?:[.,](\\d{1,${a.minorUnits}}))?$`));
  if (!m) throw new Error(fill(t("badAmount"), { n: a.minorUnits }));
  return Number(BigInt(m[1]) * 10n ** BigInt(a.minorUnits) + BigInt((m[2] || "").padEnd(a.minorUnits, "0") || "0"));
}

function describeScenario(sc, a) {
  const parts = [];
  if (sc.maxWinners) parts.push(fill(t("atMostWinners"), { n: sc.maxWinners }));
  for (const [b, lim] of Object.entries(sc.suppliers || {})) {
    if (lim.maxQuantity === 0) { parts.push(`${b} ${t("excluded")}`); continue; }
    if (lim.minQuantity !== undefined || lim.maxQuantity !== undefined) parts.push(`${b}: ${t("qtyRange")} ${lim.minQuantity ?? 0}–${lim.maxQuantity ?? "∞"}`);
    if (lim.maxSpend !== undefined) parts.push(`${b}: ${t("spendMax")} ${money(lim.maxSpend, a)}`);
  }
  return parts.length ? parts.join("; ") : t("noLimits");
}

function renderAnalysis(s) {
  const r = s.round;
  const a = s.auction;
  $("s-analysis").hidden = !(r && r.status === "optimal");
  if ($("s-analysis").hidden) return;
  const accepted = s.bids.filter((b) => b.status === "accepted");
  const tb = $("sc-suppliers").querySelector("tbody");
  if (tb.dataset.round !== r.roundHash) {  // keep what the auctioneer typed while the round is the same
    tb.dataset.round = r.roundHash;
    tb.replaceChildren(...accepted.map((b) => {
      const tr = el("tr");
      tr.dataset.bidder = b.bidder;
      tr.appendChild(el("td", b.bidder));
      for (const [key, type] of [["exclude", "checkbox"], ["minQuantity", "number"], ["maxQuantity", "number"], ["maxSpend", "text"]]) {
        const td = el("td");
        const inp = el("input");
        inp.type = type;
        inp.dataset.key = key;
        if (type === "number") inp.min = "0";
        if (key === "maxSpend") inp.placeholder = a.currency;
        td.appendChild(inp);
        tr.appendChild(td);
      }
      return tr;
    }));
    $("ask-bidder").replaceChildren(...accepted.map((b) => { const o = el("option", b.bidder); o.value = b.bidder; return o; }));
    renderAskItems();
  }
  const official = BigInt(r.total);
  const rb = $("sc-results").querySelector("tbody");
  rb.replaceChildren(...(r.scenarios || []).slice().reverse().map((x) => {
    const tr = el("tr");
    tr.appendChild(el("td", String(x.n)));
    tr.appendChild(el("td", describeScenario(x.scenario, a)));
    if (x.status !== "optimal") {
      const td = el("td", t("scInfeasible"), "bad");
      td.colSpan = 3;
      tr.appendChild(td);
      return tr;
    }
    tr.appendChild(el("td", money(x.total, a), "num"));
    const diff = BigInt(x.total) - official;
    const pct = official > 0n ? (Number(diff * 10000n / official) / 100).toFixed(2).replace(".", lang === "de" ? "," : ".") : "–";
    tr.appendChild(el("td", `${diff >= 0n ? "+" : ""}${money(diff.toString(), a)} (${diff >= 0n ? "+" : ""}${pct} %)`, diff > 0n ? "num bad" : "num"));
    tr.appendChild(el("td", x.winners.map((w) => `${w.bidder}: ${Object.entries(w.quantities).map(([i, q]) => `${q} ${i}`).join(", ")}`).join(" · ")));
    return tr;
  }));
}

function renderAskItems() {
  const b = current.bids.find((x) => x.bidder === $("ask-bidder").value);
  $("ask-items").replaceChildren(...(b ? b.view.offers : []).map((o) => {
    const l = el("label");
    l.appendChild(el("span", `${o.item} (≤ ${o.max})`));
    const inp = el("input");
    inp.type = "number";
    inp.min = "0";
    inp.max = String(o.max);
    inp.dataset.item = o.item;
    l.appendChild(inp);
    return l;
  }));
  $("ask-result").textContent = "";
}

function readScenario() {
  const a = current.auction;
  const sc = {};
  const mw = $("sc-max-winners").value.trim();
  if (mw) sc.maxWinners = Number(mw);
  const sup = {};
  for (const tr of $("sc-suppliers").querySelectorAll("tbody tr")) {
    const v = (k) => tr.querySelector(`[data-key="${k}"]`);
    const lim = {};
    if (v("exclude").checked) lim.maxQuantity = 0;
    else {
      if (v("minQuantity").value !== "") lim.minQuantity = Number(v("minQuantity").value);
      if (v("maxQuantity").value !== "") lim.maxQuantity = Number(v("maxQuantity").value);
      const ms = toMinor(v("maxSpend").value, a);
      if (ms !== null) lim.maxSpend = ms;
    }
    if (Object.keys(lim).length) sup[tr.dataset.bidder] = lim;
  }
  if (Object.keys(sup).length) sc.suppliers = sup;
  return sc;
}

function showBid(b) {
  const a = current.auction;
  $("bid-detail-title").textContent = `${b.bidder} · ${b.hash}`;
  const ul = $("bid-rules");
  ul.replaceChildren();
  for (const o of b.view.offers) ul.appendChild(el("li", `${o.name} [${o.item}]: ${money(o.price, a)} / ${o.unit}, ≤ ${o.max}`));
  if (!b.view.rules.length) ul.appendChild(el("li", t("noRules")));
  for (const r of b.view.rules) ul.appendChild(el("li", `${r.id}: ${ruleText(r, a)}`, r.markup ? "markup" : ""));
  const charts = $("bid-charts");
  charts.replaceChildren(...b.view.offers.map((o) => chart(o, a, { total: t("totalLegend"), unit: t("unitLegend") })));
  $("bid-detail").hidden = false;
  $("bid-detail").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function gapText(total, bound, a) {
  const g = Number(BigInt(total) - BigInt(bound)) / Number(total) * 100;
  return t("gapAt").replace("{g}", g.toLocaleString(lang, { maximumFractionDigits: 2 })).replace("{b}", money(bound, a));
}

function renderAward(r, a) {
  const ok = r.status === "optimal" || r.status === "time-limit";
  $("award-status").textContent = ok
    ? `${r.status === "optimal" ? t("optimal") : t("timeLimit")} · ${t("total")} ${money(r.total, a)}`
      + (r.bound != null ? ` · ${gapText(r.total, r.bound, a)}` : "") + ` · ${r.checked ? t("checkedOk") : t("checkedBad")}`
    : (r.status === "infeasible" ? t("infeasible") : r.status);
  $("award-status").className = r.checked ? "ok" : "warn";
  $("award-stale").hidden = !r.stale;
  $("award-problems").replaceChildren(...(r.problems || []).map((p) => el("li", p)));
  const tb = $("winners").querySelector("tbody");
  tb.replaceChildren();
  for (const w of r.winners) {
    const tr = el("tr");
    tr.appendChild(el("td", w.bidder));
    tr.appendChild(el("td", Object.entries(w.quantities).map(([i, q]) => `${q} ${i}`).join(", ")));
    tr.appendChild(el("td", w.rules.length ? w.rules.join(", ") : t("none")));
    tr.appendChild(el("td", money(w.payment, a), "num"));
    tb.appendChild(tr);
  }
  $("spend").replaceChildren(bars(r.winners.map((w) => ({ label: w.bidder, value: Number(w.payment), text: money(w.payment, a) }))));
  $("coverage").replaceChildren(bars(r.coverage.map((c) => ({
    label: `${c.name} [${c.item}]`, value: c.awarded, max: c.demand, warn: c.awarded < c.demand,
    text: `${c.awarded} ${t("of")} ${c.demand} ${c.unit}`,
  }))));
  const sv = r.solver || {};
  $("award-meta").textContent = `${t("solver")}: ${sv.name || ""} ${sv.version || ""}, threads ${sv.threads}, seed ${sv.seed} · ${t("round")}: ${r.roundHash}`
    + (r.ties ? ` · ${t("ties")} ${r.ties.order.join(", ")}` : "");
  $("publish").hidden = !r.checked || !ok;
  $("published").hidden = !r.published;
  $("published").textContent = r.published ? `${t("publishedAt")} ${r.publishedPath}: ${t("commitHint")}` : "";
  $("download-report").href = `/api/auction/${encodeURIComponent(a.id)}/download/report`;
  $("download-award").href = `/api/auction/${encodeURIComponent(a.id)}/download/award`;
}

// ---------------------------------------------------------------- wiring

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(",", 2)[1] || "");
    r.onerror = () => reject(new Error("could not read the file"));
    r.readAsDataURL(file);
  });
}

function wire() {
  const setLang = (l) => { lang = l; try { localStorage.setItem("lang", l); } catch (e) {} applyLang(); };
  $("lang-en").addEventListener("click", () => setLang("en"));
  $("lang-de").addEventListener("click", () => setLang("de"));
  $("auction-select").addEventListener("change", () => guard(loadState));
  $("new-auction").addEventListener("click", newAuction);
  for (const id of ["a-id", "a-title", "a-currency", "a-minor", "a-max-rules", "a-max-conditions"]) $(id).addEventListener("input", validateSoon);
  $("add-item").addEventListener("click", () => { $("a-items").querySelector("tbody").appendChild(itemRow({})); validateSoon(); });
  $("save-announcement").addEventListener("click", () => guard(async () => {
    const s = await api("POST", "/api/announcement", { announcement: readEditor() });
    await loadList(s.auction.id);
  }));
  $("commit").addEventListener("change", () => guard(async () => {
    const f = $("commit").files[0];
    if (!f) return;
    try {
      let commit;
      try { commit = JSON.parse(await f.text()); } catch (e) { throw new Error(t("badCommit")); }
      current = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/commit`, { commit });
      render(current);
    } finally {
      $("commit").value = "";
    }
  }));
  $("seal-log").addEventListener("click", () => guard(async () => {
    if (!window.confirm(t("confirmSeal"))) return;
    current = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/seal`, {});
    render(current);
  }));
  $("import").addEventListener("change", () => guard(async () => {
    const f = $("import").files[0];
    if (!f) return;
    try {
      current = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/import`, { zip: await fileToBase64(f) });
      render(current);
    } finally {
      $("import").value = "";
    }
  }));
  $("sc-run").addEventListener("click", () => guard(async () => {
    current = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/scenario`, { scenario: readScenario() });
    render(current);
  }));
  $("ask-bidder").addEventListener("change", renderAskItems);
  $("ask-run").addEventListener("click", () => guard(async () => {
    const a = current.auction;
    const want = {};
    for (const inp of $("ask-items").querySelectorAll("input")) if (inp.value !== "") want[inp.dataset.item] = Number(inp.value);
    const bidder = $("ask-bidder").value;
    const r = await api("POST", `/api/auction/${encodeURIComponent(a.id)}/ask`, { bidder, want });
    const w = Object.entries(r.want).map(([i, q]) => `${q} ${i}`).join(", ") || "0";
    $("ask-result").textContent = r.status !== "optimal"
      ? fill(t("askImpossible"), { b: bidder, want: w })
      : r.ask === "0" ? fill(t("askZero"), { b: bidder, want: w })
      : fill(t("askNeeded"), { b: bidder, want: w, ask: money(r.ask, a), pay: money(r.theirPayment, a), with: money(r.totalWithWant, a), base: money(r.baseTotal, a) });
  }));
  $("publish").addEventListener("click", () => guard(async () => {
    current = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/publish`, {});
    render(current);
  }));
  $("show-plan").addEventListener("click", () => guard(async () => {
    const p = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/plan`, {});
    planHash = p.hash;
    $("plan-text").textContent = p.explain;
    $("plan-hash").textContent = p.hash;
    $("approve").checked = false;
    $("run").disabled = true;
    $("plan").hidden = false;
  }));
  $("approve").addEventListener("change", () => { $("run").disabled = !$("approve").checked; });
  $("run").addEventListener("click", () => guard(async () => {
    $("run").disabled = true;
    $("running").hidden = false;
    try {
      const { job } = await api("POST", `/api/auction/${encodeURIComponent(current.auction.id)}/run`, { approvedHash: planHash });
      await poll(job);
      await loadState();
      $("s-award").scrollIntoView({ behavior: "smooth" });
    } finally {
      $("running").hidden = true;
      $("plan").hidden = true;
    }
  }));
}

wire();
applyLang();
guard(() => loadList());
