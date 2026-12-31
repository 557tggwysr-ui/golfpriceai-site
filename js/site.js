/* GolfPrice AI — site-wide behaviour for the header, menus, search
   suggestions, footer and deal-click tracking. The HTML these work on is
   written by scripts/site_chrome.py. No libraries, no build step. */

/* Crawlers that render pages (Meta's link-preview indexer, search bots, speed tests) don't send our anonymous
   counts: they'd swamp the free worker and aren't visitors (3 Dec 2026). */
try {
  if (navigator.webdriver || /bot|crawl|spider|slurp|preview|webindexer|facebookexternalhit|headless|lighthouse|pagespeed|inspectiontool/i.test(navigator.userAgent || '')) {
    var gpSB = navigator.sendBeacon ? navigator.sendBeacon.bind(navigator) : null;
    navigator.sendBeacon = function (u, d) { return /workers\.dev/.test(String(u)) ? true : (gpSB ? gpSB(u, d) : false); };
  }
} catch (e) { /* fine */ }

(function () {
  'use strict';

  var yearEl = document.getElementById('year');
  if (yearEl) yearEl.textContent = new Date().getFullYear();

  var DESKTOP = window.matchMedia('(min-width: 1080px)');
  var header = document.getElementById('gp-header');
  if (!header) return;

  /* ------------------------------------------------------------ desktop menus */
  var items = Array.prototype.slice.call(header.querySelectorAll('.gp-nav-item'));
  var closeTimer = null;

  function setOpen(item, open) {
    item.classList.toggle('is-open', open);
    var trigger = item.querySelector('.gp-nav-link');
    if (trigger) trigger.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  function closeAll(except) {
    items.forEach(function (i) { if (i !== except) setOpen(i, false); });
  }

  items.forEach(function (item) {
    var trigger = item.querySelector('.gp-nav-link');
    item.addEventListener('mouseenter', function () {
      if (!DESKTOP.matches) return;
      clearTimeout(closeTimer);
      closeAll(item);
      setOpen(item, true);
    });
    item.addEventListener('mouseleave', function () {
      if (!DESKTOP.matches) return;
      closeTimer = setTimeout(function () { setOpen(item, false); }, 160);
    });
    // Deal Tools is a button: click or tap toggles it.
    if (trigger.tagName === 'BUTTON') {
      trigger.addEventListener('click', function () {
        var open = !item.classList.contains('is-open');
        closeAll(item);
        setOpen(item, open);
      });
    }
    // Keyboard: arrow down on a section opens it and moves into the list.
    trigger.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        closeAll(item);
        setOpen(item, true);
        var first = item.querySelector('.gp-drop a');
        if (first) first.focus();
      }
    });
    item.addEventListener('focusout', function (e) {
      if (!item.contains(e.relatedTarget)) setOpen(item, false);
    });
  });

  document.addEventListener('click', function (e) {
    if (!e.target.closest || !e.target.closest('.gp-nav-item')) closeAll();
    if (searchPanel && !searchPanel.hidden && !e.target.closest('.gp-search-panel, .gp-search-btn')) toggleSearch(false);
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    var openItem = items.filter(function (i) { return i.classList.contains('is-open'); })[0];
    if (openItem) { setOpen(openItem, false); openItem.querySelector('.gp-nav-link').focus(); }
    if (searchPanel && !searchPanel.hidden) { toggleSearch(false); searchBtn.focus(); }
    if (menu && !menu.hidden) toggleMenu(false);
  });

  /* ------------------------------------------------------------ Shop menu drop counts */
  // "518 genuine drops" on the Shop photos. Fetched the first time someone
  // opens the Shop menu, so ordinary page loads stay light.
  var shopCounts = false;
  function loadShopCounts() {
    if (shopCounts) return;
    shopCounts = true;
    fetch('/data/curated-views.json').then(function (r) { return r.json(); }).then(function (d) {
      var g = ((d.home || {}).stats || {}).genuineDrops || {};
      Object.keys(g).forEach(function (k) {
        if (!g[k]) return;
        var n = Number(g[k]).toLocaleString('en-GB');
        document.querySelectorAll('.gp-shop-pill[data-drops="' + k + '"]').forEach(function (el) { el.textContent = n + ' genuine drops'; el.hidden = false; });
        document.querySelectorAll('.gp-shop-row [data-drops-short="' + k + '"]').forEach(function (el) { el.textContent = n + ' drops'; el.hidden = false; });
      });
    }).catch(function () { shopCounts = false; });
  }
  // "Biggest drop today": the day's biggest genuine drop (data/biggest-drop.json,
  // written by scripts/drops_page.py every 6 hours). Loaded with the counts.
  var bigLoaded = false;
  function loadBiggest() {
    if (bigLoaded) return;
    bigLoaded = true;
    fetch('/data/biggest-drop.json').then(function (r) { return r.json(); }).then(function (d) {
      var p = function (n) { return '£' + Number(n).toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); };
      function fill(a, x, imgSel) {
        var set = function (k, v) { var el = a.querySelector('[data-big="' + k + '"]'); if (el) el.textContent = v; };
        var per = x.unit ? ' ' + x.unit : '';
        a.href = x.url;
        if (x.external) { a.target = '_blank'; a.rel = 'sponsored nofollow noopener'; }
        set('name', x.name); set('now', p(x.now)); set('was', (a.classList.contains('gp-big') ? 'was ' : '') + p(x.was) + per);
        var box = a.querySelector(imgSel);
        if (box && x.image && !box.firstChild) { var img = new Image(); img.alt = ''; img.referrerPolicy = 'no-referrer'; img.onerror = function () { box.innerHTML = ''; }; img.src = x.image; box.appendChild(img); }
        a.hidden = false;
      }
      // Phone menu: the day's biggest drop overall.
      document.querySelectorAll('.gp-big').forEach(function (a) {
        if (d.drop) fill(a, d.drop, '.gp-big-img');
        else if (d.week) {
          var n = a.querySelector('[data-big="name"]'); if (n) n.textContent = d.week + ' genuine price drops this week';
          var w = a.querySelector('[data-big="was"]'); if (w) w.textContent = 'Checked against our own price history';
          var o = a.querySelector('[data-big="now"]'); if (o) o.textContent = 'See them all';
          a.hidden = false;
        }
      });
      // Desktop Shop menu: the biggest drop under each column.
      document.querySelectorAll('.gp-cat-drop').forEach(function (a) {
        var x = (d.cats || {})[a.getAttribute('data-cat')];
        if (x) fill(a, x, '.gp-cat-img');
      });
    }).catch(function () { bigLoaded = false; });
  }
  var shopItem = header.querySelector('.gp-nav-item[data-section="shop"]');
  if (shopItem) {
    shopItem.addEventListener('mouseenter', function () { loadShopCounts(); loadBiggest(); });
    shopItem.addEventListener('focusin', function () { loadShopCounts(); loadBiggest(); });
  }
  document.querySelectorAll('.gp-acc[data-section="shop"] .gp-acc-btn').forEach(function (b) { b.addEventListener('click', function () { loadShopCounts(); loadBiggest(); }); });

  /* ------------------------------------------------------------ which section are we in? */
  (function markActive() {
    var path = location.pathname.replace(/\/index\.html$/, '/');
    var params = new URLSearchParams(location.search);
    var cat = params.get('category');
    // Pages can name their section directly (the /prices/ pages do).
    var section = document.body.getAttribute('data-section') || null;
    var clubCats = ['driver', 'wood', 'hybrid', 'irons', 'wedge', 'putter', 'sets'];
    if (section) { /* already known */ }
    else if (/\/(clubs|find-your-fit)\.html$/.test(path) || params.get('group') === 'clubs' ||
        clubCats.indexOf(cat) !== -1 || params.get('source') === 'awin-callawaypreowned') section = 'clubs';
    else if (/\/apparel\.html$/.test(path) || cat === 'apparel' || cat === 'shoes') section = 'apparel';
    else if (/\/accessories\.html$/.test(path) || cat === 'accessories' || cat === 'ball' || cat === 'bag') section = 'accessories';
    else if (/\/(build-your-bag|receipts|complete-the-look|best-time-to-buy|complete-the-kit|back-in-stock|fairway-index)\.html$/.test(path)) section = 'tools';
    if (/^\/shop\/$/.test(path) || /\/shop\.html$/.test(path)) section = section || 'shop';
    // Clubs, Apparel and Accessories all live under Shop now.
    if (section === 'clubs' || section === 'apparel' || section === 'accessories') section = 'shop';
    if (!section) return;
    var el = header.querySelector('.gp-nav-item[data-section="' + section + '"]');
    if (el) {
      el.classList.add('is-active');
      el.querySelector('.gp-nav-link').setAttribute('aria-current', 'true');
    }
  })();

  /* ------------------------------------------------------------ header search panel */
  var searchBtn = header.querySelector('.gp-search-btn');
  var searchPanel = document.getElementById('gp-search-panel');
  function toggleSearch(open) {
    if (!searchPanel) return;
    searchPanel.hidden = !open;
    searchBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open) {
      closeAll();
      var input = searchPanel.querySelector('input');
      setTimeout(function () { input.focus(); }, 30);
    }
  }
  if (searchBtn) {
    searchBtn.addEventListener('click', function () {
      // On the homepage the hero already has a big search box: use that.
      var hero = document.getElementById('search-input');
      if (hero && hero.getBoundingClientRect().bottom > 80 && window.scrollY < 400) {
        hero.focus();
        return;
      }
      toggleSearch(searchPanel.hidden);
    });
  }

  /* ------------------------------------------------------------ phone menu */
  var menu = document.getElementById('gp-menu');
  var menuBtn = header.querySelector('.gp-menu-btn');
  function toggleMenu(open) {
    if (!menu) return;
    menu.hidden = !open;
    menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    document.body.classList.toggle('gp-lock', open);
    if (open) menu.querySelector('.gp-menu-close').focus();
    else menuBtn.focus();
  }
  if (menu && menuBtn) {
    menuBtn.addEventListener('click', function () { toggleMenu(true); loadShopCounts(); loadBiggest(); });
    menu.querySelector('.gp-menu-close').addEventListener('click', function () { toggleMenu(false); });
    var accBtns = Array.prototype.slice.call(menu.querySelectorAll('.gp-acc-btn'));
    accBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var open = btn.getAttribute('aria-expanded') !== 'true';
        accBtns.forEach(function (b) {
          b.setAttribute('aria-expanded', 'false');
          b.nextElementSibling.hidden = true;
        });
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        btn.nextElementSibling.hidden = !open;
      });
    });
    // Open the section you're already in.
    var active = header.querySelector('.gp-nav-item.is-active');
    if (active) {
      var acc = menu.querySelector('.gp-acc[data-section="' + active.getAttribute('data-section') + '"] .gp-acc-btn');
      if (acc) { acc.setAttribute('aria-expanded', 'true'); acc.nextElementSibling.hidden = false; }
    }
    // Close the menu if the screen grows to desktop size.
    DESKTOP.addEventListener && DESKTOP.addEventListener('change', function (e) { if (e.matches && !menu.hidden) toggleMenu(false); });
  }

  /* ------------------------------------------------------------ footer (phone accordions) */
  Array.prototype.slice.call(document.querySelectorAll('.gp-foot-head')).forEach(function (btn) {
    btn.addEventListener('click', function () {
      if (window.matchMedia('(min-width: 901px)').matches) return;
      btn.setAttribute('aria-expanded', btn.getAttribute('aria-expanded') === 'true' ? 'false' : 'true');
    });
  });

  /* ------------------------------------------------------------ search suggestions */
  var CATEGORIES = [
    ['Drivers', '/shop.html?category=driver&label=Drivers', 'driver drivers'],
    ['Fairway woods', '/shop.html?category=wood&label=Fairway+Woods', 'fairway wood woods 3 wood 5 wood'],
    ['Hybrids', '/shop.html?category=hybrid&label=Hybrids', 'hybrid hybrids rescue utility'],
    ['Irons', '/shop.html?category=irons&label=Irons', 'irons iron set'],
    ['Wedges', '/shop.html?category=wedge&label=Wedges', 'wedge wedges sand lob gap'],
    ['Putters', '/shop.html?category=putter&label=Putters', 'putter putters'],
    ['Club sets', '/shop.html?category=sets&label=Sets', 'set sets package beginner'],
    ['Golf balls', '/shop.html?category=ball&label=Golf+Balls', 'ball balls golf balls dozen'],
    ['Golf bags', '/shop.html?category=bag', 'bag bags stand cart carry'],
    ['Golf shoes', '/shop.html?category=shoes', 'shoe shoes spikeless footwear'],
    ['Polo shirts', '/shop.html?category=apparel&types=polo&label=Polo+Tees', 'polo polos shirt shirts top tops'],
    ['Trousers', '/shop.html?category=apparel&types=trousers&label=Bottoms', 'trousers pants bottoms chinos joggers'],
    ['Outerwear', '/shop.html?category=apparel&types=jacket,hoodie,base-layer&label=Outerwear', 'jacket jackets waterproof hoodie midlayer layer quarter zip'],
    ['Caps and hats', '/shop.html?category=apparel&types=cap&label=Caps+%26+Hats', 'cap caps hat hats headwear'],
    ['Beanies and bobble hats', '/shop.html?category=apparel&types=beanie,bobble-hat&label=Beanies+%26+Bobble+Hats', 'beanie beanies bobble bobble hat winter hat'],
    ['Bucket and sun hats', '/shop.html?category=apparel&types=bucket-hat&label=Bucket+%26+Sun+Hats', 'bucket bucket hat sun hat rain hat aussie'],
    ['Visors', '/shop.html?category=apparel&types=visor&label=Visors', 'visor visors'],
    ['GPS watches', '/shop.html?category=accessories&types=gps-watch&label=GPS+Watches', 'gps watch watches garmin'],
    ['Rangefinders', '/shop.html?category=accessories&types=rangefinder&label=Rangefinders', 'rangefinder rangefinders laser bushnell'],
    ['Push and electric trolleys', '/shop.html?category=accessories&types=pushcart&label=Push+Carts', 'trolley trolleys push cart electric motocaddy'],
    ['Gloves', '/shop.html?category=accessories&types=glove&label=Gloves', 'glove gloves'],
    ['Launch monitors', '/shop.html?category=accessories&types=launch-monitor&label=Launch+Monitors+%26+Simulators', 'launch monitor simulator'],
    ['Left-handed clubs', '/shop.html?group=clubs&q=left+hand', 'left handed left-handed lefty lh'],
    ['Preowned clubs', '/shop.html?source=awin-callawaypreowned', 'preowned pre-owned used second hand trade in']
  ];
  var TYPE_LABEL = {
    driver: 'Driver', wood: 'Fairway wood', hybrid: 'Hybrid', irons: 'Iron set', wedge: 'Wedge', putter: 'Putter',
    bag: 'Golf bag', ball: 'Golf balls', 'electric-trolley': 'Trolley', rangefinder: 'Rangefinder',
    'launch-monitor': 'Launch monitor', 'gps-watch': 'GPS watch'
  };
  // Which shop category a model's listings live in, so a suggestion only searches there.
  var TYPE_CATEGORY = {
    driver: 'driver', wood: 'wood', hybrid: 'hybrid', irons: 'irons', wedge: 'wedge', putter: 'putter',
    bag: 'bag', ball: 'ball', 'electric-trolley': 'accessories', rangefinder: 'accessories',
    'launch-monitor': 'accessories', 'gps-watch': 'accessories'
  };
  var index = null, indexPromise = null;
  function loadIndex() {
    if (!indexPromise) {
      indexPromise = fetch('/data/search-suggest.json')
        .then(function (r) { return r.ok ? r.json() : { m: [] }; })
        .then(function (d) {
          index = (d.m || []).map(function (m) { return { name: m[0], type: m[1], n: m[2], q: m[3] || m[0].toLowerCase().replace(/[^a-z0-9.]+/g, ' ').trim(), lc: m[0].toLowerCase(), page: m[4] || null }; });
          return index;
        })
        .catch(function () { index = []; return index; });
    }
    return indexPromise;
  }
  function norm(s) { return s.toLowerCase().replace(/[^a-z0-9.£ ]+/g, ' ').replace(/\s+/g, ' ').trim(); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function boldTokens(name, tokens) {
    var out = esc(name);
    tokens.forEach(function (t) {
      if (!t) return;
      var re = new RegExp('(^|[^a-z0-9])(' + t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'i');
      out = out.replace(re, '$1<strong>$2</strong>');
    });
    return out;
  }

  function findProducts(q) {
    var tokens = norm(q).split(' ').filter(Boolean);
    if (!tokens.length || !index) return [];
    var hits = [];
    for (var i = 0; i < index.length && hits.length < 400; i++) {
      var m = index[i];
      var words = m.lc.replace(/[^a-z0-9.]+/g, ' ').split(' ');
      var ok = tokens.every(function (t) {
        return words.some(function (w) { return w.indexOf(t) === 0; }) || (t.length > 3 && m.lc.indexOf(t) !== -1);
      });
      if (ok) hits.push(m);
    }
    // Names that contain what was typed, as typed ("pro v" in "Pro V1"), first.
    var phrase = tokens.join(' ');
    hits.forEach(function (m) { m.s = (m.lc.replace(/[^a-z0-9.]+/g, ' ').indexOf(phrase) !== -1 ? 1000 : 0) + m.n; });
    hits.sort(function (a, b) { return (b.s - a.s) || (a.name.length - b.name.length); });
    return hits.slice(0, 5);
  }
  function findCategories(q) {
    var n = norm(q);
    if (n.length < 2) return [];
    return CATEGORIES.filter(function (c) {
      return c[2].split(' ').some(function (k) { return k.indexOf(n) === 0 || n.indexOf(k) === 0 && k.length > 3; })
        || c[0].toLowerCase().indexOf(n) === 0;
    }).slice(0, 3);
  }

  function attachSuggest(form) {
    var input = form.querySelector('input');
    var box = form.querySelector('.gp-suggest');
    if (!input || !box) return;
    var rows = [], activeIdx = -1, lastQ = '';

    function close() { box.hidden = true; activeIdx = -1; input.setAttribute('aria-expanded', 'false'); }
    function setActive(i) {
      rows.forEach(function (r, k) { r.classList.toggle('is-active', k === i); });
      activeIdx = i;
    }
    function renderRecent() {
      var recent = [];
      try { recent = JSON.parse(localStorage.getItem('gp_recent_searches') || '[]'); } catch (e) { recent = []; }
      if (!recent.length) { close(); return; }
      box.innerHTML = '<div class="gp-suggest-head">Your recent searches</div>' + recent.map(function (r) {
        return '<a class="gp-suggest-row" role="option" href="/search.html?q=' + encodeURIComponent(r) + '" data-kind="recent"><span>' + esc(r) + '</span><span></span></a>';
      }).join('');
      rows = Array.prototype.slice.call(box.querySelectorAll('a'));
      activeIdx = -1;
      box.hidden = false;
      input.setAttribute('aria-expanded', 'true');
    }
    function render() {
      var q = input.value.trim();
      lastQ = q;
      if (!q) { renderRecent(); return; }
      if (q.length < 2) { close(); return; }
      var tokens = norm(q).split(' ').filter(Boolean);
      var prods = findProducts(q), cats = findCategories(q);
      var html = '';
      if (prods.length) {
        html += '<div class="gp-suggest-head">Products</div>';
        html += prods.map(function (m) {
          var cat = TYPE_CATEGORY[m.type];
          var href = m.page ? '/prices/' + m.page + '/'
            : '/shop.html?' + (cat ? 'category=' + cat + '&amp;' : '') + 'q=' + encodeURIComponent(m.q);
          return '<a class="gp-suggest-row" role="option" href="' + href + '" data-kind="' + (m.page ? 'price-page' : 'product') + '">' +
            '<span>' + boldTokens(m.name, tokens) + '</span><span>' + esc(TYPE_LABEL[m.type] || '') + '</span></a>';
        }).join('');
      }
      if (cats.length) {
        html += '<div class="gp-suggest-head">Categories</div>';
        html += cats.map(function (c) {
          return '<a class="gp-suggest-row" role="option" href="' + esc(c[1]) + '" data-kind="category"><span>' + esc(c[0]) + '</span><span>All brands</span></a>';
        }).join('');
      }
      html += '<a class="gp-suggest-all" role="option" href="/search.html?q=' + encodeURIComponent(q) + '">See all results for &ldquo;' + esc(q) + '&rdquo; &rarr;</a>';
      box.innerHTML = html;
      rows = Array.prototype.slice.call(box.querySelectorAll('a'));
      activeIdx = -1;
      box.hidden = false;
      input.setAttribute('aria-expanded', 'true');
    }

    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-expanded', 'false');
    input.addEventListener('focus', function () { loadIndex(); if (!input.value.trim()) renderRecent(); });
    input.addEventListener('input', function () {
      if (index) render(); else loadIndex().then(render);
    });
    input.addEventListener('keydown', function (e) {
      if (box.hidden) return;
      if (e.key === 'ArrowDown') { e.preventDefault(); setActive(Math.min(activeIdx + 1, rows.length - 1)); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(Math.max(activeIdx - 1, -1)); }
      else if (e.key === 'Enter' && activeIdx >= 0) { e.preventDefault(); rows[activeIdx].click(); }
      else if (e.key === 'Escape') { e.stopPropagation(); close(); }
    });
    box.addEventListener('mousedown', function (e) { e.preventDefault(); }); // keep focus while clicking
    box.addEventListener('click', function (e) {
      var a = e.target.closest('a');
      if (a && window.gtag) gtag('event', 'search_suggestion', { search_term: lastQ, kind: a.getAttribute('data-kind') || 'all' });
    });
    input.addEventListener('blur', function () { setTimeout(close, 120); });
    form.addEventListener('submit', function (e) {
      var q = input.value.trim();
      if (!q) { e.preventDefault(); input.focus(); return; }
      if (window.gtag) gtag('event', 'search', { search_term: q });
    });
  }
  Array.prototype.slice.call(document.querySelectorAll('form[data-suggest]')).forEach(attachSuggest);
  // Narrow screens: a shorter placeholder that isn't cut off mid-word.
  if (window.matchMedia('(max-width: 420px)').matches) {
    Array.prototype.slice.call(document.querySelectorAll('.gp-search input')).forEach(function (i) {
      i.placeholder = 'Search clubs, balls...';
    });
  }

  /* ------------------------------------------------------------ deal-click tracking */
  // Records which product and retailer someone clicked through to, so the
  // Google Analytics "deal_click" report shows what people actually want.
  // Only sends anything if the visitor accepted analytics cookies (gtag
  // only exists after consent).
  var RETAILERS = { '2849': 'Clickgolf', '82141': 'Affordable Golf', '813': 'Scottsdale Golf', '83219': 'Major Golf Direct',
    '19186': 'Callaway Golf', '19187': 'Callaway Golf Preowned' };
  function retailerFor(href) {
    var m = href.match(/[?&](?:m|awinmid)=(\d+)/);
    if (m && RETAILERS[m[1]]) return RETAILERS[m[1]];
    if (/tidd\.ly/.test(href)) return 'Discount Golf Store';
    try { return new URL(href).hostname.replace(/^www\./, ''); } catch (e) { return 'unknown'; }
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href]');
    if (!a) return;
    var href = a.href;
    var isDeal = /awin1\.com|tidd\.ly|amazon\.|amzn\.to/.test(href) || /\bsponsored\b/.test(a.getAttribute('rel') || '');
    if (!isDeal || !window.gtag) return;
    var card = a.closest('.deal-card, .drop-row, .tag, .shop-card, .receipt-card, .kit-item, .fi-mover, [data-product]') || a;
    var nameEl = card.querySelector('h3, h4, .tag-name, .kit-item-name, .receipt-name');
    var priceEl = card.querySelector('.sale-price, .now, .kit-item-price, .receipt-price');
    var price = priceEl ? parseFloat((priceEl.textContent.match(/£\s*([\d,]+(?:\.\d+)?)/) || [0, ''])[1].replace(/,/g, '')) : undefined;
    gtag('event', 'deal_click', {
      retailer: retailerFor(href),
      product_name: (nameEl ? nameEl.textContent : a.textContent).trim().slice(0, 100),
      value: isNaN(price) ? undefined : price,
      currency: 'GBP',
      page_type: location.pathname.replace(/^\/$/, '/index.html'),
      link_area: card.className ? String(card.className).split(' ')[0] : 'link'
    });
  }, true);

  /* ------------------------------------------------------------ money stats */
  // Anonymous daily totals for our private stats page: clicks through to a
  // shop by the kind of page, and where visits came from. No cookie, nothing
  // stored in the browser; the counter counts each visitor once a day.
  function gpPageKind() {
    var p = location.pathname;
    if (/^\/prices\/(black-friday|cyber-monday|christmas|golf-gifts|drops)\b/.test(p)) return 'deals';
    if (/^\/prices\//.test(p)) return 'guide';
    if (/^\/(shop\/|shop\.html|clubs\.html|apparel\.html|accessories\.html|search\.html|wishlist\/)/.test(p)) return 'shop';
    if (p === '/' || p === '/index.html') return 'home';
    if (/^\/fourball\//.test(p)) return 'fourball';
    if (/^\/(play|improve|courses)\//.test(p)) return 'play';
    if (/^\/societies\//.test(p)) return 'societies';
    if (/^\/(demand\/|deal-tools|receipts|price-check|build-your-bag|complete-the-|best-time|find-your-fit|back-in-stock|fairway-index)/.test(p)) return 'tools';
    return 'other';
  }
  window.gpPageKind = gpPageKind;
  function gpCount(k) {
    try { navigator.sendBeacon('https://golfpriceai-alerts.golfpriceai.workers.dev/use', JSON.stringify({ k: k })); } catch (e) { /* nice-to-have */ }
  }
  // Where this visit came from, worked out from this page's own address and
  // the page that sent it. Null when it came from another page of ours.
  var ARRIVAL = (function () {
    var q = new URLSearchParams(location.search), s = (q.get('utm_source') || '').toLowerCase(), m = (q.get('utm_medium') || '').toLowerCase();
    var r = '';
    try { r = document.referrer ? new URL(document.referrer).hostname : ''; } catch (e) { /* none */ }
    if (/(^|\.)golfpriceai\.com$/.test(r)) return null;
    if (s || m) {
      if (m === 'email') return /friday/.test(s) ? 'email_friday' : /alert|bag-list|remind/.test(s) ? 'email_alert' : 'email_other';
      if (s === 'whatsapp' || m === 'whatsapp') return 'whatsapp';
      if (s === 'extension') return 'extension';
      if (m === 'embed' || /embed/.test(s)) return 'embed';
      if (m === 'social' || m === 'share') return 'social';
    }
    if (/chatgpt\.com|openai\.com|perplexity\.ai|claude\.ai|gemini\.google|copilot\.microsoft|you\.com|meta\.ai/.test(r + ' ' + s)) return 'ai';
    if (/(^|\.)(google|bing|duckduckgo|yahoo|ecosia|brave|startpage|qwant)\./.test(r)) return 'search';
    if (/bsky\.app|facebook|instagram|(^|\.)t\.co$|(^|\.)x\.com$|tiktok|pinterest|reddit|youtube|linkedin|threads\.net/.test(r)) return 'social';
    if (/whatsapp/.test(r)) return 'whatsapp';
    if (r) return 'site';
    return s ? 'site' : 'direct';
  })();
  if (ARRIVAL) gpCount('arr_' + ARRIVAL);
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href]');
    if (!a) return;
    if (a.classList.contains('pp-ask')) { gpCount('ask_group'); return; }
    var href = a.href;
    if (!(/awin1\.com|tidd\.ly|amazon\.|amzn\.to/.test(href) || /\bsponsored\b/.test(a.getAttribute('rel') || ''))) return;
    gpCount('out_any');
    var kind = gpPageKind();
    gpCount('out_' + (kind === 'fourball' ? 'tools' : kind));
    if (ARRIVAL) gpCount('outf_' + ARRIVAL);
  }, true);

  /* ------------------------------------------------------------ Demand Index */
  // One anonymous count per model page view, for the UK Golf Demand Index
  // (/demand/). Only the model's name is sent: no cookie, nothing stored in
  // the browser, nothing about the visitor.
  (function () {
    var m = /^\/prices\/([a-z0-9-]{3,100})\/$/.exec(location.pathname);
    if (!m || !document.querySelector('form.gp-alert-form[data-model="' + m[1] + '"]')) return;
    function gpSignal(d) { try { navigator.sendBeacon('https://golfpriceai-alerts.golfpriceai.workers.dev/signal', JSON.stringify(d)); } catch (e) { /* counts are a nice-to-have */ } }
    gpSignal({ k: 'view', m: m[1] });
  })();

  /* ------------------------------------------------------------ deal alerts */
  // Any <form class="gp-alert-form"> on any page (homepage, price pages, the
  // search page's "no results" box) posts here. data-model / data-model-name
  // on the form say which model to watch; without them it's a general
  // sign-up. The worker sends a "please confirm" email first.
  var ALERTS_URL = 'https://golfpriceai-alerts.golfpriceai.workers.dev';
  // "It's my ball" test (Nov 2026): golf ball pages count a view and a sign-up, once a day each.
  function mbCount(k) { try { navigator.sendBeacon(ALERTS_URL + '/use', JSON.stringify({ k: k })); } catch (e) { /* nice-to-have */ } }
  if (document.querySelector('form.gp-alert-form input[name=mine]')) mbCount('mb_view');
  // The golf gift Cheat Sheet (Nov 2026): "Ask for their Cheat Sheet" opens the phone's
  // share menu (WhatsApp link without it) and is counted once a day, anonymously.
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a.cs-ask');
    if (!a) return;
    mbCount('cs_ask');
    if (!navigator.share) return;
    var t = decodeURIComponent((a.getAttribute('href').split('text=')[1] || '').replace(/\+/g, ' '));
    var m = t.match(/https:\/\/\S+$/);
    e.preventDefault();
    navigator.share({ text: m ? t.slice(0, m.index).trim() : t, url: m ? m[0] : location.origin + '/cheat-sheet/?ask=1' }).catch(function () {});
  });
  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (!form.classList || !form.classList.contains('gp-alert-form')) return;
    e.preventDefault();
    var input = form.querySelector('input[type=email]');
    var bought = form.getAttribute('data-bought') || '';
    var paidEl = form.querySelector('input[name=paid]');
    var btn = form.querySelector('button[type=submit]');
    var msg = form.querySelector('.gp-af-msg');
    var hp = form.querySelector('input[name=website]');
    var mineBox = form.querySelector('input[name=mine]'); // "It's my ball" on golf ball pages
    var email = (input.value || '').trim();
    function say(text, kind) { msg.textContent = text; msg.className = 'gp-af-msg' + (kind ? ' is-' + kind : ''); }
    if (!/^[^\s@]+@[^\s@]+\.[a-z]{2,}$/i.test(email)) { say('Please enter a full email address.', 'error'); input.focus(); return; }
    var paid = paidEl ? parseFloat(String(paidEl.value).replace(/[£,\s]/g, '')) : 0;
    if (bought && !(paid >= 1)) { say('Please enter the price you paid, e.g. 299.00', 'error'); paidEl.focus(); return; }
    btn.disabled = true;
    say('Sending…');
    fetch(ALERTS_URL + '/subscribe', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(Object.assign({ from: mineBox && mineBox.checked ? 'myball' : (window.gpPageKind ? window.gpPageKind() : '') }, bought
        ? { email: email, bought: bought, paid: paid, website: hp ? hp.value : '' }
        : form.getAttribute('data-budget')
        ? { email: email, budget: form.getAttribute('data-budget'), website: hp ? hp.value : '' }
        : form.getAttribute('data-models')
        ? { email: email, models: form.getAttribute('data-models').split(','), list: form.getAttribute('data-list') || 1,
            fb: form.getAttribute('data-fb') || '', website: hp ? hp.value : '' }
        : { email: email, model: form.getAttribute('data-model') || '',
            modelName: form.getAttribute('data-model-name') || '', fb: form.getAttribute('data-fb') || '',
            website: hp ? hp.value : '' }))
    }).then(function (r) { return r.json().catch(function () { return { ok: false }; }); })
      .then(function (res) {
        btn.disabled = false;
        if (!res.ok) { say(res.error || 'Something went wrong. Please try again in a minute.', 'error'); return; }
        if (mineBox) mbCount('mb_signup');
        form.classList.add('is-done');
        say(res.status === 'added-bought'
          ? 'Done: we’ll watch it for 30 days and email you once if it drops below what you paid.'
          : res.status === 'added' && form.getAttribute('data-models')
          ? 'Done: they’re all on your alert list. Nothing to confirm, you’re already signed up.'
          : res.status === 'added'
          ? 'Done: it’s on your alert list. Nothing to confirm, you’re already signed up.'
          : res.status === 'added-budget'
          ? 'Done: your budget alert is on. Nothing to confirm, you’re already signed up.'
          : res.status === 'added-digest'
          ? 'Done: you’ll get the Friday email. Nothing to confirm, you’re already signed up.'
          : 'Nearly there: check your inbox for a confirmation email from GolfPrice AI and click the button in it. Nothing is sent until you do.', 'ok');
        if (window.gtag) gtag('event', bought ? 'bought_watch_signup' : 'alert_signup', { model: bought || form.getAttribute('data-model') || form.getAttribute('data-budget') || form.getAttribute('data-models') || 'general', status: res.status });
        // js/fourball.js shows "Tell your four-ball" after a price alert sign-up.
        if (!bought) document.dispatchEvent(new CustomEvent('gp:alert-signup', { detail: { form: form, status: res.status } }));
      })
      .catch(function () { btn.disabled = false; say('Couldn’t reach the alert service. Please check your connection and try again.', 'error'); });
  });

  // "Email me when it drops" buttons jump to the form and put the cursor in it.
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href="#price-alert"]');
    if (!a) return;
    var box = document.getElementById('price-alert');
    if (!box) return;
    e.preventDefault();
    box.scrollIntoView({ behavior: 'smooth', block: 'center' });
    var i = box.querySelector('input[type=email]');
    if (i) setTimeout(function () { i.focus({ preventScroll: true }); }, 350);
  });
})();

