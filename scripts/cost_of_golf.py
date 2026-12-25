"""The UK Cost of Golf Index, /cost-of-golf/ (built with every price run, called from society.build).

Club fees and green fees are published figures kept in data/cost-of-golf.json, each with its source. Kit prices are the
middle price of every new model we track, from data/models.json. The sums run in js/cost-of-golf.js; the same starting
sums are written into the page here so it reads without JavaScript.
OPEN_TO_SEARCH stays False (noindex, linked from nowhere) until John launches it.
"""
import json
import math
import statistics

from price_pages import SITE, _write, breadcrumb, page_shell

OPEN_TO_SEARCH = False
START = {"rounds": 30, "balls": 1, "years": 5}   # starting points people can change, not averages
KIT = [("set", "Full set with a bag"), ("driver", "Driver"), ("irons", "Set of irons"), ("putter", "Putter"),
       ("wedge", "Wedge"), ("bag", "Golf bag"), ("ball", "Dozen balls"), ("rangefinder", "Rangefinder"),
       ("electric-trolley", "Electric trolley")]


def gbp(v, pence=None):
    pence = (v != int(v)) if pence is None else pence
    return f"£{v:,.2f}" if pence else f"£{v:,.0f}"


def kit(models):
    rows = []
    for t, label in KIT:
        p = [m["minPrice"] for m in models if m.get("type") == t and m.get("minPrice")]
        if len(p) >= 20:
            rows.append({"t": t, "label": label, "mid": round(statistics.median(p), 2), "n": len(p)})
    return rows


def sums(d, mids, rounds, balls, years):
    extras = rounds * balls * mids["ball"] / 12 + mids["set"] / years
    return d["subs"]["members_avg"] + extras, rounds * d["green_fees"]["years"][-1][1] + extras


def bars(years, big=False):
    top = max(v for _, v in years)
    return '<div class="cg-bars" role="img" aria-label="' + ", ".join(f"{y}: {gbp(v)}" for y, v in years) + '">' + "".join(
        f'<div><b>{gbp(v)}</b><i style="height:{round(v / top * 120)}px"></i><span>{y}</span></div>' for y, v in years) + "</div>"


