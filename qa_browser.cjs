const engine = require("playwright")[process.env.BROWSER || "chromium"];
const { spawn } = require("node:child_process");
const { mkdtempSync, rmSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join } = require("node:path");
const { once } = require("node:events");
const assert = require("node:assert/strict");

async function check(browser, lang, scale) {
  const dir = mkdtempSync(join(tmpdir(), "openmath-qa-"));
  const server = spawn("python3", ["app.py", "--data", dir, "--port", "8877"], {
    cwd: __dirname,
    stdio: ["ignore", "pipe", "inherit"],
  });
  const exit = once(server, "exit");
  try {
    await Promise.race([
      once(server.stdout, "data"),
      exit.then(() => {
        throw Error("Server failed");
      }),
    ]);
    const page = await browser.newPage({
      viewport: { width: 1920 / scale, height: 1080 / scale },
      deviceScaleFactor: scale,
      timezoneId: "UTC",
    });
    page.setDefaultTimeout(6000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto("http://127.0.0.1:8877");
    const press = (key) => page.keyboard.press(key);
    async function tab(selector, reverse = false) {
      for (let i = 0; i < 80; i++) {
        if (
          await page.evaluate(
            (s) => document.activeElement.matches(s),
            selector,
          )
        ) {
          const visible = await page.evaluate(() => {
            const el = document.activeElement,
              r = el.getBoundingClientRect();
            return (
              r.bottom > 0 &&
              r.top < innerHeight &&
              r.right > 0 &&
              r.left < innerWidth &&
              getComputedStyle(el).outlineStyle !== "none"
            );
          });
          assert(visible, "Focus not visible " + selector);
          return;
        }
        await press(reverse ? "Shift+Tab" : "Tab");
      }
      throw Error("Cannot tab to " + selector);
    }
    const enter = async (s, reverse = false) => {
      await tab(s, reverse);
      await press("Enter");
    };
    const text = (t) => page.getByText(t, { exact: true }).first().waitFor();
    const length = "#rows tr:first-child td:nth-child(2) input";
    async function type(s, v) {
      await tab(s);
      await press("Control+a");
      await page.keyboard.insertText(v);
    }
    await text("6000 мм²");
    if (process.env.AXE && lang === "ru" && scale === 1) {
      const source = require("node:fs").readFileSync(process.env.AXE, "utf8");
      await page.evaluate(source);
      const issues = await page.evaluate(async () =>
        (
          await axe.run(document, {
            runOnly: {
              type: "tag",
              values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"],
            },
          })
        ).violations.map((v) => [v.id, v.nodes.map((n) => n.target)]),
      );
      console.log("axe", JSON.stringify(issues));
      assert.deepEqual(issues, []);
    }
    await tab("#locale");
    if (lang !== "ru") {
      await press(lang === "kk" ? "ArrowDown" : "End");
      await page.waitForSelector("html[lang=" + lang + "]");
      await text("6000 мм²");
    }
    assert.equal(await page.evaluate(() => devicePixelRatio), scale);
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    assert.deepEqual(
      await page.evaluate(() =>
        [...document.querySelectorAll("input,select,button")]
          .filter(
            (e) =>
              !(
                e.labels?.length ||
                e.getAttribute("aria-label") ||
                e.textContent.trim()
              ),
          )
          .map((e) => e.id),
      ),
      [],
    );
    await type("#rows tr:nth-child(4) td:first-child input", "ӘҒҚҢӨҰҮҺІ");
    await type(length, "12 см");
    await text("120 мм");
    await page.waitForSelector("#run:enabled");
    await enter("#run", true);
    await page.waitForSelector("#history button");
    await type(length, "0,15 м");
    await text("7500 мм²");
    await enter("#run", true);
    await page.waitForSelector("#history button:nth-child(2)");
    const state = await (
      await page.request.get("http://127.0.0.1:8877/state")
    ).json();
    assert.equal(state.cells[3].name, "ӘҒҚҢӨҰҮҺІ");
    const date = await page.evaluate(
      (d) =>
        new Date(d).toLocaleString(document.documentElement.lang, {
          timeZone: "Asia/Almaty",
          dateStyle: "short",
          timeStyle: "medium",
        }),
      state.runs[1].date,
    );
    assert((await page.textContent("#history")).includes(date));
    await enter("#history button:first-child");
    await enter("#repeat");
    await text({ ru: "Совпадает", kk: "Сәйкес", en: "Match" }[lang]);
    await enter("#offer");
    await page.getByText(/→ 150 mm/).waitFor();
    await enter("#message button:nth-of-type(2)");
    await text({ru:"Отклонено",kk:"Қабылданбады",en:"Rejected"}[lang] + " · 0 mm");
    await press("Escape");
    await type(length, "12 с");
    await page.waitForFunction(
      () => document.querySelectorAll(".error").length >= 2,
    );
    assert(await page.isDisabled("#run"));
    assert.deepEqual(errors, []);
    console.log("PASS", lang, scale * 100 + "%");
    await page.close();
  } finally {
    server.kill();
    await exit;
    rmSync(dir, { recursive: true, force: true });
  }
}

(async () => {
  const browser = await engine.launch({ executablePath: process.env.CHROME });
  try {
    console.log(browser.version());
    for (const scale of [1, 2])
      for (const lang of ["ru", "kk", "en"]) await check(browser, lang, scale);
  } finally {
    await browser.close();
  }
})();