/* gp-funnel (performance analyst agent): on price pages, count buy-button clicks per page,
   tag Awin links with the page they came from (clickref) so sales can be traced back to
   pages, and run the approved button-wording test from /data/experiments.json. Anonymous:
   counts only, no cookies; the test group is a random letter kept in this browser. */
(function () {
  try {
    var slug = (location.pathname.match(/^\/prices\/([a-z0-9-]+)\/$/) || [])[1];
    if (!slug) return;
    var W = 'https://golfpriceai-alerts.golfpriceai.workers.dev/signal', v = '';
    var send = function (k, m) { try { navigator.sendBeacon(W, JSON.stringify({ k: k, m: m })); } catch (e) { /* counts are a nice-to-have */ } };
    document.addEventListener('click', function (e) {
      var a = e.target && e.target.closest ? e.target.closest('a[href*="awin1.com"]') : null;
      if (!a) return;
      if (!/[?&]clickref=/.test(a.href)) a.href += (a.href.indexOf('?') < 0 ? '?' : '&') + 'clickref=' + encodeURIComponent((slug + (v ? '~' + v : '')).slice(0, 50));
      send('out', slug);
      if (v) send('cta' + v, 'clicks');
    }, true);
    fetch('/data/experiments.json').then(function (r) { return r.ok ? r.json() : {}; }).then(function (x) {
      var t = x && x.cta;
      if (!t || (!t.b && !t.default)) return;
      if (t.b) {
        try { v = localStorage.getItem('gp-cta-' + t.id) || (Math.random() < 0.5 ? 'a' : 'b'); localStorage.setItem('gp-cta-' + t.id, v); } catch (e) { v = Math.random() < 0.5 ? 'a' : 'b'; }
        send('cta' + v, 'views');
      }
      var text = v === 'b' ? t.b : t.default;
      if (!text) return;
      document.querySelectorAll('.pp-ctas .pp-btn:not(.pp-btn-alt)').forEach(function (b) {
        var m = b.textContent.match(/£[\d,.]+(\s*per dozen)?/);
        if (m) b.textContent = text.replace('{price}', m[0]);
      });
    }).catch(function () { /* no test running */ });
  } catch (e) { /* never break the page */ }
})();

