"""python3 scripts/test_search_hints.py"""
import search_hints as SH
R = lambda q, p, i, pos, c=0: {"keys": [q, "https://golfpriceai.com" + p], "impressions": i, "clicks": c, "position": pos}
D = lambda q, d, i: {"keys": [q, d], "impressions": i}
pages = {"/prices/a/": SH.words("Ping G440 Max Driver prices"), "/guides/trolley/": SH.words("Electric golf trolley battery guide"), "/x/": SH.words("Garmin watches")}
rows = [R("ping g440 max driver", "/x/", 60, 34), R("best ping g440 max drivers uk", "/x/", 30, 41), R("ping g430 max driver", "/x/", 25, 30),
        R("electric trolley battery", "/guides/trolley/", 40, 28), R("golf club finance", "/x/", 50, 55), R("near the top", "/x/", 900, 12),
        R("golfprice ai", "/", 500, 40), R("tiny search here", "/x/", 5, 60), R("black friday golf shoes", "/x/", 300, 40)]
rows += [R("garmin watches", "/x/", 90, 50), R("mens garmin watches", "/x/", 40, 60), R("garmin watch clearance", "/y/", 60, 60)]
dev = [D("ping g440 max driver", "MOBILE", 40), D("ping g440 max driver", "DESKTOP", 20), D("golf club finance", "DESKTOP", 50)]
out, priv = SH.find(rows, dev, pages)
by = {o["topic"]: o for o in out}
assert by["ping g440 max driver"]["waysTyped"] == 2 and by["ping g440 max driver"]["do"] == "better page" and "/prices/a/" in by["ping g440 max driver"]["idea"]
assert "ping g430 max driver" in by, "different models stay apart"
assert by["electric trolley battery"]["do"] == "improve"
assert by["golf club finance"]["do"] == "maybe new" and by["golf club finance"]["demand"] == "check first"
assert not {"near the top", "golfprice ai", "tiny search here"} & set(by)
assert by["garmin watches"]["waysTyped"] >= 2 and "/y/" in by["garmin watches"]["alsoShows"], "one page, one job; torn pages named"
assert out[-1]["topic"] == "black friday golf shoes" and out[-1]["season"], "out-of-season topics go last"
assert not any(k in o for o in out for k in ("views", "clicks", "impressions")), "no numbers in the public file"
print("search hints: all good", len(SH.our_pages()), "pages read")
