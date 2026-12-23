"""Last Tee Time (/courses/last-tee-time/): the latest you can tee off and still finish in daylight.

Three things, all of which look after themselves:
  the page       pick any of the 2,800+ UK courses, a day and a pace (js/last-tee.js, js/sun.js)
  the calendar   one free feed per area that puts the weekend's last tee time in a golfer's phone calendar
                 (calendar/<place>.ics, 14 months ahead, remade at the start of each month)
  the club box   /embed/last-tee/: a live box a golf club pastes on its own website

Why (23 Dec 2026): a trolley shop's one-day table of last tee times was covered by National Club Golfer and Yahoo.
Ours covers every course, every day, and never needs updating: it is only sums (NOAA's solar equations).
One page, not one per town (FINDABILITY.md: no doorway pages); widget links are nofollow (Google's widget-link rule).
Called from course_pages.build() on every price run. Run on its own: python scripts/last_tee.py
"""
import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "courses" / "last-tee-time"
URL = "/courses/last-tee-time/"
UK = ZoneInfo("Europe/London")
V = "20261224"
# name, latitude, longitude; the printed table uses the starred ones
PLACES = [
    ("Aberdeen", 57.15, -2.09, 1), ("Inverness", 57.48, -4.22, 1), ("St Andrews", 56.34, -2.80, 1), ("Edinburgh", 55.95, -3.19, 1),
    ("Glasgow", 55.86, -4.25, 1), ("Dumfries", 55.07, -3.61, 0), ("Belfast", 54.60, -5.93, 1), ("Portrush", 55.20, -6.65, 1),
    ("Newcastle", 54.97, -1.61, 1), ("Carlisle", 54.89, -2.93, 0), ("York", 53.96, -1.08, 0), ("Leeds", 53.80, -1.55, 1), ("Hull", 53.74, -0.33, 0),
    ("Southport", 53.65, -3.01, 0), ("Manchester", 53.48, -2.24, 1), ("Liverpool", 53.41, -2.98, 1), ("Sheffield", 53.38, -1.47, 0),
    ("Nottingham", 52.95, -1.15, 1), ("Stoke-on-Trent", 53.00, -2.18, 0), ("Shrewsbury", 52.71, -2.75, 0), ("Leicester", 52.64, -1.13, 0),
    ("Norwich", 52.63, 1.30, 1), ("Birmingham", 52.48, -1.90, 1), ("Cambridge", 52.21, 0.12, 0), ("Ipswich", 52.06, 1.16, 0),
    ("Oxford", 51.75, -1.26, 0), ("Gloucester", 51.86, -2.24, 0), ("London", 51.51, -0.13, 1), ("Reading", 51.45, -0.97, 0), ("Guildford", 51.24, -0.57, 0),
    ("Canterbury", 51.28, 1.08, 0), ("Brighton", 50.82, -0.14, 1), ("Southampton", 50.90, -1.40, 1), ("Bournemouth", 50.72, -1.88, 0),
    ("Bristol", 51.45, -2.59, 1), ("Exeter", 50.72, -3.53, 0), ("Plymouth", 50.38, -4.14, 1), ("Penzance", 50.12, -5.54, 1),
    ("Cardiff", 51.48, -3.18, 1), ("Swansea", 51.62, -3.94, 0), ("Aberystwyth", 52.42, -4.08, 0), ("Bangor", 53.23, -4.13, 0),
]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
ROUND18, ROUND9 = 240, 120


def slug(n):
    return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")