/* gp-games (performance analyst + games lab): which games lead to price pages and buy clicks.
   Playing a game remembers its name for this visit only (sessionStorage); price-page visits and
   buy clicks in the same visit are counted against it, and its Awin tag carries the game name.
   Lab betas also count returning players (first-play date kept in this browser). Counts only. */
(function () {
  try {
    var W = 'https://golfpriceai-alerts.golfpriceai.workers.dev/signal';
    var send = function (k, m) { try { navigator.sendBeacon(W, JSON.stringify({ k: k, m: m })); } catch (e) { /* nice-to-have */ } };
    var path = location.pathname;
    var g = (path.match(/^\/play\/(lab\/)?([a-z0-9-]+)\/$/) || []);
    if (g[2] && g[2] !== 's') {
      var game = (g[1] ? 'lab-' : '') + g[2];
      if (game !== 'lab') {
        sessionStorage.setItem('gp-game', game);
        send('gplay', game);
        if (g[1]) {
          var key = 'gp-lab-first-' + game, first = localStorage.getItem(key), today = new Date().toISOString().slice(0, 10);
          if (!first) localStorage.setItem(key, today);
          else if (first < today && (Date.parse(today) - Date.parse(first)) <= 7 * 864e5) send('lret', game);
        }
      }
      return;
    }
    var from = sessionStorage.getItem('gp-game');
    if (!from || !/^\/prices\/[a-z0-9-]+\/$/.test(path)) return;
    send('gview', from);
    document.addEventListener('click', function (e) {
      var a = e.target && e.target.closest ? e.target.closest('a[href*="awin1.com"]') : null;
      if (!a) return;
      send('gout', from);
      if (!/~g-/.test(a.href)) a.href = a.href.replace(/(clickref=[^&]*)/, function (m) { return (m + '~g-' + from).slice(0, 59); });
    }, false);
  } catch (e) { /* never break the page */ }
})();

