// Cross-browser smoke test: Chromium, Firefox and WebKit (Safari's engine), light/dark, desktop/mobile.
// Checks every page loads, has no JS errors or sideways scroll, and that tabs, the theme toggle and the
// sign-in form work. Run against a running web server:
//   npx -y playwright@1 install chromium firefox webkit   (once)
//   BASE=http://localhost:3000 OUT=/tmp/xb node e2e/cross-browser.cjs
const { chromium, firefox, webkit } = require("playwright");
const BASE = process.env.BASE || "http://127.0.0.1:3100";
const OUT = process.env.OUT || require("os").tmpdir();
const engines = { chromium, firefox, webkit };
(async () => {
  const report = [];
  for (const [name, type] of Object.entries(engines)) {
    const browser = await type.launch();
    for (const theme of ["dark", "light"]) {
      for (const vp of [{ w: 1280, h: 800, tag: "desktop" }, { w: 390, h: 844, tag: "mobile" }]) {
        const ctx = await browser.newContext({ viewport: { width: vp.w, height: vp.h }, colorScheme: theme, reducedMotion: "no-preference" });
        await ctx.addInitScript((t) => { try { localStorage.setItem("hephaestus-theme", t); } catch {} }, theme);
        const page = await ctx.newPage();
        const errors = [];
        page.on("pageerror", (e) => errors.push("pageerror: " + e.message));
        page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource|ECONNREFUSED|500 \(Internal/.test(m.text())) errors.push("console: " + m.text().slice(0, 160)); });
        for (const path of ["/welcome", "/login", "/forgot-password"]) {
          const res = await page.goto(BASE + path, { waitUntil: "load" });
          await page.waitForTimeout(2500);
          const info = await page.evaluate(() => ({
            theme: document.documentElement.dataset.theme,
            font: getComputedStyle(document.body).fontFamily.split(",")[0],
            bodyBg: getComputedStyle(document.body).backgroundColor,
            overflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
            h1: document.querySelector("h1")?.textContent?.slice(0, 40),
          }));
          const file = `${OUT}/${name}-${theme}-${vp.tag}${path.replace(/\//g, "_")}.png`;
          await page.screenshot({ path: file });
          report.push({ engine: name, theme, vp: vp.tag, path, status: res.status(), ...info });
        }
        // interactions (desktop only, once per theme)
        if (vp.tag === "desktop") {
          await page.goto(BASE + "/welcome", { waitUntil: "load" });
          await page.getByRole("tab", { name: "Defense and public sector" }).click();
          await page.waitForTimeout(600);
          const tabOk = await page.getByRole("heading", { name: "Agents that stay inside your network" }).isVisible();
          await page.getByRole("tab", { name: "Defense and public sector" }).press("ArrowRight");
          await page.waitForTimeout(500);
          const keyOk = await page.getByRole("heading", { name: /second pair of eyes/ }).isVisible();
          await page.locator("#industries").screenshot({ path: `${OUT}/${name}-${theme}-industries.png` });
          await page.locator("#how").scrollIntoViewIfNeeded(); await page.mouse.wheel(0, 1400); await page.waitForTimeout(1200);
          await page.screenshot({ path: `${OUT}/${name}-${theme}-story.png` });
          const toggle = page.getByRole("button", { name: /Switch to (light|dark) theme/ }).first();
          await toggle.click(); await page.waitForTimeout(300);
          const switched = await page.evaluate(() => document.documentElement.dataset.theme);
          await page.goto(BASE + "/login", { waitUntil: "load" });
          await page.getByLabel("Work email").fill("someone@aavya.com");
          const floated = await page.evaluate(() => getComputedStyle(document.querySelector("label[for=email]")).transform);
          await page.getByRole("button", { name: "Create an account" }).click(); await page.waitForTimeout(600);
          const nameShown = await page.getByLabel("Name").isVisible();
          report.push({ engine: name, theme, interactions: { tabOk, keyOk, switchedTo: switched, labelFloats: floated !== "none", nameShown } });
        }
        if (errors.length) report.push({ engine: name, theme, vp: vp.tag, errors: [...new Set(errors)] });
        await ctx.close();
      }
    }
    await browser.close();
  }
  console.log(JSON.stringify(report, null, 0).replace(/},{/g, "},\n{"));
})().catch((e) => { console.error("FAILED", e); process.exit(1); });
