"""One tick for a whole week on the two approval boards (John, 2 Jan 2027: "one tick for the week").

Each week on a board starts with one box. Ticking it approves the posts listed under it at that moment, and nothing else:
  - a post that's on hold (⏸) is never included: it always needs its own tick
  - a post added later isn't included either, because John hasn't seen it. The box comes back and says how many are new
  - any post can still be unticked by itself afterwards
The board is the only memory: when it's rebuilt, a ticked week turns into ticked posts and the week's box goes away.
"""
import re
from datetime import timedelta

MARK = "👉"
WEEK = re.compile(r"^- \[(.)\] " + MARK)
POST = re.compile(r"^- \[(.)\] \*\*([\w-]+)\*\*(.*)$")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def approved(body):
    """Every post id approved on a board, by its own tick or by its week's."""
    out, week = set(), False
    for line in (body or "").replace("\r\n", "\n").split("\n"):
        if line.startswith("## "):
            week = False
        w, p = WEEK.match(line), POST.match(line)
        if w:
            week = w[1] in "xX"
        elif p and (p[1] in "xX" or (week and "⏸" not in p[3])):
            out.add(p[2])
    return out


def heading(monday, today, waiting, held=0):
    """A week's heading, with its box when something under it still needs a tick."""
    now = today - timedelta(days=today.weekday())
    name = {0: "This week", 7: "Next week"}.get((monday - now).days, f"Week of {monday.day} {MONTHS[monday.month - 1]}")
    box = f"- [ ] {MARK} **Approve {'this one' if waiting == 1 else f'all {waiting}'} in one tick**" if waiting else "✅ Nothing to tick" + (", apart from the post on hold" if held == 1 else ", apart from the posts on hold" if held else "")
    return f"\n## {name}\n{box}"


def lay_out(rows, today):
    """rows: [(day, heading for the day, post line)], in order. Returns the board's lines, with each week's box on top."""
    out, week, day = [], None, None
    for d, title, line in rows:
        monday = d - timedelta(days=d.weekday())
        if monday != week:
            week = monday
            todo = [l2 for d2, _, l2 in rows if d2 - timedelta(days=d2.weekday()) == monday and l2.startswith("- [ ]")]
            held = sum("⏸" in x for x in todo)
            out.append(heading(monday, today, len(todo) - held, held))
        if d != day:
            day = d
            out.append(title)
        out.append(line)
    return out