/* gp-ai-apps (AI-answer optimiser + performance analyst): which AI app sent this visitor.
   One anonymous count per visit landing from ChatGPT, Perplexity, Claude, Gemini, Copilot and others. */
(function () {
  try {
    if (sessionStorage.getItem('gp-ai-seen')) return;
    var src = (new URLSearchParams(location.search).get('utm_source') || '').toLowerCase(), ref = '';
    try { ref = document.referrer ? new URL(document.referrer).hostname : ''; } catch (e) { /* none */ }
    var t = src + ' ' + ref, app = /chatgpt|openai/.test(t) ? 'chatgpt' : /perplexity/.test(t) ? 'perplexity' : /claude\.ai|anthropic/.test(t) ? 'claude'
      : /gemini\.google|bard\.google/.test(t) ? 'gemini' : /copilot/.test(t) ? 'copilot' : /meta\.ai/.test(t) ? 'meta-ai' : /you\.com/.test(t) ? 'you-com'
      : /duckduckgo.*assist|duck\.ai/.test(t) ? 'duck-ai' : '';
    if (!app) return;
    sessionStorage.setItem('gp-ai-seen', app);
    navigator.sendBeacon('https://golfpriceai-alerts.golfpriceai.workers.dev/signal', JSON.stringify({ k: 'aisrc', m: app }));
  } catch (e) { /* never break the page */ }
})();

