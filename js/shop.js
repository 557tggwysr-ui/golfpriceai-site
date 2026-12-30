document.getElementById('year').textContent = new Date().getFullYear();

function money(n) {
  return '£' + n.toFixed(2);
}

function iconFor(category) {
  const known = ['driver', 'putter', 'irons', 'wood', 'hybrid', 'wedge', 'ball', 'bag', 'apparel', 'shoes', 'accessories'];
  const file = known.includes(category) ? category : 'driver';
  return `assets/icons/${file}.svg`;
}

function badgeFor(savePct) {
  if (savePct >= 28) return { label: 'HOT DEAL', cls: 'hot-deal' };
  if (savePct >= 20) return { label: 'PRICE DROP', cls: 'price-drop' };
  return { label: 'BEST PRICE', cls: '' };
}

const ICON_BACKDROPS = {
  'gps-watch': 'https://images.pexels.com/photos/9130511/pexels-photo-9130511.jpeg?auto=compress&cs=tinysrgb&h=400&fit=crop&w=600'
};

// If a real product image URL is broken (dead retailer link, hotlink
// protection, slow/failed CDN request) the browser shows its own small
// broken-image icon — this swaps that out for the same clean icon
// fallback already used for products with no image field at all, rather
// than ever letting a broken-image icon reach a visitor.
function handleImgError(imgEl, iconSrc) {
  imgEl.onerror = null;
  const container = imgEl.closest('.thumb, .drop-thumb');
  if (!container) return;
  container.classList.add('icon-thumb');
  // Replace ONLY the <img> itself, not the whole container — the
  // original version did container.innerHTML = ..., which wiped out
  // any sibling badges (discount badge, condition badge) living
  // inside the same container. Found via a real bug: every product
  // whose image fails to load (e.g. Scottsdale Golf's entire catalog,
  // blocked by their hotlink protection) was silently losing its
  // discount badge along with the broken image.
  const iconBadge = document.createElement('span');
  iconBadge.className = 'icon-badge';
  const iconImg = document.createElement('img');
  // Some product types have no icon drawn yet: fall back to the general one.
  iconImg.onerror = function () { this.onerror = null; this.src = 'assets/icons/accessories.svg'; };
  iconImg.src = iconSrc;
  iconImg.alt = imgEl.alt;
  iconBadge.appendChild(iconImg);
  imgEl.replaceWith(iconBadge);
}

function thumbHTML(d) {
  if (d.image) {
    const fallbackIcon = d.icon ? `assets/icons/${d.icon}.svg` : iconFor(d.category);
    return `<img src="${d.image}" alt="${d.name}" loading="lazy" referrerpolicy="no-referrer" onerror="handleImgError(this, '${fallbackIcon}')">`;
  }
  const iconSrc = d.icon ? `assets/icons/${d.icon}.svg` : iconFor(d.category);
  return `<span class="icon-badge"><img src="${iconSrc}" alt="${d.name}" loading="lazy" onerror="this.onerror=null;this.src='assets/icons/accessories.svg'"></span>`;
}
function thumbClass(d) {
  return d.image ? 'thumb' : 'thumb icon-thumb';
}
function thumbStyle(d) {
  if (d.image) return '';
  const backdrop = ICON_BACKDROPS[d.icon];
  return backdrop ? ` style="background-image:url('${backdrop}')"` : '';
}

// Crowd-Verified Pricing. Must NOT be a real <a> — .deal-card is itself
// an <a>, and a nested <a> inside another <a> is invalid HTML. Browsers
// silently auto-close the outer anchor the instant they hit the nested
// one, ejecting everything after it (the rest of .deal-body — title,
// price, this link, all of it) out of the card entirely as a stray
// sibling, breaking the card's layout. A span styled and behaving
// identically (click + keyboard) avoids that while working exactly the
// same for a visitor. Kept as a duplicate of app.js's identical
// function — no build step / module system on this site.
function reportPriceLinkHTML(d) {
  const subject = encodeURIComponent(`Pricing issue: ${d.name}`);
  const body = encodeURIComponent(
    `Hi, I think there might be a pricing issue with this product:\n\n${d.name}\nShown price: ${money(d.salePrice)}\nLink: ${d.affiliateUrl}\n\nWhat's wrong: `
  );
  const mailto = `mailto:hello@golfpriceai.com?subject=${subject}&body=${body}`;
  return `<span class="report-price-link" role="button" tabindex="0" onclick="event.preventDefault();event.stopPropagation();window.location.href='${mailto}';" onkeydown="if(event.key==='Enter'){event.preventDefault();event.stopPropagation();window.location.href='${mailto}';}">⚠️ Report a pricing issue</span>`;
}

