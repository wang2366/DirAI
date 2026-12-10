// Browser check of proposal 80 (run by test_link_status.py): panel.js draws a link to another agent of
// this tree as a button in that agent's status colour, and leaves every other link and the page's text
// alone. The /_review API is mocked. Exits 1 on a failure.
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");
const WEB = path.join(__dirname, "..", "web");

const PAGE = `<html><head><title>me</title></head><body><main><h1>Me</h1><table>
<tr><td><a id="w" href="../busy/index.html">busy</a></td></tr>
<tr><td><a id="k" href="/t/asks/" title="own title">asks</a></td></tr>
<tr><td><a id="c" href="../done/index.html#x">done</a></td></tr>
<tr><td><a id="n" href="../fresh/">fresh</a></td></tr>
<tr><td><a id="s" href="index.html">me</a></td></tr>
<tr><td><a id="a" href="#sec">anchor</a></td></tr>
<tr><td><a id="f" href="../busy/plot.svg">file</a></td></tr>
<tr><td><a id="o" href="https://example.com/t/busy/">outside</a></td></tr>
<tr><td><a id="u" href="../nobody/">not an agent</a></td></tr>
</table></main>
<script src="/_review/panel.js" data-agent="t/me"></script></body></html>`;
const ALL = {"t/me": {status: "read"}, "t/busy": {status: "working", updated: "14:02", inbox: 2},
  "t/asks": {status: "read", asking: true}, "t/done": {status: "closed"}, "t/fresh": {status: "unread"}};

let failed = 0;
const check = (ok, what) => { console.log((ok ? "ok   " : "FAIL ") + what); if (!ok) failed++; };

(async () => {
  const browser = await chromium.launch(fs.existsSync("/opt/pw-browsers/chromium") ? {executablePath: "/opt/pw-browsers/chromium"} : {});
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", e => e.message === "Failed to fetch" || errors.push(e.message));
  await page.route("**/*", r => {
    const u = new URL(r.request().url());
    if (u.pathname === "/t/me/index.html") return r.fulfill({contentType: "text/html; charset=utf-8", body: PAGE});
    if (u.pathname === "/_review/panel.js") return r.fulfill({contentType: "text/javascript; charset=utf-8", body: fs.readFileSync(path.join(WEB, "panel.js"), "utf8")});
    if (u.pathname === "/_review/all") return r.fulfill({contentType: "application/json", body: JSON.stringify(ALL)});
    return r.abort();
  });
  await page.goto("http://dirai.test/t/me/index.html");
  const text = await page.evaluate(() => document.querySelector("main").textContent);
  await page.waitForSelector("a.rv-linkbtn");
  const cls = await page.evaluate(() => Object.fromEntries([...document.querySelectorAll("main a")].map(a => [a.id, a.className])));
  check(JSON.stringify(cls) === JSON.stringify({w: "rv-linkbtn rv-working", k: "rv-linkbtn rv-asking", c: "rv-linkbtn rv-closed",
    n: "rv-linkbtn rv-unread", s: "", a: "", f: "", o: "", u: ""}), "buttons only on other agents' links, in their status: " + JSON.stringify(cls));
  check(await page.evaluate(() => document.querySelector("main").textContent) === text, "the page's text is unchanged");
  check(await page.evaluate(() => getComputedStyle(document.getElementById("w")).backgroundColor) === "rgb(178, 107, 0)", "working is amber");
  check(await page.evaluate(() => document.getElementById("w").title) === "t/busy: working · last reply 14:02 · 2 queued", "title says the status");
  check(await page.evaluate(() => document.getElementById("k").title) === "t/asks: needs you · own title", "the link's own title is kept");
  check(await page.evaluate(() => document.getElementById("w").getAttribute("href")) === "../busy/index.html", "the link still goes to the agent");
  // the page's content swapped in place after a run: the new links are drawn too
  await page.evaluate(() => { const m = document.querySelector("main"), n = m.cloneNode(true);
    n.querySelectorAll("a").forEach(a => { a.className = ""; a.removeAttribute("data-rv-title"); }); m.replaceWith(n); });
  await page.waitForSelector("main a#w.rv-linkbtn");
  check(true, "links drawn again after the page is swapped");
  check(!errors.length, "no page errors: " + errors.join("; "));
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
