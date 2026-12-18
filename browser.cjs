const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const fs = require("node:fs");
async function verify() {
  fs.mkdirSync(".local", { recursive: true });
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH,
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 900 },
    });
    page.setDefaultTimeout(10000);
    await page.goto(process.env.DEMO_URL || "http://127.0.0.1:8098");
    await page.waitForSelector(".metrics");
    await page.screenshot({ path: ".local/home.png" });
    await page.locator(".examples button").first().click();
    await page.waitForSelector("details");
    await page.locator("summary").click();
    assert.match(await page.locator(".answer").innerText(), /288.*|288/);
    await page.screenshot({ path: ".local/answer.png" });
    await page.locator("article .link").click();
    await page.locator("[type=checkbox]").check();
    assert.equal(await page.locator("tbody tr").count(), 2);
    await page.locator("nav button").last().click();
    await page.waitForSelector(".rule");
    assert.equal(await page.locator(".rule").count(), 8);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.reload();
    await page.waitForSelector(".examples");
    await page.screenshot({ path: ".local/mobile.png" });
    assert.equal(await page.evaluate(() => document.body.scrollWidth), 390);
    console.log("Browser checks passed");
  } finally {
    await browser.close();
  }
}
verify();