/* gp-clickref (John, 4 Dec 2026): every Awin link gets a clickref, so the Awin "Click References"
   report shows which part of the site (and which source: email, Instagram, an AI app...) each
   click and sale came from. Before this only price and seasonal pages set one and most clicks
   arrived blank. Format: <page or area>[~a|b test group][~s-<source>][~g-<game>], at most 50
   characters. Price pages keep their own slug (gp-funnel above); this adds the source to it and
   tags every other page. The source is the visit's first outside signal (utm_source or the
   referring site), kept for this browser tab only. Anonymous: no cookies, nothing about the person. */
(function () {
  try {
    var clean = function (s, n) { return String(s || '').toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, n); };
    var src = sessionStorage.getItem('gp-src');
    if (src === null) {
      var u = (new URLSearchParams(location.search).get('utm_source') || '').toLowerCase(), host = '';
      try { host = document.referrer ? new URL(document.referrer).hostname.replace(/^www\./, '') : ''; } catch (e) { /* none */ }
      if (host && (host === location.hostname.replace(/^www\./, '') || /golfpriceai\.com$/.test(host))) host = '';
      var t = u + ' ' + host;
      src = /chatgpt|openai/.test(t) ? 'chatgpt' : /perplexity/.test(t) ? 'perplexity' : /claude\.ai|anthropic/.test(t) ? 'claude'
        : /gemini\.google|bard\.google/.test(t) ? 'gemini' : /copilot/.test(t) ? 'copilot'
        : /instagram|^ig\b/.test(t) ? 'ig' : /tiktok/.test(t) ? 'tt' : /youtube|youtu\.be/.test(t) ? 'yt'
        : /bluesky|bsky/.test(t) ? 'bsky' : /pinterest/.test(t) ? 'pin' : /twitter|\bt\.co\b|^x\b|x\.com/.test(t) ? 'x'
        : /facebook|fb\./.test(t) ? 'fb' : /whatsapp/.test(t) ? 'wa' : /extension/.test(t) ? 'ext'
        : u ? clean(u, 14) : /google\./.test(host) ? 'google' : /bing\./.test(host) ? 'bing' : host ? clean(host.split('.')[0], 12) : '';
      sessionStorage.setItem('gp-src', src);
      // the post that sent them (utm_content=p1221mom on our social links, 21 Dec 2026): sales per post
      var pc = (new URLSearchParams(location.search).get('utm_content') || '').toLowerCase();
      sessionStorage.setItem('gp-post', /^p\d{4}[a-z0-9]{0,4}$/.test(pc) ? pc : '');
    }
    var post = sessionStorage.getItem('gp-post') || '';
    var path = location.pathname.replace(/index\.html$/, '').replace(/\.html$/, '/');
    var seg = path.split('/').filter(Boolean).map(function (s) { return clean(s, 30); });
    var area = !seg.length ? 'home' : seg[0] === 'prices' && seg[1] ? seg[1] : seg.slice(0, 2).join('-');
    var tag = function (e) {
      var a = e.target && e.target.closest ? e.target.closest('a[href*="awin1.com"]') : null;
      if (!a) return;
      var h = a.href;
      if (!/[?&]clickref=/.test(h)) h += (h.indexOf('?') < 0 ? '?' : '&') + 'clickref=' + encodeURIComponent(area.slice(0, 50));
      if (src && h.indexOf('~s-') < 0) h = h.replace(/(clickref=)([^&]*)/, function (m, k, v) { return k + encodeURIComponent((decodeURIComponent(v) + '~s-' + src).slice(0, 50)); });
      if (post && h.indexOf('~' + post) < 0) h = h.replace(/(clickref=)([^&]*)/, function (m, k, v) {
        var cur = decodeURIComponent(v), add = '~' + post;  // the post code is kept whole: the page part gives way
        if ((cur + add).length > 50) cur = cur.replace(/^[^~]*/, function (pg) { return pg.slice(0, Math.max(8, pg.length - ((cur + add).length - 50))); });
        return k + encodeURIComponent((cur + add).slice(0, 50)); });
      if (h !== a.href) a.href = h;
    };
    document.addEventListener('click', tag, true);
    document.addEventListener('auxclick', tag, true);
  } catch (e) { /* never break the page */ }
})();

