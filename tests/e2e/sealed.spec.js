// Browser test of sealed submission across both GUIs: the supplier seals a signed bid and sends the
// commitment, the auctioneer receives it (and two more), closes the deadline, adds the revealed bids,
// runs the round (sealed flow, tie rule), and the supplier adds the receipt.
// ASE defaults to the stand-in (tests/fake_ase.py).
const { chromium } = require("playwright");
const { spawn, execFileSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");
const EX = path.join(ROOT, "examples/lanes");
const AID = "lanes-2027-q1";
const shots = process.env.SHOTS || "";
const py = (code, ...args) => execFileSync("python3", ["-c", code, ...args], { cwd: ROOT, encoding: "utf-8" });

function workspace(prefix) {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), prefix));
  for (const d of ["auction", "bin", "docs", "ase"]) fs.cpSync(path.join(ROOT, d), path.join(ws, d), { recursive: true, filter: (p) => !p.includes("__pycache__") });
  fs.mkdirSync(path.join(ws, "auctions", AID), { recursive: true });
  fs.copyFileSync(path.join(EX, "auction.json"), path.join(ws, "auctions", AID, "auction.json"));
  return ws;
}

async function start(role, ws, port) {
  const env = { ...process.env, ASE: process.env.ASE || path.join(ROOT, "tests/fake_ase.py"), ASE_RECORDS: fs.mkdtempSync(path.join(os.tmpdir(), "gui-records-")) };
  const srv = spawn("python3", [path.join(ROOT, "gui/server.py"), "--role", role, "--port", String(port), "--workspace", ws], { env, stdio: "pipe" });
  await new Promise((res) => srv.stdout.on("data", (d) => { if (String(d).includes("GUI on")) res(); }));
  return srv;
}

