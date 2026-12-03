// Browser test of the supplier GUI with a stand-in for ase.
//   node tests/e2e/gui.spec.js   (needs python3, playwright from the environment)
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");
const shots = process.env.SHOTS || "";

function copy(src, dst) {
  fs.cpSync(src, dst, { recursive: true, filter: (p) => !p.includes("__pycache__") });
}

(async () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), "gui-e2e-"));
  for (const d of ["auction", "bin", "docs", "ase"]) copy(path.join(ROOT, d), path.join(ws, d));
  // Windows starts no script by its shebang: wrap the stand-in for ase
  const fake = path.join(ROOT, "tests/fake_ase.py");
  let ase = fake;
  if (process.platform === "win32") {
    ase = path.join(ws, "fake_ase.cmd");
    fs.writeFileSync(ase, `@python "${fake}" %*
`);
  }
  const port = 18000 + Math.floor(Math.random() * 1000);
  const env = { ...process.env, ASE: ase, ASE_RECORDS: fs.mkdtempSync(path.join(os.tmpdir(), "gui-records-")),  // outside the workspace, as ase requires
                FAKE_ASE_MODE: "bid", FAKE_ASE_BID: path.join(ROOT, "examples/lanes/bids/acme/bid.json") };
  const srv = spawn(process.platform === "win32" ? "python" : "python3", [path.join(ROOT, "gui/server.py"), "--port", String(port), "--workspace", ws], { env, stdio: "pipe" });
  await new Promise((res) => srv.stdout.on("data", (d) => { if (String(d).includes("Supplier GUI")) res(); }));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1000, height: 900 }, deviceScaleFactor: shots ? 2 : 1 });
  const errors = [];
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", (e) => errors.push(String(e)));
  const step = async (name, cond) => { if (!cond) { throw new Error("failed: " + name); } console.log("ok   " + name); };
  try {
    await page.goto(`http://127.0.0.1:${port}/`);
    await page.click("#lang-de");
    await step("German labels", (await page.textContent("h1")) === "Ihr Gebot");
    await page.click("#s-auction summary");
    await page.fill("#announcement", fs.readFileSync(path.join(ROOT, "examples/lanes/auction.json"), "utf8"));
    await page.click("#create-auction");
    await page.waitForSelector("#items tbody tr");
    await step("announcement added, 3 items", (await page.locator("#items tbody tr").count()) === 3);
    await page.fill("#bidder", "acme");
    await page.fill("#request", fs.readFileSync(path.join(ROOT, "examples/lanes/inbox/acme/request.md"), "utf8"));
    await page.click("#save-request");
    await page.waitForSelector("#show-plan:not([disabled])");  // no waitForFunction: the CSP forbids eval
    await page.click("#show-plan");
    await page.waitForSelector("#plan:not([hidden])");
    await step("procedure shown with hash", /^[0-9a-f]{64}$/.test(await page.textContent("#plan-hash")));
    await step("translate disabled before approval", await page.isDisabled("#translate"));
    await page.check("#approve");
    await page.click("#translate");
    await page.waitForSelector("#bid:not([hidden])", { timeout: 20000 });
    await step("three rules shown", (await page.locator("#rules li").count()) === 3);
    const rules = await page.textContent("#rules");
    await step("rules in German, German amounts", rules.includes("Nachlass auf JEDE Einheit") && rules.includes("1.000,00 EUR")
      && !rules.includes(" off "));
    await step("chart note for several items", (await page.locator("#charts p.note").count()) === 1);
    await step("one chart per item", (await page.locator("#charts svg").count()) === 3);
    await step("examples shown", (await page.locator("#examples tbody tr").count()) > 5);
    if (shots) await page.screenshot({ path: path.join(shots, "g1-check.png"), fullPage: true });
    const hash = (await page.textContent("#bid-hash")).replace("sha256:", "");
    await page.fill("#hash-prefix", hash.slice(0, 7) + "0");
    await step("sign disabled for a wrong prefix", await page.isDisabled("#confirm"));
    await page.fill("#hash-prefix", hash.slice(0, 8));
    await step("sign enabled for the right prefix", !(await page.isDisabled("#confirm")));
    await page.click("#confirm");
    await page.waitForSelector("#confirmed:not([hidden])");
    await step("signed with the shown hash", (await page.textContent("#confirmed-hash")) === "sha256:" + hash);
    await step("offer locked after signing", await page.isDisabled("#request"));
    const [dl] = await Promise.all([page.waitForEvent("download"), page.click("#export")]);
    await step("export downloads a zip", dl.suggestedFilename() === "lanes-2027-q1-bid.zip");
    if (shots) await page.screenshot({ path: path.join(shots, "g1-signed.png"), fullPage: false });
    await page.setViewportSize({ width: 390, height: 800 });
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    await step("no horizontal scroll at phone width", !overflow);
    await step("no console errors", errors.length === 0 || (console.log(errors), false));
    console.log("all steps passed");
  } finally {
    await browser.close();
    srv.kill();
    fs.rmSync(ws, { recursive: true, force: true });
  }
})().catch((e) => { console.error(e.message); process.exit(1); });
