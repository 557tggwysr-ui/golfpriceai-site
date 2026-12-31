"""python3 scripts/test_departed.py: the rules in departed.py and live_pages.py, on made-up listings."""
import copy
import json

import departed as D
import live_pages as L

SRC = "awin-x"


def item(n, **k):
    return dict({"name": f"Club {n}", "source": SRC, "category": "driver", "salePrice": 10.0, "inStock": True}, **k)


def run(prods, fresh, days, state):
    for d in days:
        prods, tally = D.mark(prods, copy.deepcopy(fresh), d, state, {})
    return prods, tally


def by(prods):
    return {p["name"]: p for p in prods}


all10 = [item(i) for i in range(10)]
st = {}
p, _ = run(copy.deepcopy(all10), all10, ["2027-01-01"], st)
assert not any(x.get("missingSince") for x in p)
p, _ = run(p, all10[:9], ["2027-01-02", "2027-01-02"], st)
assert by(p)["Club 9"]["inStock"] and by(p)["Club 9"]["missingSince"] == "2027-01-02", "one day's grace"
p, _ = run(p, all10[:9], ["2027-01-04"], st)
assert by(p)["Club 9"]["inStock"] is False and by(p)["Club 9"]["gone"] == "2027-01-02"
p, _ = run(p, all10, ["2027-01-05"], st)
assert "gone" not in by(p)["Club 9"] and "missingSince" not in by(p)["Club 9"], "comes back by itself"
p, _ = run(p, all10[:2], ["2027-01-06", "2027-01-08", "2027-01-10"], st)
assert not any(x.get("gone") for x in p), "a short feed changes nothing"
q, _ = run(copy.deepcopy(p), [], ["2027-01-11"], st)
assert not any(x.get("gone") for x in q), "a failed feed changes nothing"
q, _ = run(copy.deepcopy(p), [], ["2027-01-14"], copy.deepcopy(st))
assert all(x.get("gone") for x in q), "a feed silent for a week can't be vouched for"
q, _ = run([item(1, gone="2026-01-01", goneMarked="2026-01-01"), item(2)], [item(2)], ["2027-01-01"], {})
assert [x["name"] for x in q] == ["Club 2"], "dropped for good in the end"

H = "shop.test"


def used(h, price=50.0):
    return {"name": h, "source": "s", "salePrice": price, "retailPrice": price, "inStock": True, "condition": "Good",
            "affiliateUrl": f"https://www.awin1.com/cread.php?awinmid=1&ued=https%3A%2F%2F{H}%2Fproducts%2F{h}%3Fvariant%3D9"}


def shop(handles, status=200, gone=404):
    v = lambda p, a, c: {"price": p, "available": a, "option2": c}
    lst = [{"handle": h, "variants": [v("70.00", True, "Very Good"), v("61.50", True, "Average"), v("40.00", False, "Good")]} for h in handles]

    def get(url, timeout=25):
        if "products.json" in url:
            return status, json.dumps({"products": lst}).encode()
        return (200 if url.rsplit("/", 1)[1] in handles else gone), b""
    return get


L.time.sleep = lambda s: None
hs = [f"h{i}" for i in range(60)]
items, state = [used(h) for h in hs + ["old1", "old2"]], {}
L._get = shop(hs)
L.refresh(items, "s", H, "Test", "2027-01-01", state, {})
a = by(items)
assert a["h1"]["salePrice"] == 61.5 and a["h1"]["condition"] == "Average" and a["h1"]["inStock"], a["h1"]
assert "variant" not in a["h1"]["affiliateUrl"] and a["h1"]["affiliateUrl"].endswith("%2Fproducts%2Fh1")
assert a["old1"]["gone"] and a["old1"]["inStock"] is False
L._get = shop(hs + ["old1"])
L.refresh(items, "s", H, "Test", "2027-01-02", state, {})
assert by(items)["old1"]["inStock"] and "gone" not in by(items)["old1"]
before = json.dumps(items)
for bad in (shop(hs, status=403), shop(hs[:5]), shop(hs, gone=200)):
    L._get = bad
    L.refresh(items, "s", H, "Test", "2027-01-03", copy.deepcopy(state), {})
    assert json.dumps(items) == before, "nothing changes on a doubt"
L._get = shop(hs, status=403)
L.refresh(items, "s", H, "Test", "2027-01-03", state, {})
L.refresh(items, "s", H, "Test", "2027-01-10", state, {})
assert not any(i["inStock"] for i in items)
# new arrivals join, a club that went comes back at its new address with its history, and categories come from the shop
def club(h, title, cat, price="99.00"):
    return {"handle": h, "title": title, "tags": [cat], "images": [{"src": f"https://img/{h}.jpg"}], "variants": [{"price": price, "available": True, "option2": "Good"}]}


items = [used(h) for h in hs] + [dict(used("gone1"), name="Old Faithful Driver", id="keep-me", gone="2026-10-01", inStock=False)]
base_shop = shop(hs)


def get2(url, timeout=25):
    st, b = base_shop(url, timeout)
    if "products.json" in url:
        d = json.loads(b)
        d["products"][0]["tags"] = ["cat:preowned-hybrids"]
        d["products"] += [club("new1", "Shiny New Irons", "cat:preowned-irons"), club("new2", "Old Faithful Driver", "cat:preowned-drivers", "120.00"),
                          club("new3", "IR SHOUTY CODE", "cat:preowned-irons"), club("new4", "Mystery Box", "cat:gifts")]
        return st, json.dumps(d).encode()
    return st, b


L._get = get2
L.refresh(items, "s", H, "Test", "2027-02-01", {}, {})
a = by(items)
assert a["Shiny New Irons"]["category"] == "irons" and a["Shiny New Irons"]["affiliateUrl"].endswith("%2Fproducts%2Fnew1") and "awinmid=1" in a["Shiny New Irons"]["affiliateUrl"]
assert a["Old Faithful Driver"]["id"] == "keep-me" and a["Old Faithful Driver"]["inStock"] and "gone" not in a["Old Faithful Driver"] and a["Old Faithful Driver"]["salePrice"] == 120
assert "IR SHOUTY CODE" not in a and "Mystery Box" not in a and a["h0"]["category"] == "hybrid"
print("ok")
