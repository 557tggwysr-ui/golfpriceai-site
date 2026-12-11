// "The Team" hero film, the recording half (John, 11 Dec 2026: a superhero-trailer parody where six site features
// assemble). Opens each feature on a phone-sized screen and saves a tall screenshot of the part that matters;
// scripts/social_team_film.py turns each into a smooth 1080x1920 clip (a slow pan, never a fake screen).
//
//   node scripts/social_team_film_rec.mjs <out-folder>
// Writes <out>/<hero>.png for tracker, historian, truth, watcher, scout, captain and <out>/meta.json.
import fs from 'node:fs';
import path from 'node:path';
import puppeteer from 'puppeteer-core';

const [out] = process.argv.slice(2);
const SITE = process.env.SHOPPER_SITE || 'https://golfpriceai.com';
const CHROME = process.env.CHROME_PATH || ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].find((p) => fs.existsSync(p));
fs.mkdirSync(out, { recursive: true });
const browser = await puppeteer.launch({ executablePath: CHROME, args: ['--no-sandbox', '--hide-scrollbars'] });
const W = 390, DSF = 1080 / 390;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

// House rule: never name retailers in marketing; shop names become "a UK retailer" in the recording only.
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
let names = [];
try { names = [...fs.readFileSync(path.join(ROOT, 'scripts', 'price_pages.py'), 'utf8').matchAll(/"awin-[a-z0-9-]+":\s*"([^"]+)"/g)].map((m) => m[1]); } catch (e) { /* fine */ }
names = [...new Set(names.concat(['Clickgolf', 'Click Golf', 'Affordable Golf', 'Major Golf Direct', 'Scottsdale Golf', 'Clarkes Golf', 'PAYNTR Golf', 'American Golf', 'Golf Gear Direct', 'eBay']))].sort((a, b) => b.length - a.length);

async function open(url) {
  const page = await browser.newPage();
  await page.setViewport({ width: W, height: 845, deviceScaleFactor: DSF, isMobile: true, hasTouch: true });
  await page.setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1 GolfPriceAI-video');
  // gp-nudge-off: no 'Not buying today?' bar in the footage
  await page.evaluateOnNewDocument(() => { try { localStorage.setItem('golfpriceai_cookie_consent', 'declined'); localStorage.setItem('gp-nudge-off', '1'); } catch (e) { /* fine */ } });
  await page.goto(SITE + url, { waitUntil: 'networkidle2', timeout: 60000 });
  await page.addStyleTag({ content: 'html{scroll-behavior:auto!important} .gp-cookie,.gp-toast,[class*="popup"],[class*="modal"]{display:none!important}' });
  return page;
}

// Lazy pictures only load when scrolled to: walk the page once so every photo is in before a shot.
async function warm(page) {
  await page.evaluate(async () => {
    document.querySelectorAll('img[loading="lazy"]').forEach((i) => { i.loading = 'eager'; });
    const step = 500, end = () => document.body.scrollHeight;
    for (let y = 0; y < end(); y += step) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 250)); }
    window.scrollTo(0, 0);
  });
  await page.waitForNetworkIdle({ idleTime: 600, timeout: 15000 }).catch(() => {});
}

// Promos that aren't the tool being shown (the Bag Draft card) stay out of the footage.
async function focusOnly(page) {
  await page.evaluate(() => {
    for (const e of document.querySelectorAll('section, aside, .pp-card, .pp-block, div')) {
      if (e.children.length && /The Bag Draft/.test(e.textContent) && e.textContent.length < 600) e.style.display = 'none';
    }
  });
}

async function clean(page) {
  await page.evaluate((list) => {
    const rx = new RegExp('\\b(' + list.map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|') + ')\\b', 'g');
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); const ns = [];
    while (w.nextNode()) ns.push(w.currentNode);
    for (const n of ns) { if (rx.test(n.nodeValue)) n.nodeValue = n.nodeValue.replace(rx, 'a UK retailer'); rx.lastIndex = 0; }
    for (const img of document.querySelectorAll('img[alt]')) if (rx.test(img.alt)) { img.style.visibility = 'hidden'; rx.lastIndex = 0; }  // shop logos
  }, names);
}

