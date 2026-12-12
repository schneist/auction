"use strict";
// Public results page: reads only results/index.json and results/<id>/public.json.
// Helpers ($, el, money, bars) come from common.js. Nothing is computed beyond sums and coverage.

const T = {
  en: {
    title: "Auction results", none: "No results published yet.", demand: "What was needed", item: "Item", quantity: "Demand",
    lead: "Results of procurement auctions with plain-language bids, the LESS bidding language and an open-source solver. Each award was checked independently before it was published. Bids that did not win appear only as their hash.",
    winners: "Award", supplier: "Supplier", quantities: "Quantities", rules: "Rules applied", payment: "Payment",
    spend: "Spend by supplier", coverage: "Demand covered", considered: "Bids considered", hash: "Bid hash",
    download: "Download public.json", verifyTitle: "Check your own bid",
    verifyHelp: "If you bid in this auction, you can check with your own bid.json that it was considered, and if it won, that the published payment is what your bid asks for the awarded quantities. You need the announcement you bid on (auction.json), this page's public.json and the code of this project:",
    optimal: "optimal", infeasible: "no award: the bids could not cover the demand",
    timeLimit: "best award within the time budget, not proven optimal", gapAt: "at most {g} % above the optimum (the optimum is at least {b})", total: "total", checked: "independently checked before publishing",
    sumOk: "payments add up to the total", sumBad: "payments do NOT add up to the total", covOk: "the demand of every item is covered",
    covBad: "the demand is NOT covered for", notWon: "did not win", none2: "none", of: "of", rejected: "bids rejected (not confirmed or invalid)",
    solver: "Solver", round: "Round", announcement: "Announcement",
    place: "Submitted", placeOf: "of", tiesRule: "Among equally cheap awards the earliest submission wins; the column Submitted gives each winner's place in the order of submission among the {n} bids.",
    sealedTitle: "Sealed submission", commitment: "Commitment", head: "Head of the log",
    sealedHelp: "Before the deadline the suppliers sent only a commitment (a hash of bid and a secret nonce). The auctioneer recorded them in a chained log and sealed it at the deadline; only bids matching a commitment were considered. With your receipt.json you can check that your commitment is in the published log:",
  },
  de: {
    title: "Auktionsergebnisse", none: "Noch keine Ergebnisse veröffentlicht.", demand: "Was benötigt wurde", item: "Position", quantity: "Bedarf",
    lead: "Ergebnisse von Einkaufsauktionen mit Geboten in Alltagssprache, der Bietsprache LESS und einem Open-Source-Solver. Jeder Zuschlag wurde vor der Veröffentlichung unabhängig geprüft. Gebote, die nicht gewonnen haben, erscheinen nur als Hash.",
    winners: "Zuschlag", supplier: "Lieferant", quantities: "Mengen", rules: "Angewandte Regeln", payment: "Zahlung",
    spend: "Ausgaben je Lieferant", coverage: "Gedeckter Bedarf", considered: "Berücksichtigte Gebote", hash: "Hash des Gebots",
    download: "public.json herunterladen", verifyTitle: "Eigenes Gebot prüfen",
    verifyHelp: "Wenn Sie in dieser Auktion geboten haben, können Sie mit Ihrer eigenen bid.json prüfen, dass Ihr Gebot berücksichtigt wurde und, falls es gewonnen hat, dass die veröffentlichte Zahlung dem entspricht, was Ihr Gebot für die zugeschlagenen Mengen verlangt. Sie brauchen die Ausschreibung, auf die Sie geboten haben (auction.json), die public.json dieser Seite und den Code dieses Projekts:",
    optimal: "optimal", infeasible: "kein Zuschlag: Die Gebote konnten den Bedarf nicht decken",
    timeLimit: "bester Zuschlag im Zeitbudget, nicht als optimal bewiesen", gapAt: "höchstens {g} % über dem Optimum (das Optimum ist mindestens {b})", total: "Summe", checked: "vor der Veröffentlichung unabhängig geprüft",
    sumOk: "die Zahlungen ergeben die Summe", sumBad: "die Zahlungen ergeben NICHT die Summe", covOk: "der Bedarf jeder Position ist gedeckt",
    covBad: "der Bedarf ist NICHT gedeckt für", notWon: "nicht gewonnen", none2: "keine", of: "von", rejected: "Gebote abgelehnt (nicht bestätigt oder ungültig)",
    solver: "Solver", round: "Runde", announcement: "Ausschreibung",
    place: "Abgabe", placeOf: "von", tiesRule: "Unter gleich billigen Zuschlägen gewinnt die früheste Abgabe; die Spalte Abgabe nennt den Platz jedes Gewinners in der Reihenfolge der Abgabe unter den {n} Geboten.",
    sealedTitle: "Verdeckte Abgabe", commitment: "Commitment", head: "Kopf des Buchs",
    sealedHelp: "Vor der Frist haben die Lieferanten nur ein Commitment gesendet (einen Hash aus Gebot und geheimer Nonce). Der Einkauf hat sie in ein verkettetes Buch eingetragen und es mit der Frist versiegelt; berücksichtigt wurden nur Gebote, die zu einem Commitment passen. Mit Ihrer receipt.json prüfen Sie, dass Ihr Commitment im veröffentlichten Buch steht:",
  },
};

