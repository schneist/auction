// Browser test of the auctioneer GUI. ASE defaults to the stand-in (tests/fake_ase.py);
// set ASE (and ASE_CONFIG) to run the round through the real ase.
const { chromium } = require("playwright");
const { spawn, execFileSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");
const shots = process.env.SHOTS || "";

(async () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), "gui-auct-"));
  for (const d of ["auction", "bin", "docs", "ase"]) fs.cpSync(path.join(ROOT, d), path.join(ws, d), { recursive: true, filter: (p) => !p.includes("__pycache__") });
  const zips = path.join(ws, "zips");
  fs.mkdirSync(zips);
  for (const b of ["acme", "bora", "carla"]) {
    execFileSync("python3", ["-c", `import zipfile,sys;z=zipfile.ZipFile(sys.argv[1],"w");[z.write(f"${ROOT}/examples/lanes/round/bids/${b}/"+n, "${b}/"+n) for n in ("bid.json","confirm.txt")]`, path.join(zips, `${b}.zip`)]);
  }
  const port = 19000 + Math.floor(Math.random() * 1000);
  const env = { ...process.env, ASE: process.env.ASE || path.join(ROOT, "tests/fake_ase.py"), ASE_RECORDS: fs.mkdtempSync(path.join(os.tmpdir(), "gui-records-")) };
  const srv = spawn("python3", [path.join(ROOT, "gui/server.py"), "--role", "auctioneer", "--port", String(port), "--workspace", ws], { env, stdio: "pipe" });
  let srvErr = "";
  srv.stderr.on("data", (d) => { srvErr += d; });
  await new Promise((res) => srv.stdout.on("data", (d) => { if (String(d).includes("GUI on")) res(); }));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1000, height: 900 }, deviceScaleFactor: shots ? 2 : 1 });
  const errors = [];
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", (e) => errors.push(String(e)));
  // no waitForFunction: the page's CSP forbids the eval it needs (see gui.spec.js)
  const until = async (fn, arg, ms = 20000) => {
    const end = Date.now() + ms;
    while (!(await page.evaluate(fn, arg))) { if (Date.now() > end) throw new Error("timeout waiting for " + fn); await page.waitForTimeout(100); }
  };
  const step = (name, cond) => { if (!cond) throw new Error("failed: " + name); console.log("ok   " + name); };
  try {
    await page.goto(`http://127.0.0.1:${port}/`);
    await page.click("#lang-de");
    step("German labels", (await page.textContent("#s-announce h2")).includes("Ausschreibung"));
    await page.fill("#a-id", "lanes-2027-q1");
    await page.fill("#a-title", "Truckload lanes Q1 2027 (synthetic example)");
    await page.fill("#a-currency", "eur");
    const items = [["muc-vie", "Truckload Munich to Vienna", "loads/week", "20"], ["vie-muc", "Truckload Vienna to Munich", "loads/week", "20"], ["sbg-lnz", "Truckload Salzburg to Linz", "loads/week", "10"]];
    for (let i = 0; i < items.length; i++) {
      if (i > 0) await page.click("#add-item");
      const row = page.locator("#a-items tbody tr").nth(i);
      for (const [k, v] of [["id", items[i][0]], ["name", items[i][1]], ["unit", items[i][2]], ["quantity", items[i][3]]]) await row.locator(`[data-key="${k}"]`).fill(v);
    }
    // not the first issue list: one validated before the currency was typed does not name it
    await until(() => document.querySelector("#a-issues").textContent.includes("currency"));
    step("lowercase currency is reported", (await page.textContent("#a-issues")).includes("currency"));
    step("save disabled while invalid", await page.isDisabled("#save-announcement"));
    await page.fill("#a-currency", "EUR");
    await until(() => !document.querySelector("#save-announcement").disabled);
    await page.click("#save-announcement");
    await page.waitForSelector("#s-inbox:not([hidden])");
    step("download link for suppliers", (await page.getAttribute("#download-announcement", "href")).endsWith("/download/announcement"));
    for (const b of ["acme", "bora", "carla"]) {
      await page.setInputFiles("#import", path.join(zips, `${b}.zip`));
      await until((n) => document.querySelectorAll("#bids tbody td.ok").length === n, ["acme", "bora", "carla"].indexOf(b) + 1);
    }
    step("three bids accepted", (await page.locator("#bids tbody td.ok").count()) === 3);
    step("announcement locked after bids", await page.isDisabled("#a-currency"));
    await page.locator("#bids tbody tr").first().locator("button", { hasText: "anzeigen" }).click();
    step("bid detail with charts", (await page.locator("#bid-charts svg").count()) === 3);
    await page.click("#show-plan");
    await page.waitForSelector("#plan:not([hidden])");
    step("procedure hash shown", /^[0-9a-f]{64}$/.test(await page.textContent("#plan-hash")));
    step("run disabled before approval", await page.isDisabled("#run"));
    await page.check("#approve");
    await page.click("#run");
    await page.waitForSelector("#s-award:not([hidden])", { timeout: 120000 });
    const status = await page.textContent("#award-status");
    step("award optimal and checked, amount in German notation", status.includes("optimal") && status.includes("38.200,00 EUR") && status.includes("in Ordnung"));
    step("two winners", (await page.locator("#winners tbody tr").count()) === 2);
    step("coverage bars complete", (await page.locator("#coverage .bar-fill.warn").count()) === 0 && (await page.locator("#coverage .bar-row").count()) === 3);
    const fills = await page.$$eval("#coverage .bar-fill", (xs) => xs.map((x) => x.style.width));
    step("covered demand drawn as full bars", fills.length === 3 && fills.every((w) => w === "100%"));
    step("dropdown shows the bids", (await page.textContent("#auction-select")).includes("3 gebote"));
    step("round section gone, inbox frozen", (await page.isHidden("#s-round")) && (await page.isDisabled("#import")));
    await page.click("#publish");
    await page.waitForSelector("#published:not([hidden])");
    step("published into public/", fs.existsSync(path.join(ws, "public/lanes-2027-q1/public.json"))
      && (await page.textContent("#published")).includes("public/lanes-2027-q1/public.json"));
    if (shots) await page.screenshot({ path: path.join(shots, "g2-award.png"), fullPage: true });
    // scenarios (thesis §4.2) and price feedback (§4.2.1)
    await page.waitForSelector("#s-analysis:not([hidden])");
    await page.fill("#sc-max-winners", "1");
    await page.click("#sc-run");
    await until(() => document.querySelectorAll("#sc-results tbody tr").length === 1);
    const row1 = await page.textContent("#sc-results tbody tr");
    step("at most 1 winner: 39.120,00 EUR, +920,00 EUR", row1.includes("39.120,00 EUR") && row1.includes("+920,00 EUR") && row1.includes("+2,40 %") && row1.includes("höchstens 1 Gewinner"));
    await page.fill("#sc-max-winners", "");
    await page.locator('#sc-suppliers tr[data-bidder="acme"] [data-key="maxSpend"]').fill("26999,99");
    await page.click("#sc-run");
    await until(() => document.querySelectorAll("#sc-results tbody tr").length === 2);
    step("spend limit typed in currency is kept exactly", (await page.textContent("#sc-results tbody tr")).includes("26.999,99 EUR"));
    await page.locator('#sc-suppliers tr[data-bidder="acme"] [data-key="maxSpend"]').fill("");
    await page.locator('#sc-suppliers tr[data-bidder="acme"] [data-key="exclude"]').check();
    await page.locator('#sc-suppliers tr[data-bidder="carla"] [data-key="exclude"]').check();
    await page.click("#sc-run");
    await until(() => document.querySelectorAll("#sc-results tbody tr").length === 3);
    step("bora alone: no award possible", (await page.textContent("#sc-results tbody tr")).includes("kein Zuschlag möglich"));
    step("official award unchanged", (await page.textContent("#award-status")).includes("38.200,00 EUR"));
    await page.selectOption("#ask-bidder", "bora");
    await page.fill('#ask-items input[data-item="muc-vie"]', "20");
    await page.click("#ask-run");
    await until(() => document.querySelector("#ask-result").textContent.length > 0);
    step("price feedback: bora needed 1.400,00 EUR", (await page.textContent("#ask-result")).includes("1.400,00 EUR"));
    if (shots) await page.locator("#s-analysis").screenshot({ path: path.join(shots, "g4-analysis.png") });
    await page.setViewportSize({ width: 390, height: 800 });
    const wide = await page.evaluate(() => [...document.querySelectorAll("body *")]
      .filter((e) => e.getBoundingClientRect().right > window.innerWidth + 1 || e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX === "visible" && e.clientWidth > 0)
      .slice(0, 8).map((e) => `${e.tagName}#${e.id}.${e.className} r=${Math.round(e.getBoundingClientRect().right)} sw=${e.scrollWidth} cw=${e.clientWidth}`));
    console.log("page", await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]));
    step("no horizontal scroll at phone width" + (wide.length ? " " + wide.join(" | ") : ""), !(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)));
    step("no console errors", errors.length === 0 || (console.log(errors), false));
    console.log("all steps passed");
  } catch (e) {
    console.error("page error box:", await page.textContent("#error").catch(() => ""));
    console.error(srvErr.slice(-2000));
    throw e;
  } finally {
    await browser.close();
    srv.kill();
    fs.rmSync(ws, { recursive: true, force: true });
  }
})().catch((e) => { console.error(e.message); process.exit(1); });