def page(d, rows):
    s, g, t = d["subs"], d["green_fees"], d["top100"]
    mids = {r["t"]: r["mid"] for r in rows}
    fee = g["years"][-1][1]
    even = math.ceil(s["members_avg"] / fee)
    mem, pay = sums(d, mids, **START)
    crumbs, schema = breadcrumb([("Home", "/"), ("Cost of golf", None)])
    conf = json.dumps({"sub": s["members_avg"], "fee": fee, "ball": mids["ball"], "set": mids["set"]}, separators=(",", ":"))
    kit_rows = "".join(f'<tr><th scope="row">{r["label"]}</th><td>{gbp(r["mid"], True)}</td><td>{r["n"]}</td></tr>' for r in rows)
    body = f"""<div class="pp-wrap cg">
{crumbs}
<section class="pp-hub-top">
  <h1>What does golf cost in the UK?</h1>
  <p>At the average green fee, a typical club membership pays for itself after <strong>{even} rounds a year</strong>. Below that, paying as you play is cheaper.</p>
</section>
<div class="cg-tiles">
  <div class="pp-card"><span>Typical membership</span><b>{gbp(s["members_avg"])}</b><small>a year at a members’ club, {s["year"]}</small></div>
  <div class="pp-card"><span>Average green fee</span><b>{gbp(fee)}</b><small>a visitor round, {g["years"][-1][0]}</small></div>
  <div class="pp-card"><span>Top 100 course</span><b>{gbp(t["years"][-1][1])}</b><small>a summer round, {t["years"][-1][0]}</small></div>
  <div class="pp-card"><span>First full set</span><b>{gbp(mids["set"])}</b><small>new with a bag, the middle price today</small></div>
</div>
<section class="pp-block" id="cg-calc" data-cg='{conf}'>
  <h2>Work out yours</h2>
  <div class="cg-calc">
    <div class="pp-card cg-form">
      <label>Rounds a year <output id="cg-r-o">{START["rounds"]}</output><input type="range" id="cg-r" min="1" max="120" value="{START["rounds"]}"></label>
      <label>Balls lost a round <output id="cg-b-o">{START["balls"]}</output><input type="range" id="cg-b" min="0" max="8" value="{START["balls"]}"></label>
      <label>Years your clubs last <output id="cg-y-o">{START["years"]}</output><input type="range" id="cg-y" min="1" max="15" value="{START["years"]}"></label>
      <div class="cg-pair">
        <label for="cg-sub">Membership a year (£)<input type="number" inputmode="decimal" id="cg-sub" min="0" max="50000" value="{s["members_avg"]}"></label>
        <label for="cg-fee">Your green fee (£)<input type="number" inputmode="decimal" id="cg-fee" min="0" max="2000" step="0.01" value="{fee:.2f}"></label>
        <label for="cg-kit">Cost of your clubs (£)<input type="number" inputmode="decimal" id="cg-kit" min="0" max="50000" step="0.01" value="{mids["set"]:.2f}"></label>
      </div>
      <p class="pp-small">These are starting points. Change any of them to match your golf.</p>
    </div>
    <div class="cg-out">
      <div class="cg-two" aria-live="polite">
        <div class="pp-card" id="cg-m"><span>As a member</span><b>{gbp(mem, True)}</b><small>{gbp(mem / START["rounds"], True)} a round</small></div>
        <div class="pp-card" id="cg-p"><span>Pay as you play</span><b>{gbp(pay, True)}</b><small>{gbp(pay / START["rounds"], True)} a round</small></div>
      </div>
      <p class="cg-say" id="cg-say">At {START["rounds"]} rounds, paying as you play is {gbp(mem - pay, True)} a year cheaper.</p>
      <div class="pp-card cg-chart" id="cg-chart"></div>
    </div>
  </div>
</section>
<section class="pp-block">
  <h2>Is golf getting dearer?</h2>
  <div class="cg-calc">
    <div class="pp-card cg-pad"><h3>Average green fee</h3>{bars(g["years"])}<p class="pp-small">What visitors paid, on average, across UK and Irish clubs.</p></div>
    <div class="pp-card cg-pad"><h3>Top 100 course in summer</h3>{bars(t["years"])}<p class="pp-small">Weekend price where visitors can play at weekends, otherwise weekday.</p></div>
  </div>
</section>
<section class="pp-block">
  <h2>What clubs charge</h2>
  <ul class="cg-list">
    <li>Half of members’ clubs charge between <strong>{gbp(s["members_mid"][0])} and {gbp(s["members_mid"][1])}</strong> a year. The full range is {gbp(s["members_low"])} to {gbp(s["members_high"])}.</li>
    <li>Privately owned clubs average <strong>{gbp(s["prop_avg"])}</strong>.</li>
    <li>Where members’ clubs charge a joining fee, it averages <strong>{gbp(s["joining_avg"])}</strong>, up from {gbp(s["joining_prev"])} a year earlier. Our sums leave it out.</li>
    <li>Every members’ club in the survey planned to raise its fees, by {s["rise_avg"]}% on average.</li>
  </ul>
</section>
<section class="pp-block">
  <h2>What kit costs today</h2>
  <p class="pp-small">The middle price of every new model we track, at its cheapest UK shop. Half cost less, half cost more.</p>
  <div class="pp-card cg-tab"><table><thead><tr><th scope="col">Kit</th><th scope="col">Middle price</th><th scope="col">Models</th></tr></thead><tbody>{kit_rows}</tbody></table></div>
  <p><a class="pp-btn" href="/prices/start-golf/">See the cheapest first kit</a></p>
</section>
<section class="pp-block">
  <h2>Where the numbers come from</h2>
  <ul class="cg-list">
    <li>Memberships: <a href="{s["url"]}" rel="noopener">{s["source"]}</a> ({s["members_clubs"]} members’ clubs and {s["prop_clubs"]} privately owned clubs).</li>
    <li>Green fees: <a href="{g["url"]}" rel="noopener">{g["source"]}</a>. It counts every visitor round, including cheaper weekday and late ones, so a Saturday morning will usually cost more.</li>
    <li>Top 100: <a href="{t["url"]}" rel="noopener">{t["source"]}</a>.</li>
    <li>Kit: our own price checks across multiple UK retailers, refreshed through the day.</li>
  </ul>
  <p class="pp-small">Travel, food, lessons, competition fees and insurance aren’t included.</p>
</section>
</div>
<script src="/js/cost-of-golf.js" defer></script>"""
    return page_shell(title="What Does Golf Cost in the UK? 2026 Cost of Golf Index | GolfPrice AI",
                      description=f"UK golf costs in one place: average membership {gbp(s['members_avg'])} a year, average green fee {gbp(fee)}, and live kit prices. Work out your own cost per round.",
                      canonical=f"{SITE}/cost-of-golf/", body=body, section="improve", schema=[schema], noindex=not OPEN_TO_SEARCH, og_image="/assets/cost-of-golf/share.jpg",
                      extra_head='<link rel="stylesheet" href="/css/cost-of-golf.css">\n')


def build(root):
    d = json.loads((root / "data/cost-of-golf.json").read_text(encoding="utf-8"))
    rows = kit(json.loads((root / "data/models.json").read_text(encoding="utf-8"))["models"])
    if not {"ball", "set"} <= {r["t"] for r in rows}:
        return []   # a thin feed day: leave yesterday's page alone
    return ["/cost-of-golf/"] if _write(root / "cost-of-golf/index.html", page(d, rows)) else []