/* gp-quick-alert (24 Dec 2026, replaces gp-nudge): signing up for a price alert without leaving your place.
   Before this, "Email me when it drops" jumped four phone screens down the page, and the "Not buying today?" bar was
   skipped whenever the cookie banner was up, so most people never saw it. Now:
   1. the button by the price opens a one-box form right there;
   2. a small bar with the same one box, at most once a visit: when someone comes back from a shop ("Not quite
      right?"), or, if they haven't clicked through, after 40 seconds or most of the page. It waits for the cookie
      banner to go, and "No thanks" means never again in this browser.
   Posting uses the same handler and rule as the page's own form. Counts only, once a day each (kind "ngb"). */
(function () {
  try {
    var slug = (location.pathname.match(/^\/prices\/([a-z0-9-]+)\/$/) || [])[1];
    var full = slug && document.querySelector('#price-alert .gp-alert-form[data-model]');
    if (!full) return;
    var W = 'https://golfpriceai-alerts.golfpriceai.workers.dev/signal';
    var count = function (m) { try { navigator.sendBeacon(W, JSON.stringify({ k: 'ngb', m: m })); } catch (e) { /* nice-to-have */ } };
    var get = function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } };
    var put = function (k) { try { localStorage.setItem(k, '1'); } catch (e) { /* fine */ } };
    var name = full.getAttribute('data-model-name') || 'this';
    var price = ((document.querySelector('.pp-big') || {}).textContent || '').trim();
    var done = false, clicked = false, shown = false, n = 0;

    function makeForm(where) {
      var id = 'gp-qa-' + (++n), f = document.createElement('form');
      f.className = 'gp-alert-form gp-quick';
      f.noValidate = true;
      f.setAttribute('data-model', slug);
      f.setAttribute('data-model-name', name);
      f.setAttribute('data-where', where);
      f.innerHTML = '<label class="gp-af-label" for="' + id + '"></label>'
        + '<div class="gp-af-row"><input id="' + id + '" type="email" name="email" autocomplete="email" inputmode="email" placeholder="you@example.com" required>'
        + '<button type="submit" class="gp-af-btn">Email me</button></div>'
        + '<div class="gp-hp" aria-hidden="true"><label>Leave this empty <input name="website" tabindex="-1" autocomplete="off"></label></div>'
        + '<p class="gp-af-small">We’ll email you when it drops by £5 or 3%, whichever is bigger. Stop any time. <a href="/legal/privacy-policy.html">Privacy policy</a></p>'
        + '<p class="gp-af-msg" role="status" aria-live="polite"></p>';
      return f;
    }
    document.addEventListener('gp:alert-signup', function (e) {
      done = true;
      count(((e.detail && e.detail.form && e.detail.form.getAttribute('data-where')) || 'page') + '-done');
    });

    var btn = document.querySelector('.pp-ctas a[href="#price-alert"]');
    if (btn) {
      var panel = null;
      btn.setAttribute('role', 'button');
      btn.setAttribute('aria-expanded', 'false');
      btn.addEventListener('keydown', function (e) { if (e.key === ' ') { e.preventDefault(); btn.click(); } });
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation(); // the older handler would scroll down to the page's form
        if (!panel) {
          panel = document.createElement('div');
          panel.className = 'gp-quick-panel';
          panel.id = 'gp-quick-panel';
          var f = makeForm('quick');
          f.querySelector('label').textContent = price ? 'It’s ' + price + ' today. Where should we tell you?' : 'Where should we tell you?';
          panel.appendChild(f);
          btn.parentNode.insertBefore(panel, btn.nextSibling);
          btn.setAttribute('aria-controls', panel.id);
          count('quick-open');
        } else {
          panel.hidden = !panel.hidden;
        }
        btn.setAttribute('aria-expanded', String(!panel.hidden));
        if (!panel.hidden) panel.querySelector('input').focus();
      });
    }

    function bar(kind) {
      if (shown || done || get('gp-nudge-off')) return;
      if (document.querySelector('.gp-quick-panel:not([hidden])')) return; // they're already filling one in
      if (document.getElementById('cookie-consent-banner')) { setTimeout(function () { bar(kind); }, 3000); return; }
      shown = true;
      var box = document.createElement('div');
      box.className = 'gp-quick-bar';
      box.setAttribute('role', 'region');
      box.setAttribute('aria-label', 'Price alert');
      var f = makeForm(kind);
      f.querySelector('label').textContent = kind === 'back' ? 'Not quite right? We’ll email you if it gets cheaper.' : 'Not buying today? We’ll email you if it gets cheaper.';
      var x = document.createElement('button');
      x.type = 'button';
      x.className = 'gp-quick-x';
      x.setAttribute('aria-label', 'No thanks');
      x.innerHTML = '&times;';
      x.addEventListener('click', function () { if (!done) put('gp-nudge-off'); box.remove(); });
      box.appendChild(f);
      box.appendChild(x);
      document.body.appendChild(box);
      count(kind + '-shown');
    }

    var left = 0;
    document.addEventListener('click', function (e) {
      if (e.target && e.target.closest && e.target.closest('a[href*="awin1.com"]')) { clicked = true; left = Date.now(); }
    }, true);
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'visible' && left && Date.now() - left > 5000) { left = 0; setTimeout(function () { bar('back'); }, 800); }
    });
    setTimeout(function () { if (!clicked) bar('bar'); }, 40000);
    window.addEventListener('scroll', function () {
      if (!shown && !clicked && (window.scrollY + window.innerHeight) / document.documentElement.scrollHeight > 0.7) bar('bar');
    }, { passive: true });
  } catch (e) { /* never break the page */ }
})();

