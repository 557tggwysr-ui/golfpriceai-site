// Ready-made first screens for the shop (see scripts/shop_data.py). Uses the shop's own rules, so what loads first is
// exactly what the full catalogue then confirms. Views come from the links on our own pages and menus.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
for (const f of ['shop-catalog', 'shop-engine']) (0, eval)(fs.readFileSync(`${ROOT}/js/${f}.js`, 'utf8'));
const { ShopCatalog, ShopEngine } = globalThis;
const OUT = `${ROOT}/data/shop/first`;
const files = {};
const file = n => files[n] || (files[n] = fs.existsSync(`${ROOT}/data/shop/${n}.json`) ? ShopCatalog.unpack(JSON.parse(fs.readFileSync(`${ROOT}/data/shop/${n}.json`, 'utf8'))) : []);

const links = new Set(['', 'group=clubs', 'source=awin-callawaypreowned']);
for (const c of ['driver', 'wood', 'hybrid', 'irons', 'wedge', 'putter', 'sets', 'ball', 'bag', 'shoes', 'apparel', 'accessories']) {
  for (const s of ['', '&sort=price-asc', '&sort=discount']) links.add(`category=${c}${s}`);
}
for (const f of ['index.html', 'shop/index.html', 'shop.html', 'clubs.html', 'apparel.html', 'accessories.html', 'fairway-index.html', 'js/site.js']) {
  if (!fs.existsSync(`${ROOT}/${f}`)) continue;
  for (const m of fs.readFileSync(`${ROOT}/${f}`, 'utf8').matchAll(/shop\.html\?([^"'`\s<>]+)/g)) if (!/[${}]/.test(m[1])) links.add(m[1].replace(/&amp;/g, '&'));
}
// the tiles on the Clubs, Apparel and Accessories pages (js/groups-config.js)
const cfg = {};
new Function('window', fs.readFileSync(`${ROOT}/js/groups-config.js`, 'utf8') + '\n;window.G = typeof GOLFPRICE_GROUPS !== "undefined" ? GOLFPRICE_GROUPS : window.GOLFPRICE_GROUPS;')(cfg);
for (const [hub, groups] of Object.entries(cfg.G || {})) for (const g of groups) links.add(new URLSearchParams({ category: g.category || hub, ...(g.types && g.types.length ? { types: g.types.join(',') } : {}) }).toString());

const made = new Set();
let bytes = 0;
fs.mkdirSync(OUT, { recursive: true });
for (const l of links) {
  const st = ShopEngine.stateFrom(new URLSearchParams(l)), name = ShopEngine.firstName(st);
  if (!name || made.has(name)) continue;
  const r = ShopEngine.run([].concat(...ShopEngine.filesFor(st).map(file)), st);
  if (!r.total) continue;
  const raw = JSON.stringify(r) + '\n';
  fs.writeFileSync(`${OUT}/${name}.json`, raw);
  made.add(name); bytes += raw.length;
}
for (const f of fs.readdirSync(OUT)) if (!made.has(f.replace(/\.json$/, ''))) fs.unlinkSync(`${OUT}/${f}`);
console.log(`Shop first screens: ${made.size} views, ${(bytes / 1e6).toFixed(1)} MB in all.`);