def sun(d, lat, lon, sign):
    """Sunrise (-1) or sunset (1) on date d, as UTC minutes after midnight (js/sun.js does the same sums)."""
    r, t = math.pi / 180, 720.0
    jd = datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp() / 86400 + 2440587.5
    for _ in range(3):
        T = (jd + t / 1440 - 2451545) / 36525
        L = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360
        M = 357.52911 + T * (35999.05029 - 0.0001537 * T)
        e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T)
        C = (math.sin(M * r) * (1.914602 - T * (0.004817 + 0.000014 * T)) + math.sin(2 * M * r) * (0.019993 - 0.000101 * T)
             + math.sin(3 * M * r) * 0.000289)
        om = 125.04 - 1934.136 * T
        lam = L + C - 0.00569 - 0.00478 * math.sin(om * r)
        eps = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60 + 0.00256 * math.cos(om * r)
        dec = math.asin(math.sin(eps * r) * math.sin(lam * r))
        v = math.tan(eps / 2 * r) ** 2
        eq = 4 / r * (v * math.sin(2 * L * r) - 2 * e * math.sin(M * r) + 4 * e * v * math.sin(M * r) * math.cos(2 * L * r)
                      - 0.5 * v * v * math.sin(4 * L * r) - 1.25 * e * e * math.sin(2 * M * r))
        c = math.cos(90.833 * r) / (math.cos(lat * r) * math.cos(dec)) - math.tan(lat * r) * math.tan(dec)
        if not -1 <= c <= 1:
            return None
        t = 720 - 4 * lon - eq + sign * 4 * math.acos(c) / r
    return t


def clock(d, minutes):
    """UTC minutes on date d as a UK clock time, rounded down so it is never a minute late."""
    return (datetime(d.year, d.month, d.day, tzinfo=timezone.utc) + timedelta(minutes=math.floor(minutes))).astimezone(UK).strftime("%H:%M")


def last(d, lat, lon, length=ROUND18):
    return clock(d, sun(d, lat, lon, 1) - length)


# ---------------------------------------------------------------- calendar feeds
def fold(line):
    """iCalendar lines are at most 75 bytes; longer ones continue on the next line after a space."""
    out, cur = [], b""
    for ch in line:
        b = ch.encode()
        if len(cur) + len(b) > (75 if not out else 74):
            out.append(cur.decode())
            cur = b""
        cur += b
    out.append(cur.decode())
    return "\r\n ".join(out)


def ics(name, lat, lon, first):
    """One all-day entry per weekend: quiet (marked as free time, no alarm) and useful at a glance."""
    stamp, end = first.strftime("%Y%m%dT000000Z"), date(first.year + 1, first.month, 1) + timedelta(days=62)
    d = first + timedelta(days=(5 - first.weekday()) % 7)
    link = "https://golfpriceai.com/courses/last-tee-time/?utm_source=calendar&utm_medium=ics&utm_campaign=last-tee"
    drops = "https://golfpriceai.com/prices/drops/?utm_source=calendar&utm_medium=ics&utm_campaign=last-tee"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//GolfPrice AI//Last Tee Time//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             f"X-WR-CALNAME:Last tee time ({name})", "X-WR-TIMEZONE:Europe/London", "REFRESH-INTERVAL;VALUE=DURATION:P7D", "X-PUBLISHED-TTL:P7D"]
    while d < end:
        sunday, monday = d + timedelta(days=1), d + timedelta(days=2)
        t18, t9 = last(d, lat, lon), last(d, lat, lon, ROUND9)
        desc = (f"Saturday near {name}: tee off by {t18} for 18 holes or {t9} for 9\\, sunset {clock(d, sun(d, lat, lon, 1))}.\\n"
                f"Sunday: {last(sunday, lat, lon)} for 18\\, {last(sunday, lat, lon, ROUND9)} for 9\\, sunset {clock(sunday, sun(sunday, lat, lon, 1))}.\\n"
                f"Allows 4 hours for 18.\\n\\nYour own course: {link}\\nThis week's genuine golf price drops: {drops}")
        lines += ["BEGIN:VEVENT", f"UID:last-tee-{slug(name)}-{d:%Y%m%d}@golfpriceai.com", f"DTSTAMP:{stamp}", f"DTSTART;VALUE=DATE:{d:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{monday:%Y%m%d}", f"SUMMARY:⛳ Last tee time {t18} for 18\\, {t9} for 9", f"DESCRIPTION:{desc}",
                  f"URL:{link}", "TRANSP:TRANSPARENT", "END:VEVENT"]
        d += timedelta(days=7)
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(x) for x in lines) + "\r\n"


# ---------------------------------------------------------------- the page
def month_table(year):
    rows = []
    for n, lat, lon, show in PLACES:
        if show:
            rows.append((n, [last(date(year, m, 15), lat, lon) for m in range(1, 13)]))
    rows.sort(key=lambda r: r[1][11])
    return rows