// Product/Offer structured data — identical logic to app.js's function
// of the same name (kept as a duplicate, no build step on this site).
function productSchemaJSON(d) {
  const schema = {
    "@context": "https://schema.org/",
    "@type": "Product",
    "name": d.name,
    "url": d.affiliateUrl,
    "offers": {
      "@type": "Offer",
      "url": d.affiliateUrl,
      "priceCurrency": "GBP",
      "price": d.salePrice,
      "availability": d.inStock === false
        ? "https://schema.org/OutOfStock"
        : "https://schema.org/InStock",
    },
  };
  if (d.image) schema.image = d.image;
  if (d.brand) schema.brand = { "@type": "Brand", "name": d.brand };
  return `<script type="application/ld+json">${JSON.stringify(schema)}</script>`;
}

// Preowned/condition badge — same duplicate-by-design pattern as this
// site's other small helpers (no build step / module system).
function conditionBadgeHTML(d) {
  if (!d.condition) return '';
  return `<span class="condition-badge">${d.condition}</span>`;
}

function specLineHTML(d) {
  if (!d.specs) return '';
  const s = d.specs;
  const bits = [s.hand ? s.hand + '-handed' : '', s.loft, s.flex, s.shaft].filter(Boolean);
  return bits.length ? `<p class="spec-line">${bits.join(' \u00b7 ')}</p>` : '';
}

function cardHTML(d) {
  const badge = d.inStock === false ? { label: 'OUT OF STOCK', cls: 'sold-out' } : badgeFor(d.savePct);
  const saves = d.savePct > 0 && d.retailPrice > d.salePrice;
  return `
    <a class="deal-card" href="${d.affiliateUrl}" target="_blank" rel="sponsored noopener">
      ${productSchemaJSON(d)}
      <div class="${thumbClass(d)}"${thumbStyle(d)}>
        ${saves || d.inStock === false ? `<span class="badge ${badge.cls}">${badge.label}</span>` : ''}
        ${conditionBadgeHTML(d)}
        ${thumbHTML(d)}
      </div>
      <div class="deal-body">
        <h3>${d.name}</h3>
        ${specLineHTML(d)}
        ${saves ? `<div class="price-row"><span class="retail-price">${money(d.retailPrice)}</span></div>` : ''}
        <div class="price-row"><span class="sale-price">${money(d.salePrice)}</span></div>
        ${saves ? `<span class="save-pill">Save ${money(d.retailPrice - d.salePrice)} (${d.savePct}%)</span>` : ''}
        <div class="deal-foot">
          <span>Available at ${d.retailerCount} ${d.retailerCount === 1 ? 'retailer' : 'retailers'}</span>
          ${reportPriceLinkHTML(d)}
        </div>
      </div>
    </a>`;
}

// The rules (what matches, in what order, and every filter's count) live in js/shop-engine.js and run in a background
// worker (js/shop-worker.js). This file only draws. Until 25 Dec 2026 each visit downloaded the whole 92 MB catalogue
// and sorted it here: about 11 seconds to the first product on a mid-range phone.
const { typeOptions, byCategory, CLUB_CATEGORIES, HAT_KEYS, SPEC_KEYS, FLEX_ORDER, PREOWNED_SOURCE } = window.ShopEngine;
const COLOUR_SWATCH_HEX = {
  Black: '#222', White: '#fff', Grey: '#9aa19a', Navy: '#1b2a4a',
  Blue: '#2f6fd1', Red: '#c93b3b', Green: '#3fae29', Yellow: '#e6c73f',
  Orange: '#e0812f', Pink: '#e88fb0', Purple: '#7a5cb8', Brown: '#7a5236',
  Tan: '#d2b48c', Beige: '#e8dcc8', Silver: '#c4c8c4', Gold: '#c9a227',
  Khaki: '#8a8154', Olive: '#6c6b3f', Charcoal: '#454a45', Cream: '#f2ecd8',
  Stone: '#ada893',
};
const SPEC_LABELS = { hand: 'Hand', loft: 'Loft', flex: 'Flex', shaft: 'Shaft' };
const CATEGORY_LABELS = { apparel: 'Apparel', shoes: 'Shoes', ball: 'Balls', bag: 'Bags', accessories: 'Accessories' };

