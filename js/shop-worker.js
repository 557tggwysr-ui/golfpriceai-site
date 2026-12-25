/* Runs the shop's sorting and filtering away from the page, so scrolling and tapping never freeze. */
importScripts('/js/shop-catalog.js?v=20261225', '/js/shop-engine.js?v=20261225');
var latest = 0;
self.onmessage = function (e) {
  var id = e.data.id, st = e.data.state;
  latest = id;
  var files = ShopEngine.filesFor(st);
  if (!st.q || files.length === 1) {
    return ShopCatalog.load(files).then(function (parts) { answer(id, st, [].concat.apply([], parts), true); }, fail(id));
  }
  // A search across several files shows what it finds as it goes.
  var got = [], left = files.length;
  files.reduce(function (wait, f) {
    return wait.then(function () {
      if (latest !== id) return;
      return ShopCatalog.load([f]).then(function (parts) { got = got.concat(parts[0]); left--; answer(id, st, got, !left); });
    });
  }, Promise.resolve()).catch(fail(id));
};
function answer(id, st, list, done) {
  if (latest !== id) return; // they've already asked for something else
  var r = ShopEngine.run(list, st);
  if (!done && !r.total) return;
  r.id = id; r.done = done; self.postMessage(r);
}
function fail(id) { return function (err) { self.postMessage({ id: id, error: String(err && err.message || err) }); }; }