def chart(year):
    """Three places through the year: the latest tee-off for 18, as lines (inline SVG, no script)."""
    W, H, L, T, B = 760, 300, 52, 16, 34
    lo, hi = 11 * 60, 18 * 60 + 30
    x = lambda i: L + (W - L - 96) * i / 52
    y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))
    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Last tee time for 18 holes through {year} in Penzance, Birmingham and Aberdeen">']
    for h in range(12, 19, 2):
        out.append(f'<line x1="{L}" x2="{W-96}" y1="{y(h*60):.0f}" y2="{y(h*60):.0f}" stroke="#e4e6e0"/><text x="{L-8}" y="{y(h*60)+4:.0f}" text-anchor="end" font-size="13" fill="#5b665f">{h}:00</text>')
    for m in range(0, 12, 2):
        i = (date(year, m + 1, 1) - date(year, 1, 1)).days / 7
        out.append(f'<text x="{x(i):.0f}" y="{H-10}" font-size="13" fill="#5b665f">{MONTHS[m]}</text>')
    label_y = {}
    for n, col in (("Penzance", "#c77700"), ("Birmingham", "#14211a"), ("Aberdeen", "#2f8a1f")):
        _, lat, lon, _ = next(p for p in PLACES if p[0] == n)
        pts = []
        for i in range(53):
            d = min(date(year, 1, 1) + timedelta(days=7 * i), date(year, 12, 31))
            hh, mm = map(int, last(d, lat, lon).split(":"))
            pts.append((x(i), y(hh * 60 + mm)))
        label_y[n] = pts[-1][1]
        out.append(f'<polyline fill="none" stroke="{col}" stroke-width="3" stroke-linejoin="round" points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts)}"/>')
    ys = sorted(label_y.items(), key=lambda kv: kv[1])
    prev = -99
    for n, v in ys:
        v = max(v, prev + 17)
        prev = v
        col = {"Penzance": "#a86400", "Birmingham": "#14211a", "Aberdeen": "#2f8a1f"}[n]
        out.append(f'<text x="{W-90}" y="{v+4:.0f}" font-size="13" font-weight="700" fill="{col}">{n}</text>')
    return "".join(out) + "</svg>"


