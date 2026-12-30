// Frames of the assembly animation as the website plays it.
// node scripts/gif.mjs <site clone> <base url> <Assembly name> <out folder>      then: python scripts/gif.py <out folder> <file.gif>
import { createRequire } from "node:module"; import fs from "node:fs";
const [, , site, url, model, out] = process.argv, FPS = 20, TALL = 700;
const { chromium } = createRequire(site + "/package.json")("@playwright/test");
const b = await chromium.launch({ channel: "chrome", args: ["--ignore-gpu-blocklist"] });
const p = await b.newPage({ viewport: { width: 1280, height: 1100 }, deviceScaleFactor: 2, reducedMotion: "no-preference", colorScheme: "light" });
// A clock that this script moves by hand, so that no frame is dropped.
await p.addInitScript(() => {
  const raf = requestAnimationFrame.bind(window), caf = cancelAnimationFrame.bind(window), now = performance.now.bind(performance);
  let t = null, q = new Map(), n = 1e9;
  window.__hold = () => { t = now(); };
  performance.now = () => t ?? now();
  window.requestAnimationFrame = (f) => { if (t === null) return raf(f); q.set(++n, f); return n; };
  window.cancelAnimationFrame = (i) => { q.delete(i); caf(i); };
  window.__tick = (ms) => { t += ms; const r = [...q.values()]; q.clear(); r.forEach((f) => f(t)); };
});
await p.goto(url + "/project/3d-models/", { waitUntil: "domcontentloaded" });
await p.evaluate(() => document.documentElement.setAttribute("data-theme", "light"));
await p.getByRole("button", { name: model, exact: true }).click();
await p.locator(".cad-viewer[data-status=ready][data-motion=assembled]").waitFor({ timeout: 60000 });
await p.locator(".cad-viewer").scrollIntoViewIfNeeded();
// Without the grid and the axes, which only help to measure.
await p.evaluate(() => { for (const c of ["axes", "axes0", "grid"]) document.querySelector(`.cad-viewer input.tcv_button_${c}`).click(); });
await p.evaluate((h) => { const v = document.querySelector(".cad-viewer"); v.style.flex = "none"; v.style.height = h + "px"; v.parentElement.style.height = h + 180 + "px"; }, TALL);
await p.waitForTimeout(600);
const wheel = () => p.evaluate(() => { const c = document.querySelector(".cad-viewer canvas"), r = c.getBoundingClientRect(); c.dispatchEvent(new WheelEvent("wheel", { deltaY: 100, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2, bubbles: true, cancelable: true })); });
const shot = (ms) => p.evaluate((ms) => {
  if (ms) window.__tick(ms);
  const c = document.querySelector(".cad-viewer canvas"), d = document.createElement("canvas"); d.width = c.width; d.height = c.height;
  const x = d.getContext("2d", { willReadFrequently: true }); x.fillStyle = "#fff"; x.fillRect(0, 0, d.width, d.height); x.drawImage(c, 0, 0);
  const a = new Uint32Array(x.getImageData(0, 0, d.width, d.height).data.buffer), at = (i, j) => a[j * d.width + i], bg = at(3, 3); let cut = false;
  for (let i = 0; i < d.width; i++) if (at(i, 2) !== bg || at(i, d.height - 3) !== bg) cut = true;
  for (let j = 0; j < d.height; j++) if (at(2, j) !== bg || at(d.width - 3, j) !== bg) cut = true;
  // The axis cross in this corner is not a part. No part may reach it, or it would be painted over.
  const C = 200; for (let i = 0; i < C; i++) if (at(i, d.height - C) !== bg || at(C, d.height - 1 - i) !== bg) cut = true;
  x.fillRect(0, d.height - C, C, C);
  return { cut, motion: document.querySelector(".cad-viewer[data-motion]").dataset.motion, url: d.toDataURL("image/png") };
}, ms);
// Step back until no part touches the edge in any frame. The whole way is played each time.
await p.evaluate(() => window.__hold());
for (let far = 0; ; far++) {
  if (far > 14) throw new Error("the parts do not fit");
  await wheel(); await wheel(); await p.evaluate(() => { for (let i = 0; i < 5; i++) window.__tick(16); });
  await p.getByRole("button", { name: "Replay", exact: true }).click();
  const frames = []; let cut = false;
  while (frames.length < 600) { const s = await shot(1000 / FPS); frames.push(s.url); if (s.cut) { cut = true; break; } if (s.motion !== "playing") break; }
  if (cut) continue;
  if (frames.length < 20 || frames.length >= 600) throw new Error(frames.length + " frames, not an animation");
  if (!/[\\/](frames)$/.test(out)) throw new Error("the output folder is emptied first, so it must be named frames"); if (fs.existsSync(out) && fs.readdirSync(out).some((f) => !/^\d{4}\.png$/.test(f))) throw new Error("the output folder holds other files"); fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(out, { recursive: true });
  frames.forEach((f, i) => fs.writeFileSync(`${out}/${String(i).padStart(4, "0")}.png`, Buffer.from(f.split(",")[1], "base64")));
  console.log(frames.length, "frames,", 2 * (far + 1), "steps back"); break;
}
await b.close();