let lang = "en";
try { lang = localStorage.getItem("lang") || (navigator.language.startsWith("de") ? "de" : "en"); } catch (e) { /* storage unavailable */ }
let current = null;
const t = (k) => (T[lang] && T[lang][k]) || T.en[k] || k;

function showError(msg) {
  $("error").textContent = msg || "";
  $("error").hidden = !msg;
}

async function getJson(path) {
  const r = await fetch(path, { cache: "no-store" });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-t]").forEach((x) => { x.textContent = t(x.dataset.t); });
  if (current) render(current.id, current.doc);
}

function render(id, doc) {
  const a = doc.announcement;
  const aw = doc.award;
  $("result").hidden = false;
  $("verify").hidden = false;
  $("r-title").textContent = `${a.title} [${a.id}]`;
  const solved = aw.status === "optimal" || aw.status === "time-limit";
  const gap = aw.bound != null
    ? ` · ${t("gapAt").replace("{g}", (Number(BigInt(aw.total) - BigInt(aw.bound)) / Number(aw.total) * 100).toLocaleString(lang, { maximumFractionDigits: 2 })).replace("{b}", money(aw.bound, a))}`
    : "";
  $("r-status").textContent = solved
    ? `${aw.status === "optimal" ? t("optimal") : t("timeLimit")} · ${t("total")} ${money(aw.total, a)}${gap} · ${doc.checked ? t("checked") : ""}`
    : t("infeasible");
  $("r-status").className = doc.checked ? "ok" : "warn";

  // what anyone can recompute from this page
  const sum = aw.winners.reduce((s, w) => s + BigInt(w.payment), 0n);
  const covered = a.items.map((it) => ({ it, got: aw.winners.reduce((s, w) => s + (w.quantities[it.id] || 0), 0) }));
  const short = covered.filter((c) => c.got < c.it.quantity);
  const checks = [];
  if (solved) {
    checks.push(el("li", sum === BigInt(aw.total) ? t("sumOk") : t("sumBad"), sum === BigInt(aw.total) ? "ok" : "bad"));
    checks.push(el("li", short.length ? `${t("covBad")} ${short.map((c) => c.it.id).join(", ")}` : t("covOk"), short.length ? "bad" : "ok"));
  }
  $("r-consistency").replaceChildren(...checks);

  const items = $("r-items").querySelector("tbody");
  items.replaceChildren(...a.items.map((it) => {
    const tr = el("tr");
    tr.appendChild(el("td", `${it.name} [${it.id}]`));
    tr.appendChild(el("td", `${it.quantity} ${it.unit}`, "num"));
    return tr;
  }));
  const ties = aw.ties && aw.ties.places ? aw.ties : null;
  const wb = $("r-winners").querySelector("tbody");
  wb.replaceChildren(...aw.winners.map((w) => {
    const tr = el("tr");
    tr.appendChild(el("td", w.bidder));
    tr.appendChild(el("td", Object.entries(w.quantities).map(([i, q]) => `${q} ${i}`).join(", ")));
    tr.appendChild(el("td", w.rules.length ? w.rules.join(", ") : t("none2")));
    tr.appendChild(el("td", money(w.payment, a), "num"));
    if (ties) tr.appendChild(el("td", `${ties.places[w.bidder]}. ${t("placeOf")} ${ties.of}`, "num"));
    return tr;
  }));
  $("r-place-head").hidden = !ties;
  $("r-ties").hidden = !ties;
  $("r-ties").textContent = ties ? t("tiesRule").replace("{n}", ties.of) : "";
  const log = doc.commitments;
  $("r-sealed").hidden = !log;
  if (log) {
    $("r-commitments").querySelector("tbody").replaceChildren(...log.entries.map((e) => {
      const tr = el("tr");
      tr.appendChild(el("td", String(e.n), "num"));
      tr.appendChild(el("td", e.commitment));
      return tr;
    }));
    $("r-head").textContent = log.entries.length ? `${t("head")}: ${log.entries[log.entries.length - 1].hash}` : "";
    $("receipt-cmd").textContent = "python3 bin/auction.py verify-receipt " + `${id}-public.json` + " receipt.json";
  }
  $("r-spend").replaceChildren(bars(aw.winners.map((w) => ({ label: w.bidder, value: Number(w.payment), text: money(w.payment, a) }))));
  $("r-coverage").replaceChildren(bars(covered.map((c) => ({
    label: `${c.it.name} [${c.it.id}]`, value: c.got, max: c.it.quantity, warn: c.got < c.it.quantity,
    text: `${c.got} ${t("of")} ${c.it.quantity} ${c.it.unit}`,
  }))));
  const cb = $("r-considered").querySelector("tbody");
  cb.replaceChildren(...doc.considered.map((c) => {
    const tr = el("tr");
    tr.appendChild(el("td", c.hash));
    tr.appendChild(el("td", c.bidder || t("notWon")));
    return tr;
  }));
  const sv = aw.solver || {};
  $("r-meta").textContent = `${doc.rejected} ${t("rejected")} · ${t("solver")}: ${sv.name} ${sv.version}, threads ${sv.threads}, seed ${sv.seed} · ${t("round")}: ${doc.round} · ${t("announcement")}: ${doc.announcementHash}`;
  $("r-download").href = `results/${encodeURIComponent(id)}/public.json`;
  $("r-download").setAttribute("download", `${id}-public.json`);
  $("verify-cmd").textContent = "python3 bin/auction.py verify-own auction.json " + `${id}-public.json` + " bid.json";
}

async function select(id) {
  const doc = await getJson(`results/${encodeURIComponent(id)}/public.json`);
  if (doc.format !== 1) throw new Error(`${id}: unknown format ${doc.format}`);
  current = { id, doc };
  render(id, doc);
}

async function start() {
  const list = await getJson("results/index.json");
  const s = $("auction-select");
  s.replaceChildren(...list.map((x) => { const o = el("option", `${x.title} [${x.id}]`); o.value = x.id; return o; }));
  $("none").hidden = list.length > 0;
  s.hidden = list.length === 0;
  const wanted = new URLSearchParams(location.search).get("auction");
  if (list.length) await select(list.some((x) => x.id === wanted) ? wanted : list[0].id);
}

const setLang = (l) => { lang = l; try { localStorage.setItem("lang", l); } catch (e) {} applyLang(); };
$("lang-en").addEventListener("click", () => setLang("en"));
$("lang-de").addEventListener("click", () => setLang("de"));
$("auction-select").addEventListener("change", () => select($("auction-select").value).catch((e) => showError(e.message)));
applyLang();
start().catch((e) => showError(e.message));