(async () => {
  // supplier: acme's example bid, signed (as bin/bid would leave it)
  const sws = workspace("gui-sealed-s-");
  const bidDir = path.join(sws, "auctions", AID, "bid");
  fs.mkdirSync(bidDir);
  fs.copyFileSync(path.join(EX, "round/bids/acme/bid.json"), path.join(bidDir, "bid.json"));
  fs.copyFileSync(path.join(EX, "round/bids/acme/confirm.txt"), path.join(bidDir, "confirm.txt"));
  const aws = workspace("gui-sealed-a-");
  const files = fs.mkdtempSync(path.join(os.tmpdir(), "gui-sealed-f-"));
  // bora and carla commit with the command line
  for (const b of ["bora", "carla"]) {
    const out = path.join(files, b);
    execFileSync("python3", ["bin/auction.py", "commit", path.join(EX, "auction.json"), path.join(EX, `round/bids/${b}/bid.json`), out], { cwd: ROOT });
    py(`import zipfile,sys;z=zipfile.ZipFile(sys.argv[1],"w");b=sys.argv[2];[z.write(f"${EX}/round/bids/{b}/"+n, f"{b}/"+n) for n in ("bid.json","confirm.txt")];z.write(sys.argv[3]+"/nonce.txt", f"{b}/nonce.txt")`,
      path.join(files, `${b}.zip`), b, out);
  }
  const sp = 19000 + Math.floor(Math.random() * 500), ap = sp + 500;
  const ssrv = await start("supplier", sws, sp), asrv = await start("auctioneer", aws, ap);
  const browser = await chromium.launch();
  const errors = [];
  const page = async () => {
    const p = await browser.newPage({ viewport: { width: 1000, height: 900 }, deviceScaleFactor: shots ? 2 : 1 });
    p.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    p.on("pageerror", (e) => errors.push(String(e)));
    return p;
  };
  const until = async (p, fn, arg, ms = 20000) => {
    const end = Date.now() + ms;
    while (!(await p.evaluate(fn, arg))) { if (Date.now() > end) throw new Error("timeout waiting for " + fn); await p.waitForTimeout(100); }
  };
  const step = (name, cond) => { if (!cond) throw new Error("failed: " + name); console.log("ok   " + name); };
  try {
    const sup = await page(), auc = await page();
    sup.on("dialog", (d) => d.accept());
    auc.on("dialog", (d) => d.accept());

    // supplier seals
    await sup.goto(`http://127.0.0.1:${sp}/`);
    await sup.click("#lang-de");
    await sup.waitForSelector("#confirmed:not([hidden])");
    step("supplier: seal offered for a signed bid", await sup.isVisible("#seal"));
    await sup.click("#seal");
    await sup.waitForSelector("#sealed:not([hidden])");
    step("supplier: commitment shown", /^sha256:[0-9a-f]{64}$/.test(await sup.textContent("#commitment")));
    step("supplier: export is now the reveal", (await sup.textContent("#export")).includes("nonce.txt"));
    const commit = await (await sup.request.get(`http://127.0.0.1:${sp}/api/auction/${AID}/commit`)).text();
    fs.writeFileSync(path.join(files, "acme-commit.json"), commit);
    if (shots) await sup.locator("#s-confirm").screenshot({ path: path.join(shots, "sealed-supplier.png") });

    // auctioneer: commitments in the order carla, acme, bora
    await auc.goto(`http://127.0.0.1:${ap}/`);
    await auc.click("#lang-de");
    await auc.waitForSelector("#s-inbox:not([hidden])");
    const commits = [path.join(files, "carla/commit.json"), path.join(files, "acme-commit.json"), path.join(files, "bora/commit.json")];
    for (let i = 0; i < 3; i++) {
      await auc.setInputFiles("#commit", commits[i]);
      await until(auc, (n) => document.querySelectorAll("#commitments tbody tr").length === n, i + 1);
    }
    step("auctioneer: three commitments with receipts", (await auc.locator("#commitments tbody a").count()) === 3);
    step("auctioneer: no bids before the deadline", await auc.isDisabled("#import"));
    step("auctioneer: announcement locked", await auc.isDisabled("#a-currency"));
    await auc.click("#seal-log");
    await until(auc, () => !document.querySelector("#import").disabled);
    step("auctioneer: deadline closed", (await auc.textContent("#sealed-note")).includes("geschlossen") && await auc.isDisabled("#commit"));
    const reveal = await (await sup.request.get(`http://127.0.0.1:${sp}/api/auction/${AID}/export`)).body();
    fs.writeFileSync(path.join(files, "acme.zip"), reveal);
    for (const b of ["acme", "bora", "carla"]) {
      await auc.setInputFiles("#import", path.join(files, `${b}.zip`));
      await until(auc, (n) => document.querySelectorAll("#bids tbody td.ok").length === n, ["acme", "bora", "carla"].indexOf(b) + 1);
    }
    const places = await auc.$$eval("#bids tbody td.ok", (xs) => xs.map((x) => x.textContent));
    step("auctioneer: revealed bids accepted with their place", places.join("|") === "angenommen · Platz 2|angenommen · Platz 3|angenommen · Platz 1");
    if (shots) await auc.locator("#s-inbox").screenshot({ path: path.join(shots, "sealed-auctioneer.png") });
    await auc.click("#show-plan");
    await auc.waitForSelector("#plan:not([hidden])");
    await auc.check("#approve");
    await auc.click("#run");
    await auc.waitForSelector("#s-award:not([hidden])", { timeout: 120000 });
    step("auctioneer: award optimal and checked", (await auc.textContent("#award-status")).includes("38.200,00 EUR"));
    step("auctioneer: tie rule with the order shown", (await auc.textContent("#award-meta")).includes("Reihenfolge carla, acme, bora"));

    // supplier adds the receipt
    const receipt = await (await auc.request.get(`http://127.0.0.1:${ap}/api/auction/${AID}/download/receipt-2`)).text();
    fs.writeFileSync(path.join(files, "receipt.json"), receipt);
    await sup.setInputFiles("#receipt", path.join(files, "receipt.json"));
    await sup.waitForSelector("#receipt-status:not([hidden])");
    step("supplier: receipt accepted, place 2", (await sup.textContent("#receipt-status")).includes("Eintrag 2"));
    step("no console errors", errors.length === 0);
    console.log("all steps passed");
  } catch (e) {
    console.log(String(e));
    console.log("console errors:", errors.join("\n"));
    process.exitCode = 1;
  } finally {
    await browser.close();
    ssrv.kill();
    asrv.kill();
  }
})();