CSS = """<style>
.lt-tool{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:24px;align-items:stretch}
.lt-in{display:flex;flex-direction:column;gap:12px}.lt-in label{font-size:14px;font-weight:600;display:flex;flex-direction:column;gap:6px}
.lt-in input,.lt-in select{min-height:48px;border:1px solid #cfd5cb;border-radius:12px;padding:0 14px;font-size:16px;background:#fff;width:100%;color:#14211a}
.lt-two{display:grid;grid-template-columns:1fr 1fr;gap:12px}.lt-find{position:relative}
.lt-list{position:absolute;z-index:5;left:0;right:0;top:100%;margin:4px 0 0;padding:6px;list-style:none;background:#fff;border:1px solid #cfd5cb;border-radius:12px;box-shadow:0 12px 30px rgba(20,33,26,.14)}
.lt-list button{width:100%;min-height:44px;border:0;background:none;text-align:left;font-size:15px;padding:8px 10px;border-radius:8px;cursor:pointer;color:#14211a}.lt-list button:hover,.lt-list button:focus{background:#eef6ea}.lt-list span,.lt-none{color:#5b665f;font-size:13px}.lt-none{padding:10px}
.lt-ghost{min-height:44px;border:1px solid #cfd5cb;background:#fff;border-radius:12px;font-weight:600;font-size:15px;cursor:pointer;color:#14211a}
.lt-out{background:#14211a;color:#fff;border-radius:20px;padding:24px;display:flex;flex-direction:column;gap:14px}
.lt-out p{margin:0;color:#c4d0c8;font-size:15px}.lt-out p b{color:#fff}.lt-big{display:grid;grid-template-columns:1.2fr 1fr;gap:12px;align-items:end}
.lt-big strong{display:block;font:800 56px/1 Poppins,sans-serif;color:#8fd97c}.lt-big div+div strong{font-size:34px;color:#fff}.lt-big span{font-size:14px;color:#c4d0c8}
.lt-bar{position:relative;height:16px;border-radius:8px;background:#0a130e;margin-top:26px}.lt-bar i{position:absolute;top:0;bottom:0;border-radius:8px}
#lt-light{background:#5a6b3a}#lt-safe{background:#8fd97c}.lt-bar em{position:absolute;top:-22px;transform:translateX(-50%);font-style:normal;font-size:12px;font-weight:700;color:#fff}.lt-bar em:after{content:"";position:absolute;left:50%;top:18px;width:2px;height:24px;background:#fff}
.lt-facts{display:flex;gap:18px;flex-wrap:wrap;font-size:14px;color:#c4d0c8}.lt-facts b{color:#fff}
.lt-share{align-self:flex-start;min-height:44px;border:0;border-radius:12px;background:#fff;color:#14211a;font-weight:700;padding:0 18px;cursor:pointer;font-size:15px}
.lt-t{width:100%;border-collapse:collapse;font-size:15px}.lt-t th,.lt-t td{padding:10px 8px;border-bottom:1px solid #e4e6e0;text-align:left;white-space:nowrap}.lt-t thead th{font-size:13px;color:#5b665f}
.lt-scroll{overflow-x:auto}.lt-chart svg{display:block;width:100%;min-width:600px}.lt-t tbody th{position:sticky;left:0;background:#fff}
.lt-cal{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px}.lt-cal a{display:inline-flex;align-items:center;min-height:46px;padding:0 18px;border-radius:12px;background:#2b7a1e;color:#fff;font-weight:700;text-decoration:none}.lt-cal a+a{background:#fff;color:#14211a;border:1px solid #cfd5cb}
.lt-club{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,420px);gap:24px}.lt-club textarea{width:100%;font:12px/1.45 ui-monospace,Menlo,monospace;border:1px solid #cfd5cb;border-radius:10px;padding:10px}.lt-club iframe{width:100%;height:236px;border:0}
.lt-faq details{background:#fff;border:1px solid #e4e6e0;border-radius:14px;padding:14px 16px;margin-bottom:10px}.lt-faq summary{font-weight:700;cursor:pointer}.lt-faq p{margin:10px 0 0;color:#4a554e}
@media(max-width:820px){.lt-tool,.lt-club{grid-template-columns:minmax(0,1fr)}.lt-out{order:-1}.lt-big strong{font-size:48px}}
</style>
"""