const PARAMS = new URLSearchParams(window.location.search);
const START = window.ShopEngine.stateFrom(PARAMS, window.SHOP_FORCE_GROUP);
let baseCategories = START.cats && new Set(START.cats);
let baseSource = START.source;
let activeTypeCheckboxes = new Set(START.types);
let activeBrands = new Set(START.brands);
let activeColours = new Set(START.colours);
let activeAudience = new Set(START.audience);
let activeCondition = new Set(START.condition);
let activeSpecs = Object.fromEntries(SPEC_KEYS.map(k => [k, new Set(START.specs[k])]));
let priceMin = START.min;
let priceMax = START.max;
let sortMode = START.sort;
let searchQuery = START.q;
let currentPage = 1;
let groupNoteHTML = '';
let collapsedGroups = new Set();

function currentState() {
  return {
    cats: baseCategories && [...baseCategories], source: baseSource, types: [...activeTypeCheckboxes], brands: [...activeBrands],
    colours: [...activeColours], audience: [...activeAudience], condition: [...activeCondition],
    specs: Object.fromEntries(SPEC_KEYS.map(k => [k, [...activeSpecs[k]]])), min: priceMin, max: priceMax, sort: sortMode, q: searchQuery, page: currentPage,
  };
}
function currentTypeOptions() { return typeOptions(baseCategories && [...baseCategories]); }
function isTopCategoryTypeMode() { return byCategory(baseCategories && [...baseCategories]); }

// ------------------------------------------------------------ asking for products
let worker = null, askId = 0, shownId = 0, slow = 0;
function engine() {
  if (worker) return worker;
  try {
    worker = new Worker('/js/shop-worker.js?v=20261230');
    worker.onmessage = e => receive(e.data);
    worker.onerror = () => { worker = inPage(); ask(); };
  } catch (e) { worker = inPage(); }
  return worker;
}
// No workers here (very old browsers): the same rules, in the page.
function inPage() {
  return { postMessage: ({ id, state }) => window.ShopCatalog.load(window.ShopEngine.filesFor(state))
    .then(parts => receive(Object.assign(window.ShopEngine.run([].concat(...parts), state), { id, done: true })))
    .catch(err => receive({ id, error: String(err) })) };
}
function ask() {
  askId += 1;
  const grid = document.getElementById('shop-grid');
  clearTimeout(slow);
  slow = setTimeout(() => { grid.style.opacity = '.5'; grid.setAttribute('aria-busy', 'true'); }, 250); // only if it's not instant
  engine().postMessage({ id: askId, state: currentState() });
}
function receive(r) {
  if (r.id < askId) return;
  clearTimeout(slow);
  const grid = document.getElementById('shop-grid');
  if (r.error) {
    console.error('The shop couldn\u2019t load:', r.error);
    grid.style.opacity = ''; grid.removeAttribute('aria-busy');
    if (!shownId) grid.innerHTML = '<p class="empty-state">The shop didn\u2019t load that time. <button type="button" class="btn btn-outline" onclick="location.reload()">Try again</button></p>';
    return;
  }
  draw(r);
}

let drawn = '';
function draw(r) {
  const grid = document.getElementById('shop-grid');
  grid.style.opacity = ''; grid.removeAttribute('aria-busy');
  shownId = r.id || 1;
  currentPage = r.page;
  const html = r.items.map(cardHTML).join('');
  if (html !== drawn) { grid.innerHTML = html; drawn = html; } // the full answer usually matches the first screen: leave it be
  document.getElementById('empty-state').style.display = r.total || r.done === false ? 'none' : 'block';
  const countEl = document.getElementById('shop-result-count');
  if (countEl) countEl.textContent = `${r.total} product${r.total === 1 ? '' : 's'}${r.done === false ? ' so far\u2026' : ''}`;
  renderPagination(r.pages);
  renderActiveChips();
  renderSidebar(r.side);
}

function applyFiltersAndSort(resetPage = true) {
  if (resetPage) currentPage = 1;
  ask();
}

