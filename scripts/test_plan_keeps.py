"""The plan never loses a post that's still to come (2 Jan 2027). Run: python3 scripts/test_plan_keeps.py"""
import ast
import re
from datetime import date, timedelta
from pathlib import Path

src = (Path(__file__).resolve().parent / "agent_content.py").read_text(encoding="utf-8")
ns = {"re": re}
for n in ast.parse(src).body:  # only these two, so the test needs none of the film tools
    if isinstance(n, ast.FunctionDef) and n.name in ("keep_posts", "lost_posts"):
        exec(ast.get_source_segment(src, n), ns)
keep, lost = ns["keep_posts"], ns["lost_posts"]
today = date(2027, 1, 2)
posts = [{"id": f"{today + timedelta(days=d)}-x", "date": str(today + timedelta(days=d))} for d in range(-50, 150)]
got = keep(list(reversed(posts)), today)
assert [p for p in got if p["date"] >= str(today)] == posts[50:], "a coming post was dropped"
assert len([p for p in got if p["date"] < str(today)]) == 30 and got[29]["date"] == "2027-01-01", "the newest past posts stay"
assert keep([], today) == []
plan = {"posts": [{"id": "2027-01-03-sun", "date": "2027-01-03"}]}
assert lost({"2027-01-03-sun", "2027-01-04-mon", "2026-12-30-wed", "padel-hello"}, plan, today) == ["2027-01-04-mon"]
assert "[-60:]" not in src.split("def save_plan")[1].split("\ndef ")[0]
print("plan keeps every coming post: ok")