/* gp-screen (performance analyst, ideas board "foldables"): one anonymous count per visit of the
   screen SHAPE only (small phone, phone, unfolded, tablet, desktop), never the device or anything
   that identifies anyone. If a visitor's screen changes shape mid-visit (folding or unfolding a
   foldable such as the iPhone Duo), that's counted once as "unfold". */
(function () {
  try {
    if (sessionStorage.getItem('gp-scr')) return;
    var W = 'https://golfpriceai-alerts.golfpriceai.workers.dev/signal';
    var shape = function () {
      var w = window.innerWidth, h = window.innerHeight, touch = window.matchMedia && matchMedia('(pointer:coarse)').matches, r = w / Math.max(1, h);
      if (!touch) return w >= 1024 ? 'desktop' : 'desktop-small';
      if (w < 380) return 'phone-small';
      if (w < 600) return 'phone';
      if (w < 1024 && r > 0.7 && r < 1.45) return 'unfolded';
      return 'tablet';
    };
    var first = shape();
    sessionStorage.setItem('gp-scr', first);
    navigator.sendBeacon(W, JSON.stringify({ k: 'scr', m: first }));
    var t;
    window.addEventListener('resize', function () {
      clearTimeout(t);
      t = setTimeout(function () {
        try {
          var now = shape();
          if (now !== first && /phone/.test(first + now) && /unfolded/.test(first + now) && !sessionStorage.getItem('gp-scr-u')) {
            sessionStorage.setItem('gp-scr-u', '1');
            navigator.sendBeacon(W, JSON.stringify({ k: 'scr', m: 'unfold' }));
          }
        } catch (e) { /* fine */ }
      }, 600);
    });
  } catch (e) { /* never break the page */ }
})();


