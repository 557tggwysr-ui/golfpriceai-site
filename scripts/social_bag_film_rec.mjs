// Build Your Bag beat film, the recording half (John, 4 Dec 2026: "bigger and better, selecting clubs and
// screen changes on the beat of the track"). Opens build-your-bag.html on a phone-sized screen and, for each
// pick (a bag, driver, irons, wedge, putter, balls), saves two stills: the pick grid with the tap point (A)
// and the bag graphic and running total after the tap (B). scripts/social_bag_film.py puts them on the beat.
//
//   node scripts/social_bag_film_rec.mjs <url> <out-folder>
// Writes <out>/A<k>.png, <out>/B<k>.png, <out>/B_start.png and <out>/meta.json.
import fs from 'node:fs';
import path from 'node:path';
import puppeteer from 'puppeteer-core';

const [url0, out] = process.argv.slice(2);
const SITE = process.env.SHOPPER_SITE || '';
const url = SITE ? url0.replace('https://golfpriceai.com', SITE) : url0;
const CHROME = process.env.CHROME_PATH || ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].find((p) => fs.existsSync(p));
fs.mkdirSync(out, { recursive: true });
const browser = await puppeteer.launch({ executablePath: CHROME, args: ['--no-sandbox', '--hide-scrollbars'] });
const page = await browser.newPage();
await page.setViewport({ width: 390, height: 845, deviceScaleFactor: 2.5, isMobile: true, hasTouch: true });
await page.setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1 GolfPriceAI-video');
await page.evaluateOnNewDocument(() => {
  try { localStorage.setItem('golfpriceai_cookie_consent', 'declined'); localStorage.removeItem('golfpriceai-bag-builder'); } catch (e) { /* fine */ }
});
await page.goto(url, { waitUntil: 'networkidle2', timeout: 60000 });
await page.addStyleTag({ content: 'html{scroll-behavior:auto!important} .gp-cookie,.gp-toast,[class*="popup"],[class*="modal"]{display:none!important} .ab-club{animation:none!important}' });
await page.waitForSelector('#bag-picker-grid [data-id]', { timeout: 30000 });

// House rule: never name retailers in marketing; shop names become "a UK retailer" in the recording only.
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
let names = [];
try { names = [...fs.readFileSync(path.join(ROOT, 'scripts', 'price_pages.py'), 'utf8').matchAll(/"awin-[a-z0-9-]+":\s*"([^"]+)"/g)].map((m) => m[1]); } catch (e) { /* fine */ }
names = [...new Set(names.concat(['Clickgolf', 'Click Golf', 'Affordable Golf', 'Major Golf Direct', 'Scottsdale Golf', 'Clarkes Golf', 'PAYNTR Golf']))].sort((a, b) => b.length - a.length);
const clean = () => page.evaluate((list) => {
  const rx = new RegExp('\\b(' + list.map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|') + ')\\b', 'g');
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); const ns = [];
  while (w.nextNode()) ns.push(w.currentNode);
  for (const n of ns) { if (rx.test(n.nodeValue)) n.nodeValue = n.nodeValue.replace(rx, 'a UK retailer'); rx.lastIndex = 0; }
}, names);

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const shot = async (name) => { await clean(); await wait(350); await page.screenshot({ path: path.join(out, name) }); };
const scrollToSel = (sel, frac) => page.evaluate((s, f) => {
  const e = document.querySelector(s); if (!e) return false;
  window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 845 * f); return true;
}, sel, frac);
const total = () => page.evaluate(() => { const e = document.querySelector('#arsenal-bag .ab-total'); return e ? e.textContent.replace('Total', '').trim() : ''; });
const bagShot = async (name) => { await scrollToSel('#arsenal-bag', 0.1); await wait(500); await shot(name); };