def page(year, total):
    from price_pages import SITE, breadcrumb, esc, page_shell
    by = {p[0]: p for p in PLACES}
    dec, jun = date(year, 12, 21), date(year, 6, 21)
    t = lambda n, d, ln=ROUND18: last(d, by[n][1], by[n][2], ln)
    # the shortest and longest days, from the sums
    rows = month_table(year)
    head = "".join(f"<th scope=\"col\">{m}</th>" for m in MONTHS)
    body_rows = "".join(f'<tr><th scope="row">{esc(n)}</th>' + "".join(f"<td>{v}</td>" for v in ts) + "</tr>" for n, ts in rows)
    crumbs_html, crumbs = breadcrumb([("Home", "/"), ("Golf courses", "/courses/"), ("Last tee time", None)])
    faqs = [
        ("What time should I tee off to finish 18 holes before dark?",
         f"Take 4 hours off sunset. On the shortest day of the year (21 December) that means teeing off by {t('London', dec)} in London, {t('Manchester', dec)} in Manchester and {t('Aberdeen', dec)} in Aberdeen. On the longest day it’s {t('London', jun)} in London and {t('Aberdeen', jun)} in Aberdeen."),
        ("How late can I tee off for 9 holes?",
         f"Allow 2 hours before sunset. In mid-January that’s about {t('Birmingham', date(year, 1, 15), ROUND9)} in Birmingham; by mid-April it’s about {t('Birmingham', date(year, 4, 15), ROUND9)}."),
        ("Can you play golf after sunset?",
         "For a little while. There’s usually about half an hour of usable light after sunset on a clear evening, less under cloud or trees. We count to sunset, so that half hour is your safety margin, not your plan. Many courses also set their own last tee time, so check with the pro shop."),
        ("How are these times worked out?",
         "From the sun’s position at the course you pick, using the solar equations published by the US weather and ocean agency NOAA. Sunset is when the top edge of the sun meets a flat horizon, so hills and tall trees bring the dark on sooner. We take off 4 hours for 18 holes unless you change the pace, and round down to the minute."),
        ("Is the calendar free, and will it spam me?",
         "It’s free, needs no email address and adds one all-day entry per weekend, marked as free time and with no alarm. Delete the calendar any time and it’s gone. We can’t see who has subscribed."),
        ("Can our golf club put this on its website?",
         "Yes, free. Pick your course above, then copy the code further down this page. The box works out the right time every day by itself, so nobody at the club has to update it. No ads and no tracking cookies."),
    ]
    places = json.dumps([{"n": n, "s": slug(n), "lat": a, "lon": b} for n, a, b, _ in PLACES], separators=(",", ":"))
    body = f"""<div class="pp-wrap lt" id="lt" data-places="{esc(places)}">
{crumbs_html}
<section class="pp-hub-top">
  <h1>Last tee time: when to tee off before dark</h1>
  <p class="pp-answer">To finish 18 holes in daylight, tee off at least 4 hours before sunset. In mid-December that’s about {t('London', date(year, 12, 15))} in London and {t('Glasgow', date(year, 12, 15))} in Glasgow. Pick your course for today’s exact time.</p>
</section>
<section class="pp-block lt-tool">
  <div class="lt-in pp-card" style="padding:22px">
    <div class="lt-find"><label for="lt-q">Your course or town<input id="lt-q" type="text" placeholder="e.g. Woodhall Spa, or Harrogate" autocomplete="off" role="combobox" aria-expanded="false" aria-controls="lt-list" aria-autocomplete="list"></label><ul class="lt-list" id="lt-list" hidden></ul></div>
    <button type="button" class="lt-ghost" id="lt-me">Use my location</button>
    <div class="lt-two"><label for="lt-day">Day<input id="lt-day" type="date"></label>
    <label for="lt-pace">Pace for 18<select id="lt-pace"><option value="210">3h 30m</option><option value="240" selected>4 hours</option><option value="270">4h 30m</option><option value="300">5 hours</option></select></label></div>
    <p class="pp-small" style="margin:0">Works for {total:,} UK courses. Your location stays on your device.</p>
  </div>
  <div class="lt-out" aria-live="polite">
    <p>Last tee time at <b id="lt-where">Birmingham</b> <span id="lt-when">today</span></p>
    <div class="lt-big"><div><strong id="lt-18">–</strong><span>for 18 holes</span></div><div><strong id="lt-9">–</strong><span>for 9 holes</span></div></div>
    <div class="lt-bar" aria-hidden="true"><i id="lt-light"></i><i id="lt-safe"></i><em id="lt-m18">18</em><em id="lt-m9">9</em></div>
    <div class="lt-facts"><span>Sunrise <b id="lt-rise">–</b></span><span>Sunset <b id="lt-set">–</b></span><span>Daylight <b id="lt-len">–</b></span></div>
    <p id="lt-live"></p>
    <button type="button" class="lt-share" id="lt-share">Send to the group chat</button>
  </div>
</section>
<section class="pp-block"><h2>The next 7 days</h2><div class="pp-card lt-scroll" style="padding:6px 18px"><table class="lt-t"><thead><tr><th scope="col">Day</th><th scope="col">18 holes</th><th scope="col">9 holes</th><th scope="col">Sunset</th></tr></thead><tbody id="lt-week"></tbody></table></div></section>
<section class="pp-block"><h2>Get it in your phone’s calendar</h2>
  <p>One quiet entry each weekend with the last tee time near <b id="lt-calname">Birmingham</b>. It updates itself, there’s no email to give and no alarm to swear at.</p>
  <div class="lt-cal"><a id="lt-apple" href="webcal://golfpriceai.com{URL}calendar/birmingham.ics">Add to iPhone or Mac</a><a id="lt-google" href="https://calendar.google.com/calendar/render?cid=webcal%3A%2F%2Fgolfpriceai.com%2Fcourses%2Flast-tee-time%2Fcalendar%2Fbirmingham.ics" rel="nofollow noopener" target="_blank">Google Calendar</a><a id="lt-outlook" href="https://outlook.live.com/calendar/0/addfromweb?url=https%3A%2F%2Fgolfpriceai.com%2Fcourses%2Flast-tee-time%2Fcalendar%2Fbirmingham.ics" rel="nofollow noopener" target="_blank">Outlook</a></div>
</section>
<section class="pp-block"><h2>Last tee times across the UK, month by month</h2>
  <p>The latest tee-off for 18 holes in 4 hours on the 15th of each month in {year}, UK clock time. Penzance gets {_gap(t('Aberdeen', dec), t('Penzance', dec))} longer than Aberdeen to reach the first tee on the shortest day; in June Aberdeen wins by {_gap(t('Penzance', jun), t('Aberdeen', jun))}.</p>
  <div class="pp-card lt-scroll lt-chart" style="padding:16px">{chart(year)}</div>
  <div class="pp-card lt-scroll" style="padding:6px 18px;margin-top:14px"><table class="lt-t"><thead><tr><th scope="col">Near</th>{head}</tr></thead><tbody>{body_rows}</tbody></table></div>
</section>
<section class="pp-block" id="club"><h2>For golf clubs: put it on your website, free</h2>
  <div class="lt-club"><div><p>Save the pro shop some phone calls. This box shows today’s last tee time at your course and works itself out every day, so there’s nothing to update. Pick your course at the top, then copy the code.</p>
  <label for="lt-code" class="pp-small">Code for your website</label><textarea id="lt-code" rows="5" readonly></textarea>
  <button type="button" class="lt-ghost" id="lt-copy" style="padding:0 18px;margin-top:8px">Copy the code</button></div>
  <iframe id="lt-frame" title="Preview of the last tee time box" loading="lazy"></iframe></div>
</section>
<section class="pp-block lt-faq"><h2>Last tee time questions</h2>{''.join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in faqs)}</section>
<section class="pp-block"><p class="pp-small">Too dark to play? Try <a href="/play/par-price/">today’s Par Price</a>, see <a href="/prices/drops/">which golf prices genuinely dropped</a>, or find <a href="/courses/">another course nearby</a>. Course list © <a href="https://www.openstreetmap.org/copyright" rel="noopener">OpenStreetMap contributors</a> (ODbL).</p></section>
</div>
<script src="/js/sun.js?v={V}" defer></script><script src="/js/last-tee.js?v={V}" defer></script>"""
    desc = f"The latest you can tee off and still finish 18 or 9 holes in daylight, at any of {total:,} UK golf courses, any day. Free tool and phone calendar."
    app = {"@context": "https://schema.org", "@type": "WebApplication", "name": "Last Tee Time", "url": SITE + URL, "applicationCategory": "SportsApplication",
           "operatingSystem": "Any", "description": desc, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "GBP"}}
    fq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}
    return page_shell(title="Last Tee Time Today: When to Tee Off Before Dark (UK)", description=desc, canonical=SITE + URL, body=body,
                      section="courses", schema=[crumbs, app, fq], noindex=False, extra_head=CSS)


def _gap(a, b):
    f = lambda s: int(s[:2]) * 60 + int(s[3:])
    return f"{f(b) - f(a)} minutes"


def build(today=None):
    from price_pages import _write
    today = today or datetime.now(UK).date()
    try:
        total = len(json.loads((ROOT / "data" / "courses" / "uk.json").read_text(encoding="utf-8")).get("courses", []))
    except (OSError, ValueError):
        total = 0
    if not total:
        return [], []
    # From mid-December the printed table is next year's
    year = (today + timedelta(days=17)).year
    first = today.replace(day=1)
    for n, lat, lon, _ in PLACES:
        f = DIR / "calendar" / f"{slug(n)}.ics"
        txt = ics(n, lat, lon, first)
        if not f.exists() or f.read_bytes() != txt.encode():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(txt.encode())
    changed = [URL] if _write(DIR / "index.html", page(year, total)) else []
    return changed, [(URL.strip("/") + "/", None)]


if __name__ == "__main__":
    print(build())