function goToPage(n) {
  currentPage = n;
  applyFiltersAndSort(false);
  const grid = document.getElementById('shop-grid');
  if (grid) grid.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderPagination(totalPages) {
  const el = document.getElementById('shop-pagination');
  if (!el) return;
  if (totalPages <= 1) { el.innerHTML = ''; return; }

  // Keep it to a handful of page links (current +/- 2) plus first/last,
  // rather than potentially hundreds of page-number buttons on the
  // unfiltered catalog.
  const pages = new Set([1, totalPages, currentPage - 1, currentPage, currentPage + 1, currentPage - 2, currentPage + 2]);
  const sorted = [...pages].filter(n => n >= 1 && n <= totalPages).sort((a, b) => a - b);

  let html = `<button type="button" class="page-btn" data-page="${currentPage - 1}" ${currentPage === 1 ? 'disabled' : ''}>\u2039 Prev</button>`;
  let prev = 0;
  sorted.forEach(n => {
    if (prev && n - prev > 1) html += `<span class="page-ellipsis">\u2026</span>`;
    html += `<button type="button" class="page-btn ${n === currentPage ? 'active' : ''}" data-page="${n}">${n}</button>`;
    prev = n;
  });
  html += `<button type="button" class="page-btn" data-page="${currentPage + 1}" ${currentPage === totalPages ? 'disabled' : ''}>Next \u203a</button>`;

  el.innerHTML = html;
  el.querySelectorAll('.page-btn:not([disabled])').forEach(btn => {
    btn.addEventListener('click', () => goToPage(Number(btn.dataset.page)));
  });
}

function renderActiveChips() {
  const wrap = document.getElementById('active-filter-chips');
  if (!wrap) return;
  const chips = [];
  activeTypeCheckboxes.forEach(key => {
    const opts = currentTypeOptions() || [];
    const label = (opts.find(o => o.key === key) || {}).label || key;
    chips.push({ label, remove: () => { activeTypeCheckboxes.delete(key); refreshAfterFilterChange(); } });
  });
  activeBrands.forEach(b => chips.push({ label: b, remove: () => { activeBrands.delete(b); refreshAfterFilterChange(); } }));
  activeColours.forEach(c => chips.push({ label: c, remove: () => { activeColours.delete(c); refreshAfterFilterChange(); } }));
  activeAudience.forEach(a => chips.push({ label: a, remove: () => { activeAudience.delete(a); refreshAfterFilterChange(); } }));
  activeCondition.forEach(c => chips.push({ label: c, remove: () => { activeCondition.delete(c); refreshAfterFilterChange(); } }));
  SPEC_KEYS.forEach(k => activeSpecs[k].forEach(v => chips.push({ label: k === 'hand' ? v + '-handed' : v, remove: () => { activeSpecs[k].delete(v); refreshAfterFilterChange(); } })));
  if (priceMin !== null || priceMax !== null) {
    chips.push({
      label: `${money(priceMin || 0)} \u2013 ${money(priceMax || 99999)}`,
      remove: () => { priceMin = null; priceMax = null; refreshAfterFilterChange(); }
    });
  }
  wrap.innerHTML = chips.map((c, i) => `<span class="active-filter-chip" data-i="${i}">${c.label} <button type="button" aria-label="Remove filter">\u2715</button></span>`).join('');
  wrap.querySelectorAll('.active-filter-chip button').forEach((btn, i) => {
    btn.addEventListener('click', chips[i].remove);
  });
}

function refreshAfterFilterChange() {
  renderCategoryBanner();
  applyFiltersAndSort();
  updateURL();
}

function buildOptionList(id, options, activeSet, extra) {
  if (!options.length) return `<p style="color:var(--muted);font-size:12px;">None available in this view.</p>`;
  return `<div class="filter-option-list">` + options.map(o => `
    <label class="filter-option">
      <input type="checkbox" data-group="${id}" value="${o.key}" ${activeSet.has(o.key) ? 'checked' : ''}>
      ${extra ? extra(o.key) : ''}${o.label}
      <span class="count">${o.count}</span>
    </label>`).join('') + `</div>`;
}

function renderSidebar(side) {
  const sidebar = document.getElementById('filter-sidebar-body');
  if (!sidebar) return;

  if (!side) return;

  const typeOptsRaw = currentTypeOptions();
  let typeSection = '';
  if (typeOptsRaw) {
    const counted = typeOptsRaw.map(o => ({
      ...o,
      count: (side.type || {})[o.key] || 0
    })).filter(o => o.count > 0 || activeTypeCheckboxes.has(o.key));
    typeSection = `
      <div class="filter-group" data-group-name="type">
        <div class="filter-group-head">Product Type <span class="chevron">\u25be</span></div>
        <div class="filter-group-body">${buildOptionList('type', counted, activeTypeCheckboxes)}</div>
      </div>`;
  }

  const brandOpts = Object.entries(side.brand)
    .filter(([b]) => b !== 'Other')
    .map(([key, count]) => ({ key, label: key, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 20);

  let colourSection = '';
  if (side.colour) {
    const colourOpts = Object.entries(side.colour)
      .map(([key, count]) => ({ key, label: key, count }))
      .sort((a, b) => b.count - a.count);
    colourSection = `
      <div class="filter-group" data-group-name="colour">
        <div class="filter-group-head">Colour <span class="chevron">\u25be</span></div>
        <div class="filter-group-body">${buildOptionList('colour', colourOpts, activeColours, key => `<span class="swatch" style="background:${COLOUR_SWATCH_HEX[key] || '#ccc'}"></span>`)}</div>
      </div>`;
  }

  const audienceOrder = ['Male', 'Female', 'Junior'];
  const audienceOpts = audienceOrder
    .map(key => ({ key, label: key, count: side.audience[key] || 0 }));
  const audienceSection = `
    <div class="filter-group" data-group-name="audience">
      <div class="filter-group-head">Audience <span class="chevron">\u25be</span></div>
      <div class="filter-group-body">${buildOptionList('audience', audienceOpts, activeAudience)}</div>
    </div>`;

  // Same "always shown, never count-gated" treatment as Audience — a
  // permanent global toggle rather than something that disappears when
  // the current view happens to have zero preowned items.
  const conditionOrder = baseSource === 'awin-callawaypreowned'
    ? ['Like New', 'Very Good', 'Good', 'Average', 'Used', 'Ex-demo', 'Preowned']
    : ['New', 'Preowned'];
  const conditionOpts = conditionOrder
    .map(key => ({ key, label: key, count: side.condition[key] || 0 }));
  const conditionSection = `
    <div class="filter-group" data-group-name="condition">
      <div class="filter-group-head">Condition <span class="chevron">\u25be</span></div>
      <div class="filter-group-body">${buildOptionList('condition', conditionOpts, activeCondition)}</div>
    </div>`;

  let specSections = '';
  if (side.specs) {
    SPEC_KEYS.forEach(k => {
      const counts = side.specs[k];
      let keys = Object.keys(counts);
      if (k === 'loft') keys.sort((a, b) => parseFloat(a) - parseFloat(b));
      else if (k === 'flex') keys.sort((a, b) => FLEX_ORDER.indexOf(a) - FLEX_ORDER.indexOf(b));
      else keys.sort((a, b) => counts[b] - counts[a]);
      activeSpecs[k].forEach(v => { if (!keys.includes(v)) keys.push(v); });
      if (k === 'loft') keys = keys.filter(v => counts[v] >= 3 || activeSpecs[k].has(v));
      if (!keys.length) return;
      const opts = keys.map(v => ({ key: v, label: k === 'hand' ? v + '-handed' : v, count: counts[v] || 0 }));
      specSections += `
    <div class="filter-group" data-group-name="${k}">
      <div class="filter-group-head">${SPEC_LABELS[k]} <span class="chevron">\u25be</span></div>
      <div class="filter-group-body">${buildOptionList(k, opts, activeSpecs[k])}</div>
    </div>`;
    });
  }

  const lo = side.lo, hi = side.hi;

  sidebar.innerHTML = `
    ${typeSection}
    <div class="filter-group" data-group-name="brand">
      <div class="filter-group-head">Brand <span class="chevron">\u25be</span></div>
      <div class="filter-group-body">${buildOptionList('brand', brandOpts, activeBrands)}</div>
    </div>
    ${audienceSection}
    ${conditionSection}
    ${specSections}
    <div class="filter-group" data-group-name="price">
      <div class="filter-group-head">Price <span class="chevron">\u25be</span></div>
      <div class="filter-group-body">
        <div class="price-range-inputs">
          <input type="number" id="price-min-input" aria-label="Lowest price" placeholder="\u00a3${lo}" value="${priceMin !== null ? priceMin : ''}" min="0">
          <span>\u2013</span>
          <input type="number" id="price-max-input" aria-label="Highest price" placeholder="\u00a3${hi}" value="${priceMax !== null ? priceMax : ''}" min="0">
        </div>
      </div>
    </div>
    ${colourSection}
  `;

  sidebar.querySelectorAll('.filter-group').forEach(g => {
    if (collapsedGroups.has(g.dataset.groupName)) g.classList.add('collapsed');
  });

  sidebar.querySelectorAll('input[type="checkbox"]').forEach(cb => {
    cb.addEventListener('change', () => {
      const group = cb.dataset.group;
      const targetSet = group === 'type' ? activeTypeCheckboxes : group === 'brand' ? activeBrands : group === 'audience' ? activeAudience : group === 'condition' ? activeCondition : activeSpecs[group] ? activeSpecs[group] : activeColours;
      if (cb.checked) targetSet.add(cb.value); else targetSet.delete(cb.value);
      if (group === 'type') renderCategoryBanner();
      applyFiltersAndSort();
      updateURL();
    });
  });

  const minInput = document.getElementById('price-min-input');
  const maxInput = document.getElementById('price-max-input');
  function commitPrice() {
    priceMin = minInput.value ? Number(minInput.value) : null;
    priceMax = maxInput.value ? Number(maxInput.value) : null;
    applyFiltersAndSort();
    updateURL();
  }
  minInput.addEventListener('change', commitPrice);
  maxInput.addEventListener('change', commitPrice);

  sidebar.querySelectorAll('.filter-group-head').forEach(head => {
    head.addEventListener('click', () => {
      const group = head.parentElement;
      const name = group.dataset.groupName;
      group.classList.toggle('collapsed');
      if (group.classList.contains('collapsed')) collapsedGroups.add(name);
      else collapsedGroups.delete(name);
    });
  });
}

function updateURL() {
  const params = new URLSearchParams(window.location.search);
  if (activeBrands.size) params.set('brand', [...activeBrands].join(',')); else params.delete('brand');
  if (activeColours.size) params.set('colour', [...activeColours].join(',')); else params.delete('colour');
  if (activeAudience.size) params.set('audience', [...activeAudience].join(',')); else params.delete('audience');
  if (activeCondition.size) params.set('condition', [...activeCondition].join(',')); else params.delete('condition');
  SPEC_KEYS.forEach(k => { if (activeSpecs[k].size) params.set(k, [...activeSpecs[k]].join(',')); else params.delete(k); });
  if (activeTypeCheckboxes.size) params.set('types', [...activeTypeCheckboxes].join(',')); else params.delete('types');
  if (priceMin !== null) params.set('pricemin', priceMin); else params.delete('pricemin');
  if (priceMax !== null) params.set('pricemax', priceMax); else params.delete('pricemax');
  if (sortMode !== 'featured') params.set('sort', sortMode); else params.delete('sort');
  history.replaceState(null, '', '?' + params.toString());
}

function effectiveSingleCategory() {
  if (baseCategories && baseCategories.size === 1) {
    const only = [...baseCategories][0];
    if (only === 'apparel' || only === 'accessories') return null;
    return only;
  }
  if (isTopCategoryTypeMode() && activeTypeCheckboxes.size === 1) {
    return [...activeTypeCheckboxes][0];
  }
  return null;
}

function bannerGroupKey() {
  if (!baseCategories) return 'all';
  if ([...baseCategories].every(c => CLUB_CATEGORIES.includes(c)) && baseCategories.size > 1) return 'clubs';
  if (baseCategories.size === 1) return [...baseCategories][0];
  return null;
}

function renderCategoryBanner() {
  const el = document.getElementById('category-banner');
  if (!el) return;

  if (baseSource === 'awin-callawaypreowned') {
    el.innerHTML = `
      <div class="theme-banner">
        <h2>\u267b\ufe0f Preowned & Trade Ins</h2>
        <p>Second-hand clubs, ex-demo stock and trade-ins from multiple UK retailers \u2014 kept in their own
        section deliberately, since used prices work differently to new retail and mixing the
        two would distort genuine price comparisons. Each card shows its condition: a grade where the
        retailer gives one (Like New to Average), otherwise Used or Ex-demo.</p>
        <p class="tagline">Real Secondhand Prices.<span class="quip"> Kept Separate, On Purpose.</span></p>
      </div>` + (groupNoteHTML || '');
    return;
  }

  const singleCategory = effectiveSingleCategory();
  const key = singleCategory || bannerGroupKey();
  const data = key && window.GOLFPRICE_CATEGORY_BANNERS && window.GOLFPRICE_CATEGORY_BANNERS[key];
  if (!data) {
    el.innerHTML = groupNoteHTML || '';
    return;
  }
  const retailerBtn = data.retailer
    ? `<a href="${data.retailer.url}" class="btn btn-outline" rel="sponsored noopener" target="_blank">Also shop ${data.label} at ${data.retailer.name} \u2197</a>`
    : '';
  el.innerHTML = `
    <div class="theme-banner">
      <h2>${data.icon} ${data.label}</h2>
      <p>${data.blurb}</p>
      <p class="tagline">${data.tagline} <span class="quip">${data.quip}</span></p>
      ${retailerBtn}
    </div>` + (groupNoteHTML || '');
}

// SEO: dynamic canonical URL + title + meta description per view.
//
// Real problem this fixes: an audit of Google Search Console found 25
// pages flagged "Duplicate without user-selected canonical" -- shop.html
// is one template reused across 30+ different query-string combinations
// (nav dropdowns, hub-page grids, homepage banners), every one of them
// previously sharing the exact same static title and description. With
// no canonical tag anywhere on the site either, Google had no signal to
// tell these apart and was leaving almost all of them unindexed.
//
// The fix has two parts, and both matter -- a canonical tag alone just
// picks a survivor among identical-looking pages, it doesn't make any
// of them worth indexing on their own:
//   1. Genuinely distinct, search-worthy views (a real top-level
//      category like Drivers, the whole Clubs umbrella, the Preowned
//      view) get a SELF-referencing canonical plus their own real
//      title/description, informed by how people actually search for
//      this (checked real competitor titles: "[Category] Deals UK",
//      "Compare [Category] Prices", "[Category] Sale" are the dominant
//      patterns -- so titles follow that shape rather than generic
//      internal naming).
//   2. Narrower on-site refinements (a specific accessory sub-type, a
//      brand/colour/price filter, a single retailer's view, a search
//      query) are on-site navigation, not distinct search intents --
//      these canonicalize back to their parent category page instead of
//      trying to rank on their own.
//
// Category copy is honest, not hyped, consistent with the rest of the
// site: real comparison, real tracked prices, no invented "up to X%"
// claims here.
const CATEGORY_SEO = {
  driver:   { label: 'Golf Drivers', desc: 'Compare golf driver prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  wood:     { label: 'Fairway Woods', desc: 'Compare fairway wood prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  hybrid:   { label: 'Golf Hybrids', desc: 'Compare golf hybrid prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  irons:    { label: 'Golf Irons', desc: 'Compare golf iron prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  wedge:    { label: 'Golf Wedges', desc: 'Compare golf wedge prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  putter:   { label: 'Golf Putters', desc: 'Compare golf putter prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  sets:     { label: 'Golf Club Sets', desc: 'Compare golf club set prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  ball:     { label: 'Golf Balls', desc: 'Compare golf ball prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  bag:      { label: 'Golf Bags', desc: 'Compare golf bag prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  apparel:  { label: 'Golf Apparel', desc: 'Compare golf clothing and apparel prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  shoes:    { label: 'Golf Shoes', desc: 'Compare golf shoe prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
  accessories: { label: 'Golf Accessories', desc: 'Compare golf accessory prices across UK retailers in one place — real tracked prices, genuine discounts only.' },
};

function setMeta(canonicalUrl, title, description) {
  let link = document.querySelector('link[rel="canonical"]');
  if (!link) {
    link = document.createElement('link');
    link.setAttribute('rel', 'canonical');
    document.head.appendChild(link);
  }
  link.setAttribute('href', canonicalUrl);

  if (title) document.title = title;

  if (description) {
    let meta = document.querySelector('meta[name="description"]');
    if (!meta) {
      meta = document.createElement('meta');
      meta.setAttribute('name', 'description');
      document.head.appendChild(meta);
    }
    meta.setAttribute('content', description);
  }
}

function updateSeoMeta(params, categoryParam, validCategory, groupParam) {
  const BASE = 'https://golfpriceai.com/shop.html';
  const hasDeeperFacet = ['types', 'brand', 'colour', 'audience', 'condition', 'pricemin', 'pricemax', 'label', 'hand', 'loft', 'flex', 'shaft'].some(k => params.get(k))
    || (params.get('sort') && params.get('sort') !== 'featured')
    || params.get('q');
  const sourceParam = params.get('source');

  // Preowned & Trade Ins is a genuinely distinct, real search intent
  // (people search "used golf clubs UK" / "preowned golf clubs") --
  // worth its own indexed page, unlike a single-retailer browse view.
  if (sourceParam === 'awin-callawaypreowned' && !hasDeeperFacet) {
    setMeta(
      `${BASE}?source=awin-callawaypreowned`,
      'Preowned & Trade-In Golf Clubs UK — GolfPrice AI',
      'Genuine preowned and trade-in golf clubs from UK retailers, with real condition grading — compared in one place.'
    );
    return;
  }

  // Any other retailer-specific view, or any deeper facet (a search
  // query, a brand/colour/price filter, a narrow accessory sub-type)
  // is on-site navigation, not a distinct search intent -- canonicalize
  // back to the relevant category (or bare Shop All Deals) rather than
  // letting Google try to index every narrow combination separately.
  if (sourceParam || hasDeeperFacet) {
    const parentUrl = (categoryParam && validCategory) ? `${BASE}?category=${encodeURIComponent(categoryParam)}` : BASE;
    setMeta(parentUrl, null, null);
    return;
  }

  if (groupParam === 'clubs') {
    setMeta(
      `${BASE}?group=clubs`,
      'Golf Clubs Deals UK — Compare Real Prices | GolfPrice AI',
      'Compare golf club prices across UK retailers — drivers, irons, putters and more, all in one place. Real tracked prices, genuine discounts only.'
    );
    return;
  }

  if (categoryParam && validCategory && CATEGORY_SEO[categoryParam]) {
    const c = CATEGORY_SEO[categoryParam];
    setMeta(
      `${BASE}?category=${encodeURIComponent(categoryParam)}`,
      `${c.label} Deals UK — Compare Real Prices | GolfPrice AI`,
      c.desc
    );
    return;
  }

  // Bare Shop All Deals -- self-canonical, existing static title/description left as-is.
  setMeta(BASE, null, null);
}

let typing = 0;
document.getElementById('shop-search-form').addEventListener('submit', e => e.preventDefault());
document.getElementById('shop-search-input').addEventListener('input', e => {
  searchQuery = e.target.value;
  clearTimeout(typing);
  typing = setTimeout(() => applyFiltersAndSort(), 180); // wait for a pause in the typing
});

const sortSelectEl = document.getElementById('sort-select');
if (sortSelectEl) {
  sortSelectEl.addEventListener('change', () => {
    sortMode = sortSelectEl.value;
    applyFiltersAndSort();
    updateURL();
  });
}

const clearAllBtn = document.getElementById('filter-clear-all');
if (clearAllBtn) {
  clearAllBtn.addEventListener('click', () => {
    activeTypeCheckboxes = new Set();
    activeBrands = new Set();
    activeColours = new Set();
    activeAudience = new Set();
    activeCondition = new Set();
    activeSpecs = { hand: new Set(), loft: new Set(), flex: new Set(), shaft: new Set() };
    priceMin = null;
    priceMax = null;
    refreshAfterFilterChange();
  });
}

const mobileToggle = document.getElementById('mobile-filter-toggle');
if (mobileToggle) {
  mobileToggle.addEventListener('click', () => {
    document.getElementById('filter-sidebar').classList.toggle('open');
  });
}

// ------------------------------------------------------------ the first screen
(function () {
  const categoryParam = PARAMS.get('category');
  const validCategory = !!(baseCategories && baseCategories.size === 1);
  updateSeoMeta(PARAMS, categoryParam, validCategory, PARAMS.get('group'));

  const labelParam = PARAMS.get('label');
  if (labelParam && categoryParam) {
    const isClub = CLUB_CATEGORIES.includes(categoryParam);
    const hub = isClub ? 'clubs.html' : (categoryParam === 'apparel' || categoryParam === 'shoes') ? 'apparel.html' : 'accessories.html';
    const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    groupNoteHTML = `<p id="group-note" style="color:var(--muted);font-size:14px;margin:8px 0 0;"><a href="index.html" style="color:var(--muted);">Home</a> / <a href="${hub}" style="color:var(--muted);">${isClub ? 'Clubs' : esc(CATEGORY_LABELS[categoryParam] || categoryParam)}</a> / <strong>${esc(labelParam)}</strong> \u00b7 <a href="shop.html?category=${encodeURIComponent(categoryParam)}" style="color:var(--green);font-weight:600;">clear filter \u00d7</a></p>`;
  }
  const sortSelect = document.getElementById('sort-select');
  if (sortSelect) sortSelect.value = sortMode;
  if (searchQuery) document.getElementById('shop-search-input').value = searchQuery;
  renderCategoryBanner();

  // Most ways in have a ready-made first screen (data/shop/first/). Show it, then fetch the rest once they start to
  // look around, or after a few seconds on a single category. A phone that only glances never downloads the catalogue.
  const name = window.ShopEngine.firstName(START);
  if (!name) { ask(); return; }
  let begun = false;
  const begin = () => {
    if (begun) return;
    begun = true;
    ['pointerdown', 'keydown', 'scroll'].forEach(t => removeEventListener(t, begin));
    if (!askId) ask();
  };
  fetch('/data/shop/first/' + name + '.json').then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(r => {
    if (askId) return; // they were quicker than us
    draw(r);
    ['pointerdown', 'keydown', 'scroll'].forEach(t => addEventListener(t, begin, { passive: true }));
    if (window.ShopEngine.filesFor(START).length === 1) setTimeout(begin, 4000);
  }).catch(begin);
})();