/* gp-find (23 Nov 2026): "Find on this page" on price, deal and promotion pages with a long list.
   One box above the first long list; it narrows every long list on the page (tables and card grids)
   to the items containing every word typed. Lists run by js/clothing-guide.js (chips, "show more")
   are narrowed through that script so chips and search work together. */
(function () {
  if (!/^\/(prices|shop|receipts|trending)/.test(location.pathname)) return;
  var main = document.getElementById('main-content') || document.body;
  var lists = [];
  main.querySelectorAll('table.pp-table tbody, .cg-list, .sg-grid, .pp-cards').forEach(function (el) {
    if (lists.indexOf(el) !== -1) return;
    var items = el.classList.contains('cg-list') ? el.querySelectorAll('.cg-item') : el.children;
    if (items.length >= 10 || (el.classList.contains('cg-list') && items.length >= 10)) lists.push(el);
  });
  if (!lists.length) return;
  var first = lists[0].closest('.pp-table-wrap') || lists[0];
  var block = first.closest('.pp-block');
  var anchor = (block && block.querySelector('.cg-chips')) || first;
  var box = document.createElement('label');
  box.className = 'gp-find';
  box.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>' +
    '<span class="sr-only">Find on this page</span><input type="search" placeholder="Find a brand or model on this page" autocomplete="off" enterkeyhint="search"><small></small>';
  anchor.parentNode.insertBefore(box, anchor);
  var none = document.createElement('p');
  none.className = 'gp-find-none'; none.hidden = true;
  none.textContent = 'Nothing on this page matches that. Try the main search at the top for everything we track.';
  box.parentNode.insertBefore(none, box.nextSibling);
  var input = box.querySelector('input'), count = box.querySelector('small'), timer;
  function words(v) { return v.toLowerCase().replace(/[’']/g, '').split(/\s+/).filter(Boolean); }
  function run() {
    var q = words(input.value);
    window.gpFindQ = q;
    var hits = 0;
    lists.forEach(function (list) {
      if (list.classList.contains('cg-list') && window.gpFindRender) return;
      Array.prototype.forEach.call(list.children, function (el) {
        var t = el.textContent.toLowerCase().replace(/[’']/g, '');
        var ok = q.every(function (w) { return t.indexOf(w) !== -1; });
        el.classList.toggle('gp-nf', !ok);
      });
    });
    if (window.gpFindRender) window.gpFindRender();
    lists.forEach(function (list) {
      var items = list.classList.contains('cg-list') ? list.querySelectorAll('.cg-item') : list.children;
      Array.prototype.forEach.call(items, function (el) { if (!el.hidden && !el.classList.contains('gp-nf')) hits++; });
    });
    count.textContent = q.length ? hits + (hits === 1 ? ' match' : ' matches') : '';
    none.hidden = !q.length || hits > 0;
  }
  input.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(run, 120); });
})();

/* The Easter egg hunt (js/egg-hunt.js): fetched only while it's on, on its own page, or for ?eggs=demo. */
(function () {
  try {
    var d = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London' }).format(new Date());
    if (!(d >= '2027-03-22' && d <= '2027-03-29') && location.pathname.indexOf('/easter/') !== 0 && !/[?&]eggs=demo/.test(location.search) && sessionStorage.getItem('gpEggsDemo') !== '1') return;
    var s = document.createElement('script'); s.src = '/js/egg-hunt.js?v=20261225'; s.async = true; document.head.appendChild(s);
  } catch (e) { /* no hunt, no harm */ }
})();

/* "Since you looked" (js/since.js): price pages always, the homepage only when this browser has a price to compare. */
(function () {
  try {
    var home = location.pathname === '/' || location.pathname === '/index.html';
    if (!(home ? localStorage.getItem('gpSeen') : /^\/prices\/[a-z0-9-]+\/$/.test(location.pathname) && document.getElementById('crowd-caddie'))) return;
    var s = document.createElement('script'); s.src = '/js/since.js?v=20261225'; s.async = true; document.head.appendChild(s);
  } catch (e) { /* fine */ }
})();
