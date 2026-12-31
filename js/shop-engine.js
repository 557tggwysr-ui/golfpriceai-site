/* The shop's rules: which products match, in what order, and how many each filter would leave.
   Runs in a background worker (js/shop-worker.js) so the page never freezes, in the page itself where workers aren't
   available, and in Node (scripts/shop_first.mjs) to make each page's first screen. The rules were lifted unchanged
   from js/shop.js on 25 Dec 2026. */
(function (root) {
'use strict';

const KNOWN_BRANDS = [
  "Scotty Cameron", "Under Armour", "Ben Sayers", "Cleveland Golf",
  "J.Lindeberg", "Tour Edge", "Sun Mountain", "Shot Scope",
  "TaylorMade", "Callaway", "Titleist", "Bridgestone", "Bettinardi",
  "Evnroll", "Mizuno", "Wilson", "Srixon", "Cobra", "Honma", "XXIO",
  "PXG", "Nike", "Adidas", "Puma", "FootJoy", "Ecco", "Oakley",
  "Garmin", "Bushnell", "Motocaddy", "PowaKaddy", "Clicgear", "Ogio",
  "Galvin Green", "Peter Millar", "Aspire", "Odyssey", "Ping",
  "Woodmark", "Longridge", "Hedgehog", "Arccos", "Skechers",
];

function brandOf(p) {
  if (p.brand) return p.brand;
  const name = p.name || '';
  const lower = name.toLowerCase();
  for (const brand of KNOWN_BRANDS) {
    if (lower.startsWith(brand.toLowerCase() + ' ') || lower === brand.toLowerCase()) {
      return brand;
    }
  }
  for (const brand of KNOWN_BRANDS) {
    const re = new RegExp('\\b' + brand.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\b', 'i');
    if (re.test(name)) return brand;
  }
  return 'Other';
}

const COLOUR_KEYWORDS = [
  'black', 'white', 'grey', 'gray', 'navy', 'blue', 'red', 'green',
  'yellow', 'orange', 'pink', 'purple', 'brown', 'tan', 'beige',
  'silver', 'gold', 'khaki', 'olive', 'charcoal', 'cream', 'stone',
];

function colourOf(p) {
  if (p.colour) return p.colour;
  const name = p.name || '';
  const lower = name.toLowerCase();
  let bestMatch = null;
  let bestIndex = Infinity;
  for (const colour of COLOUR_KEYWORDS) {
    const re = new RegExp('\\b' + colour + '\\b', 'i');
    const m = re.exec(lower);
    if (m && m.index < bestIndex) {
      bestIndex = m.index;
      bestMatch = colour;
    }
  }
  if (!bestMatch) return null;
  return bestMatch === 'gray' ? 'Grey' : bestMatch.charAt(0).toUpperCase() + bestMatch.slice(1);
}

const JUNIOR_WORDS = ['junior', 'boys', 'girls', 'kids golf', 'us kids golf'];

const FEMALE_WORDS = ["women's", 'womens', 'women', 'ladies', "lady's"];

function audienceOf(p) {
  if (p.audience) return p.audience;
  const name = p.name || '';
  const lower = name.toLowerCase();
  for (const word of JUNIOR_WORDS) {
    const re = new RegExp('\\b' + word.replace(/'/g, "'?") + '\\b', 'i');
    if (re.test(lower)) return 'Junior';
  }
  for (const word of FEMALE_WORDS) {
    const re = new RegExp('\\b' + word.replace(/'/g, "'?") + '\\b', 'i');
    if (re.test(lower)) return 'Female';
  }
  return 'Male';
}

function popularityScore(p) {
  return (p.retailerCount || 1) * 10 + (p.savePct || 0) * 2;
}

// ============================================================
// "Featured" order (default since Oct 2026). Customers said the first
// items on Clubs/Apparel/Accessories pages were cheap, generic things.
// Featured favours: well-known brands, current (2025/2026) models,
// genuine price drops measured against OUR price history, products sold
// by more than one retailer, and a realistic price for that kind of
// item. Junior, unbranded, out-of-stock and "£2 filler" items drop
// down, and repeat sizes/colours of the same product are spread out so
// the first rows show different things. Nothing is hidden: it's only an
// order. Price and discount sorts are untouched.
// ============================================================
const FEATURED_TOP_BRANDS = [
  'titleist', 'taylormade', 'callaway', 'ping', 'footjoy', 'srixon', 'cobra', 'mizuno', 'odyssey',
  'scotty cameron', 'cleveland', 'bushnell', 'garmin', 'shot scope', 'skycaddie', 'motocaddy',
  'under armour', 'nike', 'adidas', 'puma', 'galvin green', 'proquip', 'ecco', 'oakley', 'wilson',
  'big max', 'sun mountain', 'ogio', 'vessel', 'bridgestone', 'pxg', 'peter millar', 'g/fore',
  'j lindeberg', 'j.lindeberg', 'travismathew', 'oscar jacobson', 'lyle & scott', 'calvin klein',
  'powakaddy', 'stewart golf', 'l.a.b. golf', 'evnroll', 'bettinardi', 'glenmuir', 'castore',
];

const FEATURED_JUNIOR_RX = /\b(junior|juniors|youth|kids|kid's|boys|girls|child|children's|toddler|us kids)\b/i;

// Current club and ball families (2025/2026 launches seen in the feeds)
// get a nudge up; families several seasons old get a small nudge down.
// Update these lists each launch season.
const FEATURED_CURRENT_RX = /\b(qi35|qi4d|elyte|quantum|g440|gt1|gt2|gt3|gt4|gt280|zxi|ds-adapt|optm|jpx one|dynapwr|ai-one|ai-dual|sm11|sm10|spider tour|pro v1x?|tp5x?|chrome tour|chrome soft|z-star|tour b|t100|t150|t250|t350|p790|p770|p7cb|p7mb|i240|s159|apex|studio style|phantom)\b/i;

const FEATURED_OLD_RX = /\b(stealth|sim2?|m[1-6]|rogue|epic|mavrik|g425|g410|g400|tsi\d|ts\d|ltdx|radspeed|speedzone|zx5|zx7|st-x|st-z|st-g|paradym)\b/i;

const FEATURED_COLOUR_RX = /\b(white|yellow|orange|pink|black|green|blue|red|matte|matt|optic|lime)\b/gi;

function baseOf(p) {
  // One "product" for spreading repeats: name before " - ", without
  // colour words or offer wording ("3 For 2 Offer", "(Dozen)").
  return (p.name || '').split(' - ')[0].toLowerCase()
    .replace(/\(.*?\)/g, ' ').replace(/\b\d\s*for\s*\d\b.*$/, ' ').replace(/\boffer\b/g, ' ')
    .replace(FEATURED_COLOUR_RX, ' ').replace(/\s+/g, ' ').trim();
}

function tierOf(p) {
  const b = (extractBrand(p) || '').toLowerCase();
  const name = (p.name || '').toLowerCase();
  if (FEATURED_TOP_BRANDS.some(t => b === t || b.startsWith(t) || name.startsWith(t + ' '))) return 2;
  if (b && b !== 'other') return 1;
  return 0;
}

// Context for one list: typical price of each item type (median of the
// known-brand items), and how many retailers sell each product.
function featuredContext(list) {
  const byKind = {};
  const sources = {};
  for (const p of list) {
    const kind = p.icon || p.category;
    (byKind[kind] = byKind[kind] || []).push(p.salePrice);
    const base = featuredBase(p);
    (sources[base] = sources[base] || new Set()).add(p.source);
  }
  const median = {};
  for (const k in byKind) {
    const a = byKind[k].sort((x, y) => x - y);
    median[k] = a[Math.floor(a.length / 2)];
  }
  return { median, sources };
}

function featuredScore(p, ctx) {
  let score = 0;
  const tier = featuredBrandTier(p);
  score += tier === 2 ? 30 : tier === 1 ? 12 : 0;
  const name = p.name || '';
  if (/\b2026\b/.test(name)) score += 10;
  else if (/\b2025\b/.test(name)) score += 8;
  else if (/\b20(1\d|2[0-4])\b/.test(name)) score -= 6;
  if (FEATURED_CURRENT_RX.test(name)) score += 10;
  else if (FEATURED_OLD_RX.test(name)) score -= 6;
  if (p.drop) score += 20;
  const retailers = Math.max(p.retailerCount || 1, (ctx.sources[featuredBase(p)] || new Set()).size);
  if (retailers >= 2) score += 10;
  const typical = ctx.median[p.icon || p.category];
  if (typical) {
    const ratio = p.salePrice / typical;
    if (ratio >= 0.5 && ratio <= 2.5) score += 10;
    else if (ratio < 0.3) score -= 25;   // £2 filler next to proper kit
    else if (ratio < 0.5) score -= 8;
    else if (ratio > 6) score -= 25;     // probably filed under the wrong type
  }
  if (classifyAudience(p) === 'Junior' || FEATURED_JUNIOR_RX.test(name)) score -= 40;
  if (p.inStock === false) score -= 50;
  if (p.condition) score -= 50;
  if (!p.image) score -= 30;
  return score;
}

function featuredSort(list) {
  const ctx = featuredContext(list);
  const scored = list.map(p => ({ p, s: featuredScore(p, ctx) + popularityScore(p) / 100 }));
  scored.sort((a, b) => b.s - a.s || a.p.salePrice - b.p.salePrice);
  // Spread repeats: each further size/colour of a product already shown
  // drops back a lot, and each further item from the same brand a
  // little, so the first rows show a real mix.
  const seen = {};
  const brandSeen = {};
  for (const x of scored) {
    const base = featuredBase(x.p);
    const n = seen[base] || 0;
    x.s -= n * 25;
    seen[base] = n + 1;
    const brand = (extractBrand(x.p) || '').toLowerCase();
    const nb = brandSeen[brand] || 0;
    x.s -= Math.min(nb * 4, 24);
    brandSeen[brand] = nb + 1;
  }
  scored.sort((a, b) => b.s - a.s || a.p.salePrice - b.p.salePrice);
  return scored.map(x => x.p);
}

const CLUB_CATEGORIES = ['driver', 'wood', 'hybrid', 'irons', 'wedge', 'putter', 'sets'];

const CLUB_TYPE_OPTIONS = [
  { key: 'driver', label: 'Drivers' }, { key: 'wood', label: 'Fairway Woods' },
  { key: 'hybrid', label: 'Hybrids' }, { key: 'irons', label: 'Irons' },
  { key: 'wedge', label: 'Wedges' }, { key: 'putter', label: 'Putters' },
  { key: 'sets', label: 'Sets' },
];

const APPAREL_TYPE_OPTIONS = [
  { key: 'polo', label: 'Polo Tees' }, { key: 'trousers', label: 'Trousers' },
  { key: 'shorts', label: 'Shorts' }, { key: 'skort', label: 'Skorts' },
  { key: 'jacket', label: 'Jackets & Layers' }, { key: 'hoodie', label: 'Hoodies' },
  { key: 'caps', label: 'Caps' }, { key: 'visor', label: 'Visors' },
  { key: 'bucket-hat', label: 'Bucket & Sun Hats' }, { key: 'beanie', label: 'Beanies & Headbands' },
  { key: 'bobble-hat', label: 'Bobble Hats' }, { key: 'hat-other', label: 'Hat Clips & Extras' },
  { key: 'sunglasses', label: 'Sunglasses' },
  { key: 'belt', label: 'Belts' }, { key: 'socks', label: 'Socks' },
];

const ACCESSORIES_TYPE_OPTIONS = [
  { key: 'gps-watch', label: 'GPS Watches' }, { key: 'rangefinder', label: 'Rangefinders' },
  { key: 'sensor', label: 'Smart Sensors' }, { key: 'pushcart', label: 'Push Carts' },
  { key: 'headcover', label: 'Headcovers' }, { key: 'umbrella', label: 'Umbrellas' },
  { key: 'tee', label: 'Tees' }, { key: 'grip', label: 'Grips' },
  { key: 'towel', label: 'Towels' }, { key: 'glove', label: 'Gloves & Mittens' },
  { key: 'divot-tool', label: 'Divot Tools' }, { key: 'ball-marker', label: 'Ball Markers' }, { key: 'alignment-sticks', label: 'Alignment Sticks' },
  { key: 'ball-bag', label: 'Ball Bags' }, { key: 'ball-retriever', label: 'Ball Retrievers' },
  { key: 'caddie-shagger', label: 'Caddie & Shagger Sets' },
  { key: 'launch-monitor', label: 'Launch Monitors & Simulators' },
  { key: 'pouch', label: 'Pouches' }, { key: 'wheel', label: 'Wheels' },
  { key: 'mat', label: 'Putting & Training Mats' }, { key: 'putting-aid', label: 'Putting Aids' }, { key: 'enclosure', label: 'Covers & Enclosures' },
  { key: 'storage', label: 'Storage' }, { key: 'travel', label: 'Travel' },
  { key: 'battery-charger', label: 'Battery & Chargers' }, { key: 'drink-holder', label: 'Drink Holders' },
  { key: 'speaker', label: 'Speakers' },
  { key: 'accessories', label: 'Other Accessories' },
];

const BAG_TYPE_OPTIONS = [
  { key: 'golf-bag', label: 'Golf Bags' }, { key: 'range-bag', label: 'Range Bags' },
  { key: 'carry-bag', label: 'Carry Bags' }, { key: 'shoe-bag', label: 'Shoe Bags' },
];

const ALL_TOP_CATEGORY_OPTIONS = [
  { key: 'driver', label: 'Drivers' }, { key: 'wood', label: 'Fairway Woods' },
  { key: 'hybrid', label: 'Hybrids' }, { key: 'irons', label: 'Irons' },
  { key: 'wedge', label: 'Wedges' }, { key: 'putter', label: 'Putters' },
  { key: 'sets', label: 'Sets' },
  { key: 'ball', label: 'Balls' }, { key: 'bag', label: 'Bags' },
  { key: 'shoes', label: 'Shoes' }, { key: 'apparel', label: 'Apparel' },
  { key: 'accessories', label: 'Accessories' },
];

// Headwear all carries the "cap" icon; the filter splits it by name. Many
// "Hat" names are caps (TaylorMade Tour Radar Hat), so caps are the default.
const HAT_KEYS = ['caps', 'visor', 'bucket-hat', 'beanie', 'bobble-hat', 'hat-other'];

const HAT_RULES = [
  ['visor', /\bvisor/i],
  ['bobble-hat', /\bbobble|\bpom[ -]?pom|\bpom\b/i],
  ['beanie', /\bbeanie|\bknit|\btoque|headband|winter hat|thermal hat/i],
  ['bucket-hat', /\bbucket|\bboonie|\baussie|sun hat|sun golf hat|\bstraw\b|rain hat|rain golf hat|waterproof hat|oversize/i],
  ['caps', /\bcaps?\b/i],
  ['hat-other', /\b(clip|marker|scarf|snood|boxer|trunks?|briefs?|holder|belt|tees|gift pack)\b/i],
];

function hatKind(p) {
  const n = p.name || '';
  for (const [k, re] of HAT_RULES) if (re.test(n)) return k;
  return 'caps';
}

// The product's sub-type for the "Product Type" filter.
// Shops file ball markers and putting aids under everything else, so they're told apart by name, like the hats.
// Not markers: pens, pitchforks, tee holders and other things that only come with one.
const MARKER = /\bball markers?\b|\bmarker (display|parker)\b/i;
const NOT_MARKER = /\bpens?\b|sharpie|linefix|pitchfork|divot|\btees?\b|alignment tool|shoe|\bclip\b/i;
const PUTT_AID = /\bputt(ing)?\b.*\b(aid|trainer|mirror|gates?|arch(es)?|cup|path|aim|machine|returner|guide|edge|holes|perfect)\b|\bputt returner\b|\b(puttlink|arcmat)\b|\bprecision cup\b/i;
function accessoryKind(p) {
  const n = p.name || '';
  if (MARKER.test(n) && !NOT_MARKER.test(n)) return 'ball-marker';
  if (p.icon !== 'accessories') return p.icon;
  if (/\balignment (drill )?(sticks?|rods?)\b/i.test(n)) return 'alignment-sticks';
  if (/\b(putting|start) (golf )?mat\b/i.test(n)) return 'mat';
  if (PUTT_AID.test(n)) return 'putting-aid';
  return p.icon;
}
function typeKey(p) {
  if (p.icon === 'cap') return hatKind(p);
  return p.icon === 'accessories' || p.icon === 'divot-tool' ? accessoryKind(p) : p.icon;
}

// Hand, loft, flex and shaft for used clubs, read from the listing name
// (same rules as scripts/used_specs.py). Only in Clubs › Preowned.
const SPEC_KEYS = ['hand', 'loft', 'flex', 'shaft'];

const FLEX_RULES = [
  ['Extra stiff', /\b(extra[ -]?stiff|x[ -]?stiff|tour x|x flex)\b/i],
  ['Stiff/Regular', /\b(stiff\/regular|regular\/stiff|firm)\b/i],
  ['Stiff', /\b(stiff|s flex)\b/i],
  ['Regular', /\b(regular|r flex)\b/i],
  ['Senior', /\b(senior|a flex|lite|amateur)\b/i],
  ['Ladies', /\b(ladies|l flex)\b/i],
];

const FLEX_ORDER = ['Ladies', 'Senior', 'Regular', 'Stiff/Regular', 'Stiff', 'Extra stiff'];

const LOFTED = { driver: 1, wood: 1, hybrid: 1, wedge: 1 };

function usedSpecs(p) {
  if (p.$specs) return p.$specs;
  let s;
  const head = (p.name || '').split(' - ')[0];
  s = { hand: null, loft: null, flex: null, shaft: null };
  let m = head.match(/\b(right|left)[ -]?hand(?:ed)?\b/i);
  if (m) s.hand = m[1][0].toUpperCase() + m[1].slice(1).toLowerCase();
  if (LOFTED[p.category]) {
    m = head.match(/\b(\d{1,2}(?:\.\d)?)\s*(?:\*|°|º|\s?deg(?:ree)?s?\b)/i);
    if (!m && p.category === 'driver') m = head.match(/\bhand\s+(?:\w+\s+)?(\d{1,2}(?:\.\d)?)(?=\s|$)(?!\s*(?:-|"|pw|sw))/i);
    if (m) { const v = parseFloat(m[1]); if (v >= 5 && v <= 64) s.loft = String(v) + '°'; }
  }
  for (const [label, rx] of FLEX_RULES) { if (rx.test(head)) { s.flex = label; break; } }
  m = head.match(/\b(graphite|steel)\b/i);
  if (m) s.shaft = m[1][0].toUpperCase() + m[1].slice(1).toLowerCase();
  return (p.$specs = s);
}

// Applies the same ~80% Male convention used on the homepage and in
// Complete The Look — but here, nothing is ever hidden or removed (this
// is a full product catalog, not a fixed 12-slot homepage section).
// Instead, this reorders just the first "window" of results so what a
// visitor sees first roughly matches that 80/20 split, then lets every
// remaining result fall back to plain popularity order untouched. Only
// applied to the natural default view — explicit user choices (an
// active Audience filter, or a different sort like Price/Discount)
// always override this and are never re-biased.
const AUDIENCE_BIAS_WINDOW = 24;

function applyAudienceBias(sortedList) {
  const windowSize = Math.min(AUDIENCE_BIAS_WINDOW, sortedList.length);
  const male = sortedList.filter(p => classifyAudience(p) === 'Male');
  const other = sortedList.filter(p => classifyAudience(p) !== 'Male');

  const targetMale = Math.min(Math.ceil(windowSize * 0.8), male.length);
  const windowMale = male.slice(0, targetMale);
  const windowOther = other.slice(0, windowSize - windowMale.length);

  const windowSet = new Set([...windowMale, ...windowOther]);
  // Rebuild the window in its ORIGINAL popularity order (stable) so it
  // still reads as a naturally popularity-sorted list, not visibly
  // clustered by audience — then append everything else, untouched.
  const window = sortedList.filter(p => windowSet.has(p));
  const rest = sortedList.filter(p => !windowSet.has(p));
  return [...window, ...rest];
}

// Each of these is worked out from the product's own words, so it's only ever done once per product.
function extractBrand(p) { return p.$brand !== undefined ? p.$brand : (p.$brand = brandOf(p)); }
function extractColour(p) { return p.$colour !== undefined ? p.$colour : (p.$colour = colourOf(p)); }
function classifyAudience(p) { return p.$aud !== undefined ? p.$aud : (p.$aud = audienceOf(p)); }
function featuredBase(p) { return p.$base !== undefined ? p.$base : (p.$base = baseOf(p)); }
function featuredBrandTier(p) { return p.$tier !== undefined ? p.$tier : (p.$tier = tierOf(p)); }

const PREOWNED_SOURCE = 'awin-callawaypreowned';
const PAGE_SIZE = 60;
// Smallest and most-wanted first, for searches that have to look everywhere.
const ALL_FILES = ['driver', 'putter', 'irons', 'wood', 'hybrid', 'wedge', 'sets', 'ball', 'bag', 'accessories', 'shoes', 'apparel'];

/* Which data/shop files a view needs. st.cats: list of categories, or null for everything. */
function filesFor(st) {
  if (st.source === PREOWNED_SOURCE) return ['used'];
  return st.cats ? ALL_FILES.filter(f => st.cats.includes(f)) : ALL_FILES;
}

function typeOptions(cats) {
  if (!cats) return ALL_TOP_CATEGORY_OPTIONS;
  if (cats.every(c => CLUB_CATEGORIES.includes(c))) return CLUB_TYPE_OPTIONS;
  if (cats.length === 1 && cats[0] === 'apparel') return APPAREL_TYPE_OPTIONS;
  if (cats.length === 1 && cats[0] === 'accessories') return ACCESSORIES_TYPE_OPTIONS;
  if (cats.length === 1 && cats[0] === 'bag') return BAG_TYPE_OPTIONS;
  return null;
}
function byCategory(cats) { const o = typeOptions(cats); return o === CLUB_TYPE_OPTIONS || o === ALL_TOP_CATEGORY_OPTIONS; }

// In the Preowned section everything is used, so the real grade is shown there; elsewhere it's New or Preowned.
function conditionOf(p, st) {
  if (st.source === PREOWNED_SOURCE) return p.condition || 'Preowned';
  return p.condition ? 'Preowned' : 'New';
}

/* One test per filter, so each can be left out when counting that filter's own options. */
function tests(st) {
  const t = {};
  // Every word typed must be somewhere in the name, in any order. A word starting with "-" leaves out names with it.
  const words = (st.q || '').trim().toLowerCase().split(/\s+/).filter(Boolean).map(w => (w[0] === '-' && w.length > 1)
    ? { not: new RegExp('\\b' + w.slice(1).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\b') } : { has: w });
  if (words.length) t.q = p => { const n = p.$low || (p.$low = p.name.toLowerCase()); return words.every(w => w.not ? !w.not.test(n) : n.includes(w.has)); };
  if (st.types.length) { const s = new Set(st.types), c = byCategory(st.cats); t.type = p => s.has(c ? p.category : typeKey(p)); }
  if (st.brands.length) { const s = new Set(st.brands); t.brand = p => s.has(extractBrand(p)); }
  if (st.colours.length) { const s = new Set(st.colours); t.colour = p => s.has(extractColour(p)); }
  if (st.audience.length) { const s = new Set(st.audience); t.audience = p => s.has(classifyAudience(p)); }
  if (st.condition.length) { const s = new Set(st.condition); t.condition = p => s.has(conditionOf(p, st)); }
  if (st.min !== null || st.max !== null) t.price = p => (st.min === null || p.salePrice >= st.min) && (st.max === null || p.salePrice <= st.max);
  if (st.source === PREOWNED_SOURCE) SPEC_KEYS.forEach(k => { const v = (st.specs || {})[k] || []; if (v.length) { const s = new Set(v); t[k] = p => s.has(usedSpecs(p)[k]); } });
  return t;
}

/* list: the products from filesFor(st). Returns one page of products, the total, and the filter counts. */
function run(list, st) {
  const used = st.source === PREOWNED_SOURCE;
  const base = !used && st.source ? list.filter(p => p.source === st.source) : list;
  const t = tests(st), names = Object.keys(t);
  // Which single filter (if any) each product fails: one pass answers "matches" and every "all but this filter" list.
  const match = [], only = {};
  names.forEach(n => { only[n] = []; });
  for (const p of base) {
    let bad = null, two = false;
    for (const n of names) if (!t[n](p)) { if (bad) { two = true; break; } bad = n; }
    if (!bad) match.push(p); else if (!two) only[bad].push(p);
  }
  const without = n => only[n] ? match.concat(only[n]) : match;

  let out;
  if (st.sort === 'featured') out = featuredSort(match);
  else {
    const by = { 'price-asc': (a, b) => a.salePrice - b.salePrice, 'price-desc': (a, b) => b.salePrice - a.salePrice,
      discount: (a, b) => b.savePct - a.savePct }[st.sort] || ((a, b) => popularityScore(b) - popularityScore(a));
    // Out of stock always comes after everything you can buy (25 Dec 2026).
    out = match.slice().sort((a, b) => (a.inStock === false) - (b.inStock === false) || by(a, b));
  }
  if ((st.sort === 'popular' || st.sort === 'featured') && !st.audience.length) out = applyAudienceBias(out);

  const pages = Math.max(1, Math.ceil(out.length / PAGE_SIZE)), page = Math.min(Math.max(1, st.page || 1), pages);
  const count = (rows, f) => { const c = {}; for (const p of rows) { const k = f(p); if (k) c[k] = (c[k] || 0) + 1; } return c; };
  const side = {
    type: typeOptions(st.cats) ? count(without('type'), byCategory(st.cats) ? p => p.category : typeKey) : null,
    brand: count(without('brand'), extractBrand),
    colour: st.cats && st.cats.length === 1 && st.cats[0] === 'apparel' ? count(without('colour'), extractColour) : null,
    audience: count(without('audience'), classifyAudience),
    condition: count(without('condition'), p => conditionOf(p, st)),
    specs: used ? Object.fromEntries(SPEC_KEYS.map(k => [k, count(without(k), p => usedSpecs(p)[k])])) : null,
  };
  let lo = Infinity, hi = -Infinity;
  for (const p of without('price')) { if (p.salePrice < lo) lo = p.salePrice; if (p.salePrice > hi) hi = p.salePrice; }
  side.lo = lo === Infinity ? 0 : Math.floor(lo); side.hi = lo === Infinity ? 1000 : Math.ceil(hi);
  const clean = p => { const o = {}; for (const k in p) if (k[0] !== '$') o[k] = p[k]; if (used) o.specs = usedSpecs(p); return o; };
  return { total: out.length, page, pages, items: out.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE).map(clean), side };
}

/* The view a web address asks for (its own words only: tracking tags and the page's label don't matter). */
function stateFrom(params, force) {
  const list = k => (params.get(k) || '').split(',').filter(Boolean);
  const category = params.get('category'), known = ALL_FILES.includes(category);
  const group = params.get('group') || (known ? null : force);
  return {
    cats: group === 'clubs' ? CLUB_CATEGORIES.slice() : known ? [category] : null,
    source: params.get('source') || null,
    types: list('types').flatMap(t => t === 'cap' ? HAT_KEYS : [t]), // older links say cap for all headwear
    brands: list('brand'), colours: list('colour'), audience: list('audience'), condition: list('condition'),
    specs: Object.fromEntries(SPEC_KEYS.map(k => [k, list(k)])),
    min: params.get('pricemin') ? Number(params.get('pricemin')) : null,
    max: params.get('pricemax') ? Number(params.get('pricemax')) : null,
    sort: params.get('sort') || 'featured', q: params.get('q') || '', page: 1,
  };
}

/* The name of a view's ready-made first screen, or null when it's too particular to have one. */
function firstName(st) {
  if (st.q || st.brands.length || st.colours.length || st.audience.length || st.condition.length || st.min !== null || st.page > 1
    || SPEC_KEYS.some(k => st.specs[k].length)) return null;
  const cats = !st.cats ? 'all' : st.cats.length > 1 ? 'clubs' : st.cats[0];
  const name = [cats, st.source || '', st.types.slice().sort().join('.'), st.max === null ? '' : 'to' + st.max, st.sort === 'featured' ? '' : st.sort].filter(Boolean).join('_');
  return /^[a-z0-9_.-]{2,140}$/i.test(name) ? name : null;
}

root.ShopEngine = { run, filesFor, typeOptions, byCategory, stateFrom, firstName, CLUB_CATEGORIES, HAT_KEYS, SPEC_KEYS, FLEX_ORDER, PREOWNED_SOURCE, PAGE_SIZE };
})(typeof self !== 'undefined' ? self : globalThis);
