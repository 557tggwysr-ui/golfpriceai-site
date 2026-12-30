"""The one way in and out of data/products.json (30 Dec 2026).

Every listing carries the same twenty-odd notes about its price and stock ("tracked for 124 days", "never sold out"),
spelled out in full: a third of the file, which was nearing the 100 MB GitHub refuses. On disk, a note is now only
written when it differs from the usual answer, and the usual answers are kept once at the top ("notes"). read() fills
them back in, so everything that uses the catalogue sees exactly what it always did.

write() reads its own work back and compares it with what it was given. If anything at all differs, it saves the long
form instead: a bigger file is a nuisance, a wrong price is not allowed. read() takes either form.
"""
import json
from collections import Counter

SHORT = {"priceInsight": "pi", "stockInsight": "si"}
# notes that usually just repeat another fact about the same listing
SAME_AS = {("priceInsight", "historicalLow"): "salePrice", ("priceInsight", "historicalHigh"): "salePrice",
           ("stockInsight", "currentlyInStock"): "inStock"}


def _j(x):
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False)


def pack(catalog):
    """A new catalogue with the notes shortened. The one passed in isn't touched."""
    products, notes = catalog["products"], {}
    for field in SHORT:
        shapes = Counter(tuple(p[field]) for p in products if isinstance(p.get(field), dict))
        if not shapes:
            continue
        keys = shapes.most_common(1)[0][0]
        usual = []
        for k in keys:
            if (field, k) in SAME_AS:
                usual.append({"same": SAME_AS[(field, k)]})
            else:
                usual.append({"is": json.loads(Counter(_j(p[field][k]) for p in products if isinstance(p.get(field), dict)
                                                       and tuple(p[field]) == keys).most_common(1)[0][0])})
        notes[field] = {"keys": list(keys), "usual": usual}
    out = []
    for p in products:
        q = {}
        for name, value in p.items():
            n = notes.get(name)
            if not n or not isinstance(value, dict) or tuple(value) != tuple(n["keys"]):
                q[name] = value
                continue
            differs = {}
            for i, (k, u) in enumerate(zip(n["keys"], n["usual"])):
                usual_value = p.get(u["same"]) if "same" in u else u["is"]
                if _j(value[k]) != _j(usual_value):
                    differs[str(i)] = value[k]
            q[SHORT[name]] = differs or 0
        out.append(q)
    return {"notes": notes, **{k: (out if k == "products" else v) for k, v in catalog.items() if k != "notes"}}


def unpack(catalog):
    """Fills the notes back in. A catalogue in the long form comes back as it is."""
    if not isinstance(catalog, dict) or "notes" not in catalog:
        return catalog
    notes, long_name = catalog["notes"], {s: n for n, s in SHORT.items()}
    products = []
    for q in catalog["products"]:
        p = {}
        for name, value in q.items():
            field = long_name.get(name)
            if not field or field not in notes:
                p[name] = value
                continue
            n, d = notes[field], value or {}
            p[field] = {k: d[str(i)] if str(i) in d else (q.get(u["same"]) if "same" in u else
                                                          json.loads(_j(u["is"])) if isinstance(u["is"], (dict, list)) else u["is"])
                        for i, (k, u) in enumerate(zip(n["keys"], n["usual"]))}
        products.append(p)
    return {k: (products if k == "products" else v) for k, v in catalog.items() if k != "notes"}


def loads(text):
    return unpack(json.loads(text))


def read(path):
    with open(path, encoding="utf-8") as f:
        return loads(f.read())


def dumps(catalog):
    """The bytes to save: short if they read back exactly right, long if not."""
    full = _j(catalog)
    try:
        short = _j(pack(catalog))
        if _j(loads(short)) == full:
            return short.encode("utf-8")
        print("::warning::The short catalogue didn't read back exactly, so the long one was saved.")
    except Exception as exc:  # noqa: BLE001 - the long form always works
        print(f"::warning::The short catalogue couldn't be made, so the long one was saved: {exc!r}")
    return full.encode("utf-8")


def write(path, catalog):
    raw = dumps(catalog)
    with open(path, "wb") as f:
        f.write(raw)
    return len(raw)
