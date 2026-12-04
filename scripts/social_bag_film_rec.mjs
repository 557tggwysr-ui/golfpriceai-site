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
const picks = [
  { label: 'Pick a bag', grid: '#bag-picker-grid' },
  { label: 'Driver', tabs: '#club-tabs', tab: 'driver', grid: '#club-grid' },
  { label: 'Irons', tabs: '#club-tabs', tab: 'irons', grid: '#club-grid', prefer: /set|4-p|5-p|5-pw|4-pw/i },
  { label: 'Wedges', tabs: '#club-tabs', tab: 'wedge', grid: '#club-grid', prefer: /vokey|cleveland|rtx|callaway|ping|mizuno|titleist|taylormade/i, q: 'Cleveland', search: '#club-search' },
  { label: 'Putter', tabs: '#club-tabs', tab: 'putter', grid: '#club-grid' },
  { label: 'Balls', tabs: '#accessory-tabs', tab: 'ball', grid: '#accessory-grid', prefer: /pro ?v1|chrome soft|tour soft|tp5|z-star|tour b/i },
];
const meta = { picks: [] };
for (let k = 0; k < picks.length; k++) {
  const p = picks[k];
  if (p.tab) {
    await page.evaluate((t, key) => { const b = document.querySelector(`${t} [data-tab="${key}"]`); if (b) b.click(); }, p.tabs, p.tab);
    await wait(400);
  }
  // the card to pick: an iron set where there is one, otherwise the first quick pick with a photo
  const choose = () => page.evaluate((g, prefer) => {
    const cards = [...document.querySelectorAll(`${g} .pick-card`)];
    const rx = prefer ? new RegExp(prefer, 'i') : null;
    const bad = /junior|youth|practice|foam|training|golfer height|titlesit|left hand|\bLH\b|ladies|women|kids/i;
    const ok = (c) => c.querySelector('img') && !c.classList.contains('selected') && !bad.test(c.querySelector('h4').textContent);
    const c = (rx && cards.find((c) => ok(c) && rx.test(c.querySelector('h4').textContent))) || cards.find(ok);
    return c ? c.querySelector('[data-id]').getAttribute('data-id') : null;
  }, p.grid, p.prefer ? p.prefer.source : null);
  let id = await choose();
  if (p.q) {  // quick picks can be all junior clubs: search for a proper one instead
    await page.evaluate((s, q) => { const e = document.querySelector(s); e.value = q; e.dispatchEvent(new Event('input', { bubbles: true })); }, p.search, p.q);
    await wait(600);
    id = (await choose()) || id;
  }
  if (!id) { console.error('nothing to pick for', p.label); continue; }
  const sel = `${p.grid} [data-id="${id}"]`;
  await page.evaluate((s) => { const e = document.querySelector(s).closest('.pick-card'); window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 845 * 0.3); }, sel);
  await wait(500);
  const tap = await page.evaluate((s) => { const r = document.querySelector(s).getBoundingClientRect(); return [(r.left + r.width / 2) / 390, (r.top + r.height / 2) / 845]; }, sel);
  const name = await page.evaluate((s) => document.querySelector(s).closest('.pick-card').querySelector('h4').textContent.trim(), sel);
  await shot(`A${k}.png`);
  await page.click(sel);
  await wait(600);
  await bagShot(`B${k}.png`);
  meta.picks.push({ label: p.label, name, tap, total: await total() });
}
fs.writeFileSync(path.join(out, 'meta.json'), JSON.stringify(meta, null, 1));
console.log(JSON.stringify(meta));
await browser.close();
