/* The shop's catalogue in small pieces (files written by scripts/shop_data.py). Works in a page, a worker and Node.
   ShopCatalog.key(id)       the short key a product id is stored under
   ShopCatalog.unpack(json)  a data/shop/<name>.json file as a list of products
   ShopCatalog.load(names)   fetch and unpack several files (loadWithIds adds the full product ids) */
(function (root) {
  'use strict';
  function key(s) {
    var h1 = 0x811C9DC5, h2 = 0x1000193;
    for (var i = 0; i < s.length; i++) { var c = s.charCodeAt(i); h1 = Math.imul(h1 ^ c, 0x01000193); h2 = Math.imul(h2 ^ c, 0x85EBCA6B); }
    return ((h2 & 0xFFFFF) * 4294967296 + (h1 >>> 0)).toString(36);
  }
  function unpack(d) {
    return d.rows.map(function (r) {
      var p = { key: r[0], name: r[1], salePrice: r[2], retailPrice: r[3], savePct: r[4], retailerCount: r[15] || 1,
        category: d.cat[r[17] || 0], source: d.source[r[8]], affiliateUrl: d.linkStart[r[9]] + r[10], inStock: !((r[14] || 0) & 2) };
      if (d.brand[r[5]]) p.brand = d.brand[r[5]];
      if (d.aud[r[6]]) p.audience = d.aud[r[6]];
      if (d.icon[r[7]]) p.icon = d.icon[r[7]];
      if (r[12]) p.image = d.imgStart[r[11]] + r[12];
      if (d.colour[r[13]]) p.colour = d.colour[r[13]];
      if ((r[14] || 0) & 1) p.drop = true;
      if (r[16]) p.condition = r[16];
      return p;
    });
  }
  var had = {};
  function load(names) {
    return Promise.all(names.map(function (n) {
      return had[n] || (had[n] = fetch('/data/shop/' + n + '.json').then(function (r) {
        if (!r.ok) throw new Error(n + ' ' + r.status);
        return r.json();
      }).then(unpack).catch(function (e) { delete had[n]; throw e; }));
    }));
  }
  // The same products with their full ids, for pages that save them (kept out of the main files: most visits don't need them).
  function loadWithIds(names) {
    return Promise.all([load(names)].concat(names.map(function (n) { return fetch('/data/shop/ids/' + n + '.json').then(function (r) { return r.json(); }); })))
      .then(function (all) {
        return all[0].map(function (list, i) { list.forEach(function (p, j) { p.id = all[i + 1][j]; }); return list; });
      });
  }
  root.ShopCatalog = { key: key, unpack: unpack, load: load, loadWithIds: loadWithIds };
})(typeof self !== 'undefined' ? self : globalThis);
