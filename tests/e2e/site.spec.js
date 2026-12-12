// Browser test of the public results page: build it from public/, serve it, read it.
const { chromium } = require("playwright");
const { spawn, execFileSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");
const shots = process.env.SHOTS || "";

(async () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "site-"));
  execFileSync("python3", [path.join(ROOT, "site/build.py"), path.join(out, "_site")]);
  const site = path.join(out, "_site");
  const port = 20000 + Math.floor(Math.random() * 1000);
  const srv = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1", "--directory", site], { stdio: "pipe" });
  await new Promise((res) => setTimeout(res, 800));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1000, height: 900 }, deviceScaleFactor: shots ? 2 : 1 });
  const errors = [];
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", (e) => errors.push(String(e)));
  const step = (name, cond) => { if (!cond) throw new Error("failed: " + name); console.log("ok   " + name); };
  try {
    await page.goto(`http://127.0.0.1:${port}/`);
    await page.click("#lang-de");
    await page.waitForSelector("#result:not([hidden])");
    const status = await page.textContent("#r-status");
    step("status, total in German notation, checked", status.includes("38.200,00 EUR") && status.includes("unabhängig geprüft"));
    step("sums and coverage recomputed: ok", (await page.locator("#r-consistency li.ok").count()) === 2);
    step("two winners", (await page.locator("#r-winners tbody tr").count()) === 2);
    step("three bids considered, one without a name", (await page.locator("#r-considered tbody tr").count()) === 3
      && (await page.textContent("#r-considered")).includes("nicht gewonnen"));
    step("the losing bidder is not named anywhere", !(await page.content()).includes("bora"));
    step("verify command shown", (await page.textContent("#verify-cmd")).includes("verify-own"));
    if (shots) await page.screenshot({ path: path.join(shots, "g3-results.png"), fullPage: true });
    await page.setViewportSize({ width: 390, height: 800 });
    step("no horizontal scroll at phone width", !(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)));
    step("no console errors", errors.length === 0 || (console.log(errors), false));
    step("no sealed box for a clear round", await page.locator("#r-sealed").isHidden() && await page.locator("#r-place-head").isHidden());
    // a sealed round: places of the winners in the order of submission, the log of commitments
    fs.mkdirSync(path.join(site, "results/tie"));
    execFileSync("python3", [path.join(ROOT, "tests/e2e/sealed_public.py"), path.join(site, "results/tie/public.json")]);
    const idx = JSON.parse(fs.readFileSync(path.join(site, "results/index.json"), "utf8"));
    idx.push({ id: "tie", title: "ties", round: "r" });
    fs.writeFileSync(path.join(site, "results/index.json"), JSON.stringify(idx));
    await page.goto(`http://127.0.0.1:${port}/?auction=tie`);
    await page.waitForSelector("#r-sealed:not([hidden])");
    const row = await page.textContent("#r-winners tbody tr");
    step("sealed: the winner's place, 1. of 3", row.includes("carla") && row.includes("1. von 3"));
    step("sealed: the tie rule is explained", (await page.textContent("#r-ties")).includes("früheste Abgabe"));
    step("sealed: three commitments and the head", (await page.locator("#r-commitments tbody tr").count()) === 3
      && (await page.textContent("#r-head")).includes("sha256:"));
    step("sealed: verify-receipt command", (await page.textContent("#receipt-cmd")).includes("verify-receipt tie-public.json receipt.json"));
    step("sealed: the losing bidders are not named", !(await page.content()).includes("acme") && !(await page.content()).includes("bora"));
    if (shots) await page.screenshot({ path: path.join(shots, "sealed-results.png"), fullPage: true });
    step("sealed: no console errors", errors.length === 0 || (console.log(errors), false));
    await page.goto(`http://127.0.0.1:${port}/`);
    await page.waitForSelector("#result:not([hidden])");
    // an award not proven optimal within the time budget: its bound and the gap are shown
    {
      const f = path.join(site, "results/lanes-2027-q1/public.json");
      const orig = fs.readFileSync(f, "utf8");
      const doc = JSON.parse(orig);
      doc.award.status = "time-limit";
      doc.award.bound = doc.award.total - 382;  // 3,82 EUR below 38.200,00 EUR: 0,01 %
      fs.writeFileSync(f, JSON.stringify(doc));
      await page.reload();
      await page.waitForSelector("#result:not([hidden])");
      const st = await page.textContent("#r-status");
      step("time limit: not proven optimal, gap and bound shown", st.includes("nicht als optimal bewiesen")
        && st.includes("höchstens 0,01 % über dem Optimum") && st.includes("38.196,18 EUR"));
      step("time limit: sums and coverage still recomputed", (await page.locator("#r-consistency li.ok").count()) === 2);
      fs.writeFileSync(f, orig);
      await page.reload();
      await page.waitForSelector("#result:not([hidden])");
    }
    // tampered after publishing: the page says so
    const f = path.join(site, "results/lanes-2027-q1/public.json");
    const doc = JSON.parse(fs.readFileSync(f, "utf8"));
    doc.award.total = 1;
    fs.writeFileSync(f, JSON.stringify(doc));
    await page.reload();
    await page.waitForSelector("#result:not([hidden])");
    step("tampered total is flagged", (await page.locator("#r-consistency li.bad").count()) === 1
      && (await page.textContent("#r-consistency")).includes("NICHT"));
    console.log("all steps passed");
  } finally {
    await browser.close();
    srv.kill();
    fs.rmSync(out, { recursive: true, force: true });
  }
})().catch((e) => { console.error(e.message); process.exit(1); });
