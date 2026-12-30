// Pictures of the 3D models page in both languages, wide and on a phone, with each entry open. Fails on a page error or a model that does not load.
// node scripts/pages.mjs <site clone> <base url> <out folder> <entry>...
import { createRequire } from "node:module"; import fs from "node:fs";
const [, , site, url, out, ...names] = process.argv;
const { chromium } = createRequire(site + "/package.json")("@playwright/test");
const b = await chromium.launch({ channel: "chrome", args: ["--ignore-gpu-blocklist"] }); if (!/[\\/](shots|live)$/.test(out)) throw new Error("the output folder is emptied first, so it must be named shots or live"); if (fs.existsSync(out) && fs.readdirSync(out).some((f) => !/^(en|zh)-\d-.*\.png$/.test(f))) throw new Error("the output folder holds other files"); fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(out, { recursive: true });
const bad = [], main = names.find((n) => n.endsWith("_Assembly")) ?? names[0];
await Promise.all([["en", "/project/3d-models/"], ["zh", "/zh/project/3d-models/"]].map(async ([lang, path]) => {
  const p = await b.newPage({ viewport: { width: 1400, height: 1150 }, reducedMotion: "no-preference", colorScheme: "light" });
  p.on("pageerror", (e) => bad.push(`${lang}: ${e.message}`)); p.on("response", (r) => r.status() >= 400 && r.url().startsWith(url) && bad.push(`${lang}: ${r.status()} ${r.url()}`));
  const open = async (n) => {
    await p.getByRole("button", { name: new RegExp(`^${n}(\\.STL)?$`, "i") }).first().click({ timeout: 10000 });
    await p.locator(".cad-viewer[data-status=ready]").waitFor({ timeout: 60000 });
  };
  await p.goto(url + path, { waitUntil: "networkidle" });
  for (const n of [main, ...names.filter((x) => x !== main)]) {
    await open(n);
    if (n === main) {
      if (n.endsWith("_Assembly")) {
        // It opens apart, plays by itself and ends together.
        if (await p.locator(".cad-viewer").getAttribute("data-motion") !== "playing") bad.push(`${lang}: ${n} does not play by itself`);
        await p.screenshot({ path: `${out}/${lang}-1-start.png` });
      }
      if (n.endsWith("_Assembly")) await p.locator(".cad-viewer[data-motion=assembled]").waitFor({ timeout: 60000 });
      await p.screenshot({ path: `${out}/${lang}-2-main.png`, fullPage: true });
      await p.setViewportSize({ width: 390, height: 844 }); await p.waitForTimeout(500); await p.screenshot({ path: `${out}/${lang}-3-phone.png`, fullPage: true }); await p.setViewportSize({ width: 1400, height: 1150 });
    } else await p.locator(".cad-viewer").screenshot({ path: `${out}/${lang}-4-${n}.png` });
  }
  console.log(lang, names.length, "entries open");
}));
await b.close(); if (bad.length) { console.error([...new Set(bad)].join("\n")); process.exit(1); }
