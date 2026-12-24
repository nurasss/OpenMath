const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(12000);
    page.on("pageerror", console.error);
    page.on("console", (m) => console.log(m.text()));
    await page.goto("http://127.0.0.1:8766");
    const click = (id) => page.click("#" + id);
    await page.getByText("6000 мм²", { exact: true }).waitFor();
    await click("run");
    await page.waitForSelector("#history button");
    const length = page.locator("#rows input").nth(1);
    await length.fill("0,15 м");
    await page.getByText("7500 мм²", { exact: true }).waitFor();
    await click("run");
    await page.waitForSelector("#history button:nth-child(2)");
    await click("history button");
    await click("repeat");
    console.log(await page.innerText("#report"));
    await click("offer");
    await page.waitForTimeout(300);
    console.log(await page.innerText("#message"));
    await page.getByText("Отклонить").click();
    await page.getByText("Отклонено · 0 mm").waitFor();
    await page.keyboard.press("Escape");
    await click("series");
    const download = page.waitForEvent("download");
    await click("backup");
    const path = await (await download).path();
    await length.fill("12 с");
    await page.waitForFunction(
      () => document.querySelectorAll(".error").length >= 2,
    );
    if (await page.isEnabled("#run")) throw Error("N01");
    page.on("dialog", (d) => d.accept());
    await page.setInputFiles("#restore", path);
    await page.getByText("7500 мм²", { exact: true }).waitFor();
    console.log(browser.version());
    const times = await page.evaluate(() => {
      const points = Array.from({ length: 100000 }, (_, i) => [
        i,
        Math.sin(i / 1000),
      ]);
      return Array.from({ length: 33 }, () => {
        const a = performance.now();
        plot(points, "s", "mm");
        document
          .querySelector("canvas")
          .getContext("2d")
          .getImageData(0, 0, 1, 1);
        return performance.now() - a;
      });
    });
    console.log("plot p95 ms", times.slice(3).sort((a, b) => a - b)[28]);
    for (const lang of ["kk", "en", "ru"]) {
      await page.selectOption("#locale", lang);
      await page.waitForSelector("html[lang=" + lang + "]");
      await page.getByText("7500 мм²", { exact: true }).waitFor();
    }
    await page.setInputFiles("#csv", "qa/series.csv");
    await page.locator("#axes").filter({ hasText: "n = 5" }).waitFor();
    await click("review");
    for (const label of [
      "Новая ревизия",
      "На проверку",
      "Утвердить",
      "Опубликовать",
    ]) {
      await page.getByRole("button", { name: label, exact: true }).click();
    }
    await page.getByText("#1 · Опубликовано").waitFor();
    await page.keyboard.press("Escape");
    await click("outbox");
    await page.locator("#vbody pre").first().waitFor();
    await page.keyboard.press("Escape");
    await page.setInputFiles("#bodyfile", "qa/BodyMetrics.json");
    await page.locator("#bodyinfo button").click();
    await page.getByText("60000 mm³", { exact: true }).waitFor();
    console.log("OK");
  } finally {
    await browser.close();
  }
})();
