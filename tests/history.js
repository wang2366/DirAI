// Browser check of the older chat (run by test_history.py): panel.js asks /_review/history when you
// scroll up near the top or click "Earlier messages", adds the page above the chat in the chat's own
// colours with "from transcript", keeps what you look at in place, and ends at "Start of history".
// The /_review API is mocked. Exits 1 on a failure.
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");
const WEB = path.join(__dirname, "..", "web");

// as the server serves an agent page: panel.js calls tab_alert.js's diraiTabAlert on every render
const PAGE = `<html><body><h1>A</h1><script src="/_review/tab_alert.js"></script><script src="/_review/panel.js" data-agent="a"></script></body></html>`;
const thread = [];
for (let i = 0; i < 12; i++)
  thread.push({role: "user", time: "2026-12-30 10:" + String(10 + i) + ":00", text: "recent q" + i},
              {role: "claude", time: "2026-12-30 10:" + String(10 + i) + ":30", text: "recent r" + i});
const state = () => ({status: "read", thread, denials: [], models: ["opus"], model: "opus", auto_compact_choices: [0],
                      auto_compact: 0, ui: 1, notes: []});
const turn = i => Object.assign({t: 1e9 + i, time: "2026-11-01 09:00:" + String(i).padStart(2, "0"), you: "old q" + i, kind: "owner",
                    reply: "old r" + i, reply_time: "2026-11-01 09:01:00", shown: false},
  // one with a selection, one with sticky notes (claude_run.owner_message): folded, as in the chat
  i === 7 ? {selection: {text: "the selected line", heading: "Fit results", lines: [3, 3]}} : {},
  i === 8 ? {you: "", notes: [{n: 2, text: "noted text", note: "fix it"}]} : {});
const asked = [];

let failed = 0;
const check = (ok, what) => { console.log((ok ? "ok   " : "FAIL ") + what); if (!ok) failed++; };

(async () => {
  const browser = await chromium.launch(fs.existsSync("/opt/pw-browsers/chromium") ? {executablePath: "/opt/pw-browsers/chromium"} : {});
  const page = await browser.newPage({viewport: {width: 1000, height: 700}});
  const errors = [];
  page.on("pageerror", e => e.message === "Failed to fetch" || errors.push(e.message));
  await page.route("**/*", r => {
    const u = new URL(r.request().url()), json = o => r.fulfill({contentType: "application/json", body: JSON.stringify(o)});
    if (u.pathname === "/") return r.fulfill({contentType: "text/html; charset=utf-8", body: PAGE});
    const js = u.pathname.match(/^\/_review\/(panel|tab_alert)\.js$/);
    if (js) return r.fulfill({contentType: "text/javascript; charset=utf-8", body: fs.readFileSync(path.join(WEB, js[1] + ".js"), "utf8")});
    if (u.pathname === "/_review/state") return json(state());
    if (u.pathname === "/_review/history") {
      const before = u.searchParams.get("before");
      asked.push(before);
      // two pages: 20 turns before the thread, then the last 5
      return json(before === null ? {turns: [...Array(20).keys()].map(i => turn(i + 5)), more: true, before: 1e9 + 5}
                                  : {turns: [...Array(5).keys()].map(turn), more: false, before: 1e9});
    }
    return r.abort();
  });
  await page.goto("http://dirai.test/");
  await page.click("#rv-btn");
  await page.waitForSelector("#rv-thread .rv-msg").catch(e => {   // say why: the page's errors
    console.log("page errors: " + errors.join("; "));
    throw e;
  });
  check(asked.length === 0, "opening the panel asks for nothing");
  check(await page.isVisible("[data-older]"), "an Earlier messages button at the top");
  // scroll up to the top: the first page comes, above the chat, and what was at the top stays in view
  const firstRecent = () => page.evaluate(() => {
    const box = document.getElementById("rv-thread"), m = [...box.querySelectorAll(".rv-msg")].find(e => e.textContent.includes("recent q0"));
    return Math.round(m.getBoundingClientRect().top - box.getBoundingClientRect().top);
  });
  await page.evaluate(() => { const b = document.getElementById("rv-thread"); b.scrollTop = 50; b.scrollTop = 0; });
  await page.waitForFunction(() => document.querySelectorAll("#rv-thread .rv-msg").length > 24 + 30);
  const at = await firstRecent();
  check(at > 0 && at < 300, "the message that was at the top stays in view: " + at);
  check(asked[0] === null, "the first page is the one before the chat (no before=)");
  const old = await page.evaluate(() => [...document.querySelectorAll("#rv-older .rv-msg")].map(e => [e.className, e.querySelector(".rv-meta").textContent]));
  check(old.length === 40 && old[0][0] === "rv-msg rv-user" && old[1][0] === "rv-msg rv-claude", "20 turns, as your message and the reply: " + old.length);
  check(old.every(x => x[1].includes("from transcript")), "each tagged from transcript");
  const bg = await page.evaluate(() => ["#rv-older .rv-user", "#rv-thread > .rv-user"]
    .map(s => getComputedStyle(document.querySelector(s)).backgroundColor));
  check(bg[0] === bg[1], "the same colour as the chat: " + bg.join(" vs "));
  const folded = await page.evaluate(() => [...document.querySelectorAll("#rv-older .rv-user details.rv-sel")]
    .map(d => [d.open, d.querySelector("summary").textContent, d.closest(".rv-msg").textContent]));
  check(folded.length === 2 && folded.every(f => !f[0]), "a selection and notes, folded: " + folded.length);
  check(folded.length === 2 && folded[0][1].includes('Selected text (1 line) · near "Fit results" · line 3') &&
        folded[0][2].includes("old q7") && folded[1][1].includes("Sticky note 2"), "as the chat shows them: " + JSON.stringify(folded));
  // click for the next page: the last 5, then the start of history
  await page.click("[data-older]");
  // wait for the page itself (the "↑ older" divider is already there and matches .rv-seam.rv-meta)
  await page.waitForFunction(() => document.querySelector("#rv-older").textContent.includes("Start of history"), null, {timeout: 10000})
    .catch(() => {});
  check(asked[1] === String(1e9 + 5), "the next page starts before the oldest turn shown: " + asked[1]);
  check(await page.evaluate(() => document.querySelector("#rv-older").textContent.includes("Start of history")), "Start of history at the end");
  check(await page.evaluate(() => document.querySelectorAll("#rv-older .rv-msg").length) === 50, "all 25 turns shown");
  check(!(await page.isVisible("[data-older]")), "no button once nothing is left");
  check(!errors.length, "no page errors: " + errors.join("; "));
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