await bagShot('B_start.png');
// The bag to build (1 Jan 2027): kit people search for by name (John: "we need to name products more often"). The
// cheapest listing in stock is picked by what it's called, so the total is real on the day it's recorded.
const picks = [
  { label: 'Bag', show: 'TaylorMade FlexTech bag', q: 'FlexTech', search: '#bag-search', grid: '#bag-picker-grid', want: /^taylormade.*flextech.*stand bag/i, not: /waterproof|crossover|superlite|storm|junior/i },
  { label: 'Driver', show: 'PING G440 Max driver', q: 'G440 Max', search: '#club-search', tabs: '#club-tabs', tab: 'driver', grid: '#club-grid', want: /g440 max golf driver$/i },
  { label: 'Irons', show: 'Callaway Apex Ai200 irons', q: 'Apex Ai200 Golf Irons', search: '#club-search', tabs: '#club-tabs', tab: 'irons', grid: '#club-grid', want: /apex ai200 golf irons/i, not: /left|single/i },
  { label: 'Putter', show: 'Odyssey Ai-Dual #7 putter', q: 'Ai-Dual', search: '#club-search', tabs: '#club-tabs', tab: 'putter', grid: '#club-grid', want: /ai-dual.*#7/i, not: /left/i },
  { label: 'GPS', show: 'Shot Scope H4', q: 'Shot Scope H4', search: '#accessory-search', tabs: '#accessory-tabs', tab: 'rangefinder', grid: '#accessory-grid', want: /shot scope h4/i, not: /charger/i },
  { label: 'Balls', show: 'Titleist Pro V1, one dozen', q: 'Pro V1 Golf Balls', search: '#accessory-search', tabs: '#accessory-tabs', tab: 'ball', grid: '#accessory-grid', want: /pro v1 golf balls/i, not: /3-ball|recycled|grade|yellow|6-ball|half/i },
];
const meta = { picks: [], day: new Date().toLocaleDateString('en-GB', { timeZone: 'Europe/London', day: 'numeric', month: 'long', year: 'numeric' }) };
for (let k = 0; k < picks.length; k++) {
  const p = picks[k];
  if (p.tab) {
    await page.evaluate((t, key) => { const b = document.querySelector(`${t} [data-tab="${key}"]`); if (b) b.click(); }, p.tabs, p.tab);
    await wait(400);
  }
  await page.evaluate((s, q) => { const e = document.querySelector(s); e.value = q; e.dispatchEvent(new Event('input', { bubbles: true })); }, p.search, p.q);
  await wait(700);
  const ids = await page.evaluate((g, want, not) => {
    const ok = [...document.querySelectorAll(`${g} .pick-card`)].map((c) => ({ n: c.querySelector('h4').textContent.trim(), p: parseFloat(c.querySelector('.pick-price').textContent.replace(/[£,]/g, '')), i: c.querySelector('img') && !/\.svg$/.test(c.querySelector('img').src), id: c.querySelector('[data-id]').getAttribute('data-id') }))
      .filter((c) => c.i && new RegExp(want, 'i').test(c.n) && !(not && new RegExp(not, 'i').test(c.n))).sort((a, b) => a.p - b.p);
    return ok.filter((c) => c.p <= ok[0].p * 1.0001).concat(ok.filter((c) => c.p > ok[0].p * 1.0001)).slice(0, 8).map((c) => c.id);
  }, p.grid, p.want.source, p.not ? p.not.source : null);
  // the cheapest one whose photo loads: a shot without it is a grey box
  let id = null;
  for (const i of ids) {
    const ok = await page.evaluate((g, x) => new Promise((done) => { const im = document.querySelector(`${g} [data-id="${x}"]`).closest('.pick-card').querySelector('img'); im.loading = 'eager'; const t = new Image(); t.referrerPolicy = 'no-referrer'; t.onload = () => done(t.naturalWidth > 50); t.onerror = () => done(false); setTimeout(() => done(false), 9000); t.src = im.src; }), p.grid, i);
    if (ok) { id = i; break; }
  }
  if (!id) { console.error('nothing to pick for', p.label); process.exitCode = 1; continue; }
  const sel = `${p.grid} [data-id="${id}"]`;
  await page.evaluate((s) => { const e = document.querySelector(s).closest('.pick-card'); window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 845 * 0.12); }, sel);
  // the product photo has to be there, or the shot is a grey box
  await page.waitForFunction((s) => { const i = document.querySelector(s).closest('.pick-card').querySelector('img'); return i.complete && i.naturalWidth > 50; }, { timeout: 15000 }, sel).catch(() => console.error('no photo for', p.label));
  await wait(500);
  const box = await page.evaluate((s) => { const c = document.querySelector(s).closest('.pick-card').getBoundingClientRect(), r = document.querySelector(s).getBoundingClientRect(); return { card: [c.left / 390, c.top / 845, c.width / 390, c.height / 845], tap: [(r.left + r.width / 2) / 390, (r.top + r.height / 2) / 845] }; }, sel);
  const info = await page.evaluate((s) => { const c = document.querySelector(s).closest('.pick-card'); return { name: c.querySelector('h4').textContent.trim(), price: c.querySelector('.pick-price').textContent.trim() }; }, sel);
  await shot(`A${k}.png`);
  await page.click(sel);
  await wait(600);
  await bagShot(`B${k}.png`);
  meta.picks.push({ label: p.label, show: p.show, ...info, ...box, total: await total() });
}
fs.writeFileSync(path.join(out, 'meta.json'), JSON.stringify(meta, null, 1));
console.log(JSON.stringify(meta));
await browser.close();