// A tall shot from the top of `from` to the bottom of `to` (selectors), at least one screen tall.
async function grab(page, name, from, to, pad = 24) {
  await warm(page);
  await focusOnly(page);
  await clean(page);
  await wait(600);
  const box = await page.evaluate((a, b, p) => {
    const ea = document.querySelector(a), eb = document.querySelector(b || a);
    if (!ea || !eb) return null;
    const ra = ea.getBoundingClientRect(), rb = eb.getBoundingClientRect();
    const top = Math.max(0, ra.top + window.scrollY - p), bottom = rb.bottom + window.scrollY + p;
    return { top, height: Math.max(845, bottom - top) };
  }, from, to, pad);
  if (!box) { console.error('missing', name, from, to); return false; }
  await page.screenshot({ path: path.join(out, name + '.png'), clip: { x: 0, y: box.top, width: W, height: box.height }, captureBeyondViewport: true });
  return true;
}

const meta = {};
const MODEL = '/prices/titleist-pro-v1-golf-balls/';

// THE TRACKER: the price comparison across UK retailers
{
  const p = await open(MODEL);
  meta.tracker = await grab(p, 'tracker', '.pp-top', '.pp-table');  // the price, the verdict, then the retailers
  // THE HISTORIAN: the tracked price history and its verdict
  meta.historian = await grab(p, 'historian', '.pp-chart-wrap', '.pp-chart-wrap', 260);  // the chart and its heading
  // THE WATCHER: a price alert being set (typed, never sent)
  await p.evaluate(() => { const e = document.querySelector('#pp-alert-email'); if (e) { e.value = 'you@yourclub.co.uk'; e.dispatchEvent(new Event('input', { bubbles: true })); } });
  meta.watcher = await grab(p, 'watcher', '#price-alert', '#price-alert');
  await p.close();
}

// THE TRUTH-TELLER: "Is this a good price?" on a shop's 'sale' price
{
  const p = await open('/price-check.html');
  await p.type('#pc-q', 'Pro V1', { delay: 40 });
  await wait(900);
  await p.evaluate(() => {  // the list picks on mousedown (js/price-check.js)
    const o = [...document.querySelectorAll('#pc-list [role="option"]')].find((x) => /^Titleist Pro V1 Golf Balls$/i.test(x.textContent.trim()))
      || document.querySelector('#pc-list [role="option"]');
    if (o) o.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }));
  });
  await p.type('#pc-p', '57.99', { delay: 40 });
  await p.evaluate(() => { const f = document.querySelector('#pc-form'); if (f) f.requestSubmit ? f.requestSubmit() : f.submit(); });
  await wait(2500);
  meta.truth = await grab(p, 'truth', '#pc-form', '#pc-result');
  await p.close();
}

// THE SCOUT: Back In Stock Radar
{
  const p = await open('/back-in-stock.html');
  await p.waitForSelector('#back-grid *', { timeout: 30000 }).catch(() => {});
  meta.scout = await grab(p, 'scout', 'h1', '#back-grid');
  await p.close();
}

// THE CAPTAIN: Build Your Bag, a few real picks so the bag fills
{
  const p = await open('/build-your-bag.html');
  await p.waitForSelector('#bag-picker-grid [data-id]', { timeout: 30000 }).catch(() => {});
  const pick = (grid) => p.evaluate((g) => {
    const bad = /junior|youth|practice|foam|training|left hand|\bLH\b|ladies|women|kids/i;
    const c = [...document.querySelectorAll(`${g} .pick-card`)].find((c) => c.querySelector('img') && !bad.test(c.textContent));
    const b = c && c.querySelector('[data-id]'); if (b) b.click(); return !!b;
  }, grid);
  await pick('#bag-picker-grid'); await wait(500);
  for (const tab of ['driver', 'irons', 'putter']) {
    await p.evaluate((t) => { const b = document.querySelector(`#club-tabs [data-tab="${t}"]`); if (b) b.click(); }, tab);
    await wait(500); await pick('#club-grid'); await wait(600);
  }
  meta.captain = await grab(p, 'captain', '#arsenal-bag', '#arsenal-bag', 60);
  await p.close();
}

fs.writeFileSync(path.join(out, 'meta.json'), JSON.stringify(meta, null, 1));
console.log('recorded', meta);
await browser.close();
