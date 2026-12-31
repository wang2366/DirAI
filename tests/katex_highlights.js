// Browser check of the change marks on a page whose math KaTeX typesets (run by test_highlights.py).
// KaTeX draws stretchy parts (\underbrace, \left|, CD arrows...) as inline <svg>, and it runs from a
// deferred script, after panel.js has started. A stand-in for KaTeX + auto-render puts an <svg> in every
// formula; it is served once before and once after /_review/prev (the race either way). Expected: an unchanged formula, displayed or in a list
// item, is never marked; an edited list item with math is; a removed formula is typeset in its Removed
// box. Exits 1 on a failure.
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");
const WEB = path.join(__dirname, "..", "web");

const OLD = `<html><body><h1>T</h1><p>intro</p>
\\[ F = \\underbrace{a+b}_{one} \\tag{5} \\]
<ul><li>kept item \\( \\left| x \\right| \\)</li><li>edited item \\( y^2 \\) old</li></ul>
<p>gone with math \\( z_1 \\)</p><p>outro</p></body></html>`;
const NOW = `<html><head><script defer src="/fake-katex.js"></script></head><body><h1>T</h1><p>intro</p>
\\[ F = \\underbrace{a+b}_{one} \\tag{5} \\]
<ul><li>kept item \\( \\left| x \\right| \\)</li><li>edited item \\( y^2 \\) new</li></ul>
<p>outro</p>
<script src="/_review/panel.js" data-agent="a"></script></body></html>`;
// KaTeX's shape: .katex > .katex-mathml (MathML + the TeX in an annotation) + .katex-html (with an <svg>)
const FAKE_KATEX = `
window.renderMathInElement = function (root) {
  const RE = /\\\\\\(([\\s\\S]+?)\\\\\\)|\\\\\\[([\\s\\S]+?)\\\\\\]/g;
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), nodes = [];
  while (w.nextNode()) if (!w.currentNode.parentElement.closest("script,style,.katex")) nodes.push(w.currentNode);
  nodes.forEach(t => {
    if (!RE.test(t.data)) return;
    RE.lastIndex = 0;
    const span = document.createElement("span");
    span.innerHTML = t.data.replace(/[&<>]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;"})[c]).replace(RE, (all, i, d) => {
      const tex = i || d;
      const k = '<span class="katex"><span class="katex-mathml"><math><semantics><mrow></mrow><annotation encoding="application/x-tex">' +
        tex + '</annotation></semantics></math></span><span class="katex-html" aria-hidden="true"><span>' + tex.replace(/\\\\/g, "") +
        '</span><svg width="1em" height="0.5em" viewBox="0 0 10 5"><path d="M0 0h10v5"/></svg></span></span>';
      return d ? '<span class="katex-display">' + k + '</span>' : k;
    });
    t.replaceWith(...span.childNodes);
  });
};
renderMathInElement(document.body);
`;

let failed = 0;
const _check = (ok, what) => { console.log((ok ? "ok   " : "FAIL ") + what); if (!ok) failed++; };

const sleep = ms => new Promise(res => setTimeout(res, ms));
// late: which answers last, "katex" (the CDN is slow: KaTeX loses the race) or "prev" (KaTeX cached: it wins)
async function run(browser, late) {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", e => e.message === "Failed to fetch" || errors.push(e.message));
  await page.route("**/*", async r => {
    const u = new URL(r.request().url());
    if (u.pathname === "/") return r.fulfill({contentType: "text/html; charset=utf-8", body: NOW});
    if (u.pathname === "/fake-katex.js") {
      if (late === "katex") await sleep(400);
      return r.fulfill({contentType: "text/javascript; charset=utf-8", body: FAKE_KATEX});
    }
    if (u.pathname === "/_review/panel.js") return r.fulfill({contentType: "text/javascript; charset=utf-8", body: fs.readFileSync(path.join(WEB, "panel.js"), "utf8")});
    if (u.pathname === "/_review/prev") {
      if (late === "prev") await sleep(400);
      return r.fulfill({contentType: "text/html; charset=utf-8", body: OLD});
    }
    return r.abort();
  });
  await page.goto("http://dirai.test/");
  await page.waitForSelector(".rv-removed");
  const check = (ok, what) => _check(ok, `[${late} last] ${what}`);

  check(await page.evaluate(() => document.querySelectorAll("body > .katex-display .katex svg, li .katex svg").length) === 3,
    "the page's formulas are typeset, each with an <svg>");
  const marked = await page.evaluate(() => [...document.querySelectorAll(".rv-changed,.rv-edited")].map(e =>
    e.tagName + (e.closest(".katex") ? "(in math)" : "") + ":" + e.textContent.replace(/\s+/g, " ").trim().slice(0, 20)));
  check(!marked.some(m => m.includes("(in math)") || m.startsWith("SVG") || m.startsWith("svg")), "nothing inside a formula is marked: " + JSON.stringify(marked));
  check(marked.length === 1 && marked[0].startsWith("LI:edited item"), "only the edited list item with math is marked: " + JSON.stringify(marked));
  check(await page.evaluate(() => !document.querySelector("li.rv-changed, li.rv-edited") ||
    !document.querySelector("li.rv-changed, li.rv-edited").textContent.includes("kept")), "the unchanged list item with math is not marked");
  const removed = await page.evaluate(() => [...document.querySelectorAll(".rv-removed")].map(d => ({
    text: d.lastChild.textContent.replace(/\s+/g, " ").trim(), katex: !!d.querySelector(".katex"), raw: /\\\(/.test(d.lastChild.textContent)})));
  // (the old edited item goes with it: a block with math is marked whole, not word by word)
  check(removed.length === 1 && removed[0].text.includes("gone with math"), "the removed paragraph is shown: " + JSON.stringify(removed));
  check(removed.length === 1 && removed[0].katex && !removed[0].raw, "its formulas are typeset, not raw TeX: " + JSON.stringify(removed));

  check(!errors.length, "no errors on the page: " + errors.join("; "));
  await page.close();
}

(async () => {
  const browser = await chromium.launch(fs.existsSync("/opt/pw-browsers/chromium") ? {executablePath: "/opt/pw-browsers/chromium"} : {});
  await run(browser, "prev");    // the marks are made on typeset math
  await run(browser, "katex");   // the same marks: panel.js waits for the math
  await browser.close();
  process.exit(failed ? 1 : 0);
})().catch(e => { console.log("FAIL " + e.stack); process.exit(1); });
