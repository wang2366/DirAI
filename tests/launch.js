// Starts the chromium the browser tests use: $PW_CHROMIUM when set (CI sets it to the runner's own
// Google Chrome, so nothing is downloaded), else /opt/pw-browsers/chromium when present, else
// Playwright's own download.
const fs = require("fs");
const { chromium } = require("playwright");

module.exports = function launch() {
  const exe = process.env.PW_CHROMIUM || (fs.existsSync("/opt/pw-browsers/chromium") ? "/opt/pw-browsers/chromium" : "");
  return chromium.launch(exe ? {executablePath: exe} : {});
};
