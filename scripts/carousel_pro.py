"""Premium carousels (John, 19-20 Dec 2026): 8-10 slides, every slide with a picture, a product or a data graphic,
a reason to swipe on each, a tool slide and a save/send slide. Slides are laid out in HTML and photographed by
headless Chrome, so the type, shadows, textures and depth are print quality.

Styles (each carousel series has one; green and gold base, one accent per series):
  noticeboard  the clubhouse corkboard: pinned polaroids, sticky notes, price tags, a red string that runs on
               from slide to slide (the reason to swipe), for the Fourball cast and banter series
  scorecard    cream scorecard card, for budgets and checklists (spec running=True adds the prices up as it goes)
  newused      one club a slide with a USED and a NEW swing tag, then a bar chart of the value each brand keeps

Rules the slides keep (also in .github/EDITOR.md): 1080x1350; words at least 64px in from every edge; one point
per slide in under 30 words; real products at today's lowest UK price with #Ad on the tag; no 'was' prices.
"""
import base64
import html as _h
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
LIB = ROOT / "assets" / "social" / "library"
W, H = 1080, 1350
GOLD = "#f4c43c"
GREEN = "#6ec85a"


def uri(p):
    return Path(p).resolve().as_uri()


def esc(s):
    return _h.escape(str(s))


def chrome():
    for c in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if shutil.which(c):
            return c
    raise RuntimeError("no Chrome on this machine")


def _blank_patch(im, page=None):
    """True if headless Chrome left part of the frame unpainted (a pure-white block, 20 Dec 2026: it happens
    now and then with frosted-glass panels). Pure white never appears in our photo slides otherwise."""
    import numpy as np
    px = np.asarray(im.convert("RGB")).astype(int)
    # pure white, or the page's own dark green showing through (#0d1d13): nothing painted there
    a = (px >= 252).all(2) | (np.abs(px - np.array(page or [13, 29, 19])).max(2) <= (1 if page else 4))
    # the unpainted part is always a flat white strip along the bottom or right edge of the frame
    bottom = a[-24:, :].all(0)  # columns whose last 24 rows are all white
    right = a[:, -24:].all(1)
    run = lambda v: max((len(r) for r in "".join("1" if x else "0" for x in v).split("0")), default=0)
    return run(bottom) >= 60 or run(right) >= 60


FIRST = {}  # slide 1's page for each carousel made this run, for its moving version (scripts/moving_first.py)


def shoot(html, out, w=W, h=H, budget=2500, check_blank=True):
    """Photograph one slide's HTML at w x h (JPEG for posting)."""
    from PIL import Image
    out = Path(out)
    if out.stem.endswith("-s1"):
        FIRST[out.stem[:-3]] = html
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "s.html"
        f.write_text(html, encoding="utf-8")
        png = Path(td) / "s.png"
        back = re.search(r"body\{+background:#([0-9a-f]{6})", html)  # the page's own colour shows where nothing was painted
        page = [int(back[1][k:k + 2], 16) for k in (0, 2, 4)] if back else None  # (27 Dec 2026: strips on the noticeboard and scorecard)
        for attempt in range(6):
            subprocess.run([chrome(), "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--mute-audio",
                            "--force-device-scale-factor=1", f"--window-size={w},{h + 150 * (attempt % 3)}", f"--virtual-time-budget={budget + attempt * 1500}",
                            f"--screenshot={png}", f.as_uri()], capture_output=True, timeout=120)
            im = Image.open(png).convert("RGB").crop((0, 0, w, h))
            if not (check_blank and _blank_patch(im, page)):
                break
            print("slide re-shot (part of it was left blank):", out.name)
        im.save(out, quality=92)
    return out


def phone_shot(url, out, w=390, h=844):
    """A phone-sized screenshot of a real site page (for the tool slide)."""
    out = Path(out)
    if "golfpriceai.com" in url:  # our cookie banner stays out of the picture (js/cookie-consent.js)
        url += ("&" if "?" in url else "?") + "shot=1"
    subprocess.run([chrome(), "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--mute-audio",
                    "--force-device-scale-factor=2", f"--window-size={w},{h}", "--virtual-time-budget=6000",
                    f"--screenshot={out}", url], capture_output=True, timeout=120)
    return out if out.exists() and out.stat().st_size > 5000 else None


BASE_CSS = f"""
@font-face{{font-family:Marker;src:url({uri(FONTS / 'PermanentMarker-Regular.ttf')})}}
@font-face{{font-family:Anton;src:url({uri(FONTS / 'Anton-Regular.ttf')})}}
@font-face{{font-family:Pop;src:url({uri(FONTS / 'Poppins-Bold.ttf')})}}
@font-face{{font-family:Inter;src:url({uri(FONTS / 'Inter-SemiBold.otf')})}}
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{W}px;height:{H}px;overflow:hidden}}
body{{position:relative;font-family:Pop}}
.abs{{position:absolute}}
"""

# ------------------------------------------------------------------ the clubhouse noticeboard

CORK = ("data:image/svg+xml;base64," + base64.b64encode((
    "<svg xmlns='http://www.w3.org/2000/svg' width='540' height='540'>"
    "<filter id='n' x='0' y='0'><feTurbulence type='fractalNoise' baseFrequency='0.75' numOctaves='4' seed='7'/>"
    "<feColorMatrix values='0 0 0 0 0.62  0 0 0 0 0.43  0 0 0 0 0.25  0 0 0 1.4 -0.38'/></filter>"
    "<rect width='540' height='540' fill='#b98552'/><rect width='540' height='540' filter='url(#n)'/>"
    "<filter id='m'><feTurbulence type='fractalNoise' baseFrequency='0.045' numOctaves='2' seed='3'/>"
    "<feColorMatrix values='0 0 0 0 0.35  0 0 0 0 0.22  0 0 0 0 0.1  0 0 0 0.9 -0.35'/></filter>"
    "<rect width='540' height='540' filter='url(#m)'/></svg>").encode()).decode())

NB_CSS = BASE_CSS + f"""
body{{background:#5a3a1e}}
.board{{position:absolute;inset:26px;background:url({CORK});background-size:540px 540px;border-radius:10px;
  box-shadow:inset 0 0 0 14px #6b4426,inset 0 0 0 18px #4a2d16,inset 0 0 90px rgba(40,20,5,.55)}}
.frame{{position:absolute;inset:0;border:26px solid transparent;border-image:linear-gradient(135deg,#7a4b26,#3d2210 40%,#8a5a30 60%,#3a200e) 1;pointer-events:none}}
.pol{{position:absolute;background:#fbfaf6;padding:18px 18px 0 18px;box-shadow:0 18px 30px rgba(30,12,0,.45),0 3px 6px rgba(30,12,0,.35)}}
.pol img{{display:block;object-fit:cover}}
.pol .cap{{font-family:Marker;color:#1d2a44;text-align:center;line-height:1}}
.pin{{position:absolute;width:34px;height:34px;border-radius:50%;
  background:radial-gradient(circle at 35% 30%,#ff8a7a,#d8231b 45%,#7a0d08 100%);box-shadow:4px 8px 8px rgba(0,0,0,.45);z-index:6}}
.pin.gold{{background:radial-gradient(circle at 35% 30%,#fff2b0,#e2a91c 45%,#7a5408 100%)}}
.note{{position:absolute;background:linear-gradient(180deg,#ffe76a,#ffd93b);font-family:Marker;color:#1d2a44;
  display:flex;align-items:center;justify-content:center;text-align:center;padding:30px;line-height:1.08;
  box-shadow:0 22px 26px -12px rgba(30,12,0,.55),0 2px 3px rgba(30,12,0,.25)}}
.note.green{{background:linear-gradient(180deg,#bff0a0,#a3e27f)}}
.tape{{position:absolute;height:54px;background:rgba(246,236,200,.78);box-shadow:0 2px 4px rgba(0,0,0,.15);z-index:5}}
.plate{{position:absolute;left:50%;transform:translateX(-50%);padding:16px 44px;border-radius:12px;
  background:linear-gradient(180deg,#f7dc7c,#d1a43a 50%,#b2862a);color:#3b2a08;font-family:Anton;letter-spacing:3px;
  box-shadow:0 10px 18px rgba(30,12,0,.5),inset 0 2px 0 rgba(255,255,255,.6);white-space:nowrap;z-index:7}}
.plate .sc{{position:absolute;top:50%;width:12px;height:12px;margin-top:-6px;border-radius:50%;background:#7b5a17;box-shadow:inset 1px 1px 1px rgba(255,255,255,.5)}}
.tag{{position:absolute;background:linear-gradient(180deg,#f3e2bd,#e8d2a2);border-radius:14px 14px 14px 14px;
  clip-path:polygon(18% 0,100% 0,100% 100%,18% 100%,0 50%);padding:26px 34px 26px 110px;color:#1d2a44;
  box-shadow:0 18px 24px -10px rgba(30,12,0,.6)}}
.tag .hole{{position:absolute;left:44px;top:50%;width:30px;height:30px;margin-top:-15px;border-radius:50%;background:#5a3a1e;box-shadow:inset 0 2px 4px rgba(0,0,0,.6)}}
.tag .ad{{position:absolute;right:20px;bottom:14px;font-family:Inter;font-size:22px;color:#6b5a3a}}
.tag .nm{{font-family:Pop;font-size:30px;line-height:1.15}}
.tag .pr{{font-family:Anton;font-size:96px;line-height:1.05;color:#0f3d22}}
.tag .ln{{font-family:Inter;font-size:22px;color:#4c3c20}}
.prod{{position:absolute;filter:drop-shadow(0 22px 18px rgba(20,8,0,.55));object-fit:contain;z-index:4}}
.count{{position:absolute;right:70px;top:66px;background:#fbfaf6;font-family:Marker;font-size:34px;color:#1d2a44;
  padding:8px 20px;transform:rotate(4deg);box-shadow:0 8px 12px rgba(30,12,0,.4);z-index:8}}
svg.string{{position:absolute;left:0;top:0;width:{W}px;height:{H}px;z-index:2;pointer-events:none}}
.card{{position:absolute;background:#fffdf7;background-image:repeating-linear-gradient(180deg,transparent 0 63px,#c9d8ef 63px 65px);border-top:10px solid #e2574c;padding:26px 34px;font-family:Pop;color:#1d2a44;line-height:64px;box-shadow:0 18px 26px -10px rgba(30,12,0,.55);z-index:5}}
.label{{position:absolute;font-family:Anton;color:#fbfaf6;letter-spacing:2px;text-shadow:0 4px 10px rgba(30,12,0,.7)}}
"""


def nb_string(points, enter=None, exit_=None):
    """The red string: pin to pin, sagging a little, coming in from the left edge at `enter` (y) and leaving
    from the right edge at `exit_` (y), so it runs on from slide to slide."""
    pts = list(points)
    if enter is not None:
        pts.insert(0, (-10, enter))
    if exit_ is not None:
        pts.append((W + 10, exit_))
    if len(pts) < 2:
        return ""
    d = f"M{pts[0][0]},{pts[0][1]}"
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        sag = min(60, abs(x1 - x0) * 0.08 + 18)
        d += f" Q{(x0 + x1) / 2},{max(y0, y1) + sag} {x1},{y1}"
    return (f"<svg class='string' viewBox='0 0 {W} {H}'><path d='{d}' fill='none' stroke='rgba(0,0,0,.28)' stroke-width='7' "
            f"transform='translate(5,9)'/><path d='{d}' fill='none' stroke='#c8241c' stroke-width='5'/></svg>")


def nb_page(body, i, n, string=""):
    count = f"<div class='count'>{i}/{n}</div>" if i else ""
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{NB_CSS}</style></head><body>"
            f"<div class='board'></div><div class='frame'></div>{body}{string}{count}</body></html>")


def polaroid(img, x, y, w, h, rot, cap="", cap_size=44, pin=True, z=3):
    pin_html = f"<div class='pin' style='left:{x + w / 2 + 2}px;top:{y - 8}px'></div>" if pin else ""
    capdiv = f"<div class='cap' style='font-size:{cap_size}px;height:{cap_size + 44}px;padding-top:14px'>{esc(cap)}</div>" if cap else "<div style='height:46px'></div>"
    return (f"<div class='pol' style='left:{x}px;top:{y}px;transform:rotate({rot}deg);z-index:{z}'>"
            f"<img src='{uri(img)}' style='width:{w - 36}px;height:{h}px'>{capdiv}</div>{pin_html}")


def price_tag(name, price, x, y, w, rot=-3, line="Lowest UK price we track"):
    return (f"<div class='tag' style='left:{x}px;top:{y}px;width:{w}px;transform:rotate({rot}deg);z-index:6'>"
            f"<div class='hole'></div><div class='ad'>#Ad</div><div class='nm'>{esc(name)}</div>"
            f"<div class='pr'>{esc(price)}</div><div class='ln'>{esc(line)}</div></div>")


def money(v):
    v = round(float(v), 2)  # never rounded: £189.95 stays £189.95
    return f"£{v:,.0f}" if v == int(v) else f"£{v:,.2f}"


def fourball(cast, tool_shot, out_dir, pid, words=None):
    """'Which four-ball member are you?': 9 slides. cast: list of dicts with key, name, title, line, photo,
    product {name, price, img} (img: a cut-out PNG path or None)."""
    n = 9
    t = {"plate": "CLUBHOUSE NOTICEBOARD", "hook": "Every four-ball has these five.", "ask": "Which one are you?", "label": "THE FOURBALL FILES",
         "plate2": "WHO'S WHO IN YOURS?", "payoff": "Comment your number.", "payoff2": "Then tag the four-ball.", "for": "FOR YOUR FOUR-BALL",
         "tool": "Fourball Alerts", "toolLine": "Each of you adds your kit. When it drops in price, the whole group hears.",
         "save": "Save this for club night.", "send": "Send it to your four-ball.", "url": "golfpriceai.com/fourball", **(words or {})}
    slides = []
    # 1: the hook. Five polaroids scattered round a big sticky note; the string leaves on the right.
    spots = [(80, 170, -6), (700, 160, 5), (60, 940, 4), (390, 975, -2), (716, 935, -5)]
    body = "<div class='plate' style='top:70px;font-size:40px'><span class='sc' style='left:16px'></span>" + esc(t['plate']) + "<span class='sc' style='right:16px'></span></div>"
    pins = []
    for c, (x, y, r) in zip(cast, spots):
        body += polaroid(c["photo"], x, y, 300, 290, r, c["short"], 40)
        pins.append((x + 152, y - 0))
    body += ("<div class='note' style='left:200px;top:560px;width:680px;height:360px;transform:rotate(-2deg);font-size:72px;z-index:6;flex-direction:column'>"
             "<div>" + esc(t['hook']) + "</div><div style='font-size:50px;margin-top:18px;color:#0f5a2c'>" + esc(t['ask']) + " &#8594;</div></div>")
    slides.append(nb_page(body, 0, n, nb_string([pins[0], pins[1]], exit_=300)))
    # 2-6: one member each. Slide 2 also works cold (Instagram re-shows it to people who scrolled past slide 1).
    enter = 300
    for k, c in enumerate(cast):
        i = k + 2
        rot = (-3, 2.5, -2, 3, -2.5)[k]
        y_out = (300, 240, 320, 260, 300)[k]
        body = (f"<div class='label' style='left:96px;top:86px;font-size:40px'>{esc(t['label'])}</div>"
                + polaroid(c["photo"], 80, 185, 560, 600, rot, c["name"], 58)
                + f"<div class='note' style='left:650px;top:205px;width:340px;height:300px;transform:rotate({-rot * 1.2:.1f}deg);font-size:58px;z-index:6;padding:22px'>{esc(c['title'])}</div>"
                + (f"<div class='card' style='left:80px;top:965px;width:500px;height:300px;font-size:42px;transform:rotate({rot * 0.4:.1f}deg)'>{esc(c['line'])}</div>" if c.get("product") else
                   f"<div class='card' style='left:80px;top:985px;width:920px;height:240px;font-size:54px;display:flex;align-items:center;justify-content:center;text-align:center;text-wrap:balance;line-height:64px;transform:rotate({rot * 0.3:.1f}deg)'>{esc(c['line'])}</div>"
                   + (polaroid(c["photo2"], 660, 560, 330, 340, -rot, "", pin=False, z=4) if c.get("photo2") else "")))
        p = c.get("product")
        if p:
            if p.get("img"):
                body += f"<img class='prod' src='{uri(p['img'])}' style='left:650px;top:540px;width:360px;height:430px;transform:rotate({rot}deg)'>"
            body += price_tag(p["name"], money(p["price"]), 560, 1015, 470, rot=-2.5)
        pins = [(362, 177), (822, 197)]
        slides.append(nb_page(body, i, n, nb_string(pins, enter=enter, exit_=y_out)))
        enter = y_out
    # 7: the payoff: everyone in a row, comment your number
    body = "<div class='plate' style='top:70px;font-size:40px'><span class='sc' style='left:16px'></span>" + esc(t['plate2']) + "<span class='sc' style='right:16px'></span></div>"
    xs = [70, 258, 446, 634, 822]
    pins = []
    for k, (c, x) in enumerate(zip(cast, xs)):
        y = 240 + (k % 2) * 60
        body += polaroid(c["photo"], x, y, 190, 210, (-4, 3, -2, 4, -3)[k], str(k + 1), 56)
        pins.append((x + 97, y - 8))
    body += ("<div class='note' style='left:150px;top:720px;width:780px;height:420px;transform:rotate(-1.5deg);font-size:58px;z-index:6;flex-direction:column'>"
             "<div>" + esc(t['payoff']) + "</div><div style='font-size:46px;margin-top:22px'>" + esc(t['payoff2']) + "</div></div>")
    slides.append(nb_page(body, 7, n, nb_string(pins, enter=enter, exit_=640)))
    # 8: the tool: Fourball Alerts, a real screenshot in a phone
    phone = (f"<div class='abs' style='left:560px;top:250px;width:420px;height:860px;border-radius:58px;background:#111;padding:16px;"
             f"box-shadow:0 30px 40px rgba(20,8,0,.6);transform:rotate(3deg);z-index:6'>"
             f"<img src='{uri(tool_shot)}' style='width:100%;height:100%;object-fit:cover;object-position:top;border-radius:44px'></div>") if tool_shot else ""
    body = ("<div class='label' style='left:96px;top:86px;font-size:40px'>" + esc(t['for']) + "</div>"
            "<div class='note' style='left:90px;top:250px;width:440px;height:440px;transform:rotate(-3deg);font-size:54px;z-index:6'>" + esc(t['tool']) + "</div>"
            "<div class='abs' style='left:96px;top:760px;width:440px;font-family:Pop;font-size:42px;line-height:1.22;color:#fffaf0;text-shadow:0 3px 12px rgba(30,12,0,.85);z-index:6'>"
            + esc(t['toolLine']) + "</div>" + phone)
    slides.append(nb_page(body, 8, n, nb_string([(310, 244), (770, 244)], enter=640, exit_=None)))
    # 9: save and send, with the branding
    body = ("<div class='note' style='left:170px;top:190px;width:740px;height:430px;transform:rotate(-2deg);font-size:66px;z-index:6;flex-direction:column'>"
            "<div>" + esc(t['save']) + "</div><div style='font-size:50px;margin-top:24px'>" + esc(t['send']) + "</div></div>"
            "<div class='pin gold' style='left:525px;top:180px'></div>"
            "<div class='plate' style='top:760px;font-size:96px;padding:26px 70px;letter-spacing:2px'><span class='sc' style='left:22px'></span>"
            "<span style='color:#1d2a44'>Golf</span><span style='color:#0f5a2c'>Price</span><span style='color:#1d2a44'> AI</span><span class='sc' style='right:22px'></span></div>"
            "<div class='abs' style='left:0;right:0;top:960px;text-align:center;font-family:Marker;font-size:52px;color:#fffaf0;text-shadow:0 3px 12px rgba(30,12,0,.85)'>Full Swing. Not full price.</div>"
            "<div class='abs' style='left:0;right:0;top:1045px;text-align:center;font-family:Pop;font-size:40px;color:#ffe76a;text-shadow:0 3px 12px rgba(30,12,0,.85)'>" + esc(t['url']) + "</div>")
    for k, c in enumerate(cast):  # the cast along the bottom: a picture on every slide
        body += polaroid(c["photo"], 70 + k * 190, 1125, 150, 120, (-5, 4, -3, 5, -4)[k], "", pin=False)
    slides.append(nb_page(body, 9, n, ""))
    out = []
    for i, page in enumerate(slides, 1):
        out.append(shoot(page, Path(out_dir) / f"{pid}-s{i}.jpg"))
    return out


# ------------------------------------------------------------------ the scorecard (budgets and checklists)

SC_CSS = BASE_CSS + f"""
body{{background:#0f2a18}}
.bg{{position:absolute;inset:0;background-size:cover;background-position:center;filter:saturate(1.05) brightness(.82)}}
.vig{{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 40%,rgba(0,0,0,0) 40%,rgba(6,20,10,.55) 100%)}}
.card{{position:absolute;background:#f7f1de;border-radius:26px;box-shadow:0 30px 50px rgba(0,0,0,.45),0 4px 10px rgba(0,0,0,.3);overflow:hidden}}
.card .head{{background:#0f4d2a;color:#f7f1de;font-family:Anton;letter-spacing:3px;display:flex;justify-content:space-between;align-items:center;padding:0 40px}}
.card .head b{{color:{GOLD};font-weight:normal}}
.grid{{display:grid;border-top:3px solid #0f4d2a}}
.grid div{{border-right:2px solid #cdbf98;border-bottom:2px solid #cdbf98;display:flex;align-items:center;justify-content:center;font-family:Pop;color:#163a24}}
.grid .h{{background:#e9dfbf;font-family:Anton;letter-spacing:2px;font-size:26px;color:#0f4d2a}}
.pen{{font-family:Marker;color:#1b3fa0}}
.circle{{border:5px solid #c8241c;border-radius:50%;padding:4px 22px}}
.prod{{position:absolute;object-fit:contain;filter:drop-shadow(0 30px 24px rgba(0,0,0,.5));z-index:4}}
.big{{font-family:Anton;color:#fff;text-align:center;text-shadow:0 6px 18px rgba(0,0,0,.55);line-height:1.02;position:absolute;left:80px;right:80px}}
.holes{{position:absolute;left:0;right:0;bottom:56px;display:flex;justify-content:center;gap:18px;z-index:6}}
.holes span{{width:58px;height:58px;border-radius:50%;background:rgba(247,241,222,.9);color:#0f4d2a;font-family:Anton;font-size:30px;
  display:flex;align-items:center;justify-content:center;box-shadow:0 4px 10px rgba(0,0,0,.35)}}
.holes span.on{{background:{GOLD};transform:scale(1.18)}}
.holes span.done{{background:#0f4d2a;color:{GOLD}}}
.ad{{font-family:Inter;font-size:22px;color:#6b5a3a}}
.flag{{position:absolute;z-index:5}}
"""


def sc_page(body, bg, holes_html=""):
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{SC_CSS}</style></head><body>"
            f"<div class='bg' style=\"background-image:url('{uri(bg)}')\"></div><div class='vig'></div>{body}{holes_html}</body></html>")


def sc_holes(n, on):
    return "<div class='holes'>" + "".join(
        f"<span class='{'on' if i == on else ('done' if i < on else '')}'>{i}</span>" for i in range(1, n + 1)) + "</div>"


def flag_svg(x, y, s=1.0):
    return (f"<svg class='flag' style='left:{x}px;top:{y}px' width='{int(90 * s)}' height='{int(150 * s)}' viewBox='0 0 90 150'>"
            f"<rect x='8' y='4' width='6' height='144' fill='#f7f1de'/><path d='M14 6 L84 26 L14 48 Z' fill='#c8241c'/></svg>")


def scorecard(spec, out_dir, pid):
    """A budget carousel on a scorecard: hook, one 'hole' per buy (product big, price circled like a birdie, what's
    left of the budget), the full card as the payoff, the tool, then save/send. spec: title, sub, budget, holes
    [{kit, name, price, img, line}], tool {shot, name, line, url}, bg (photo path)."""
    holes = spec["holes"]
    n = len(holes)
    budget = spec["budget"]
    bg = spec["bg"]
    slides = []
    # 1: the hook
    imgs = [h for h in holes if h.get("img")][:3]
    fan = "".join(f"<div class='card' style='left:{110 + k * 295}px;top:{790 + (k % 2) * 40}px;width:270px;height:290px;background:#fff;padding:22px;z-index:4;transform:rotate({(-7, 3, 8)[k]}deg)'>"
                  f"<img src='{uri(h['img'])}' style='width:100%;height:100%;object-fit:contain'></div>" if spec.get("whiteCards") else
                  f"<img class='prod' src='{uri(h['img'])}' style='left:{150 + k * 270}px;top:{760 + (k % 2) * 40}px;width:300px;height:330px;transform:rotate({(-10, 4, 12)[k]}deg)'>"
                  for k, h in enumerate(imgs))
    body = (f"<div class='big' style='top:120px;font-size:58px;color:{GOLD}'>{esc(spec['kicker'])}</div>"
            f"<div class='big' style='top:205px;font-size:128px'>{esc(spec['title'])}</div>"
            f"<div class='card' style='left:150px;top:560px;width:780px;height:150px;display:flex;align-items:center;justify-content:center;z-index:3'>"
            f"<span class='pen' style='font-size:46px;white-space:nowrap'>{esc(spec['sub'])} &#8594;</span></div>" + fan + flag_svg(870, 470))
    slides.append(sc_page(body, bg, ""))
    # 2..n+1: one hole each (slide 2 must also work cold)
    spent_note = []
    for i, h in enumerate(holes, 1):
        so_far = round(sum(x["price"] for x in holes[:i]), 2)
        col, val = ("TOTAL SO FAR", so_far) if spec.get("running") else (f"LEFT OF £{budget:g}", budget - h["price"])
        card = (f"<div class='card' style='left:70px;top:150px;width:940px;height:300px;z-index:3'>"
                f"<div class='head' style='height:78px;font-size:36px'><span>HOLE {i}</span><b>{esc(h['kit'].upper())}</b></div>"
                f"<div class='grid' style='grid-template-columns:1.6fr 1fr 1fr;grid-template-rows:56px 1fr'>"
                f"<div class='h'>KIT</div><div class='h'>PRICE</div><div class='h'>{col}</div>"
                f"<div style='font-size:30px;padding:0 22px;text-align:center;line-height:1.15'>{esc(h['name'])}</div>"
                f"<div><span class='pen circle' style='font-size:52px'>{esc(money(h['price']))}</span></div>"
                f"<div class='pen' style='font-size:52px;color:#0f6a34'>{esc(money(val))}</div></div></div>")
        prod = f"<img class='prod' src='{uri(h['img'])}' style='left:250px;top:470px;width:580px;height:560px'>" if h.get("img") else ""
        if spec.get("whiteCards") and h.get("img"):  # the shop's own photo, whole, on a white card
            prod = (f"<div class='card' style='left:270px;top:490px;width:540px;height:520px;background:#fff;padding:34px;z-index:4'>"
                    f"<img src='{uri(h['img'])}' style='width:100%;height:100%;object-fit:contain;display:block'></div>")
        line = (f"<div class='card' style='left:120px;top:1040px;width:840px;height:150px;display:flex;align-items:center;justify-content:center;"
                f"padding:0 40px;z-index:5;text-align:center'><span style='font-family:Pop;font-size:40px;color:#163a24;line-height:1.2'>{esc(h['line'])}</span>"
                f"<span class='ad' style='position:absolute;right:22px;bottom:10px'>#Ad</span></div>")
        slides.append(sc_page(card + prod + line, bg, sc_holes(n, i)))
    # payoff: the whole card
    rows = "".join(f"<div class='pen' style='font-size:40px'>{i}</div><div style='font-size:28px;justify-content:flex-start;padding-left:22px'>{esc(h['kit'])}</div>"
                   f"<div class='pen' style='font-size:40px'>{esc(money(h['price']))}</div>" for i, h in enumerate(holes, 1))
    body = (f"<div class='big' style='top:110px;font-size:84px'>{esc(spec.get('payoff') or 'WHICH HOLE ARE YOU PLAYING?')}</div>"
            f"<div class='card' style='left:110px;top:330px;width:860px;z-index:3'>"
            f"<div class='head' style='height:78px;font-size:34px'><span>{esc(spec.get('cardTitle') or f'THE £{budget:g} CARD')}</span><b>{esc(spec.get('cardNote') or f'ALL UNDER £{budget:g}')}</b></div>"
            f"<div class='grid' style='grid-template-columns:120px 1fr 260px;grid-auto-rows:92px'>"
            f"<div class='h'>HOLE</div><div class='h'>KIT</div><div class='h'>PRICE</div>{rows}</div></div>"
            f"<div class='big' style='top:{330 + 78 + 56 + 92 * n + 60}px;font-size:56px;color:{GOLD}'>{esc(spec.get('ask') or 'Comment your hole number.')}</div>")
    slides.append(sc_page(body, bg, ""))
    # the tool
    t = spec["tool"]
    phone = (f"<div class='abs' style='left:540px;top:260px;width:420px;height:860px;border-radius:58px;background:#111;padding:16px;"
             f"box-shadow:0 30px 40px rgba(0,0,0,.55);transform:rotate(3deg);z-index:6'>"
             f"<img src='{uri(t['shot'])}' style='width:100%;height:100%;object-fit:cover;object-position:top;border-radius:44px'></div>") if t.get("shot") else ""
    body = (f"<div class='card' style='left:80px;top:300px;width:430px;padding:40px 36px;z-index:5'>"
            f"<div style='font-family:Anton;font-size:30px;letter-spacing:2px;color:#0f6a34'>DO IT YOURSELF</div>"
            f"<div style='font-family:Anton;font-size:66px;line-height:1.05;color:#0f4d2a;margin:10px 0 20px'>{esc(t['name'])}</div>"
            f"<div style='font-family:Pop;font-size:34px;line-height:1.25;color:#163a24'>{esc(t['line'])}</div></div>" + phone)
    slides.append(sc_page(body, bg, ""))
    # save and send, with the branding
    body = (f"<div class='card' style='left:120px;top:200px;width:840px;height:330px;display:flex;flex-direction:column;align-items:center;justify-content:center;z-index:3'>"
            f"<span class='pen' style='font-size:62px'>{esc(spec.get('save') or 'Save this for the sales.')}</span>"
            f"<span class='pen' style='font-size:{46 if len(spec.get('send') or '') < 42 else 40}px;color:#c8241c;margin-top:16px;padding:0 60px;text-align:center;line-height:1.25'>{esc(spec.get('send') or 'Send it to whoever got the gift card.')}</span></div>"
            f"<div class='big' style='top:640px;font-size:130px'><span>Golf</span><span style='color:{GREEN}'>Price</span><span> AI</span></div>"
            f"<div class='big' style='top:800px;font-family:Marker;font-size:56px'>Full Swing. Not full price.</div>"
            f"<div class='big' style='top:900px;font-family:Pop;font-size:42px;color:{GOLD}'>{esc(spec['url'])}</div>" + flag_svg(470, 1010, 1.2))
    slides.append(sc_page(body, bg, ""))
    return [shoot(p, Path(out_dir) / f"{pid}-s{i}.jpg") for i, p in enumerate(slides, 1)]


# ------------------------------------------------------------------ photo glass (John's photos, frosted panels)

GL_CSS = BASE_CSS + f"""
body{{background:#0d1d13}}
.bg{{position:absolute;inset:0;width:{W}px;height:{H}px;object-fit:cover;filter:saturate(1.08) contrast(1.04)}}
.shade{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.28),rgba(0,0,0,0) 30%,rgba(0,0,0,0) 55%,rgba(0,0,0,.45))}}
.grade{{position:absolute;inset:0;mix-blend-mode:soft-light;background:linear-gradient(rgba(255,190,110,.22),rgba(255,150,60,.08) 60%,rgba(40,20,0,.18))}}
.glass{{position:absolute;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;color:#fff;
  background:rgba(10,22,14,.55);border:2px solid rgba(255,255,255,.3);border-radius:38px;backdrop-filter:blur(20px) saturate(1.25);
  -webkit-backdrop-filter:blur(20px) saturate(1.25);box-shadow:0 24px 48px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.25);z-index:5}}
.glass.light{{background:rgba(255,248,232,.78);color:#0f1f15;border-color:rgba(255,255,255,.75)}}
.glass > *{{text-box:trim-both cap alphabetic}}
.kick{{font-family:Inter;font-size:30px;letter-spacing:.14em;color:{GOLD}}}
.head{{font-family:Anton;color:#fff;line-height:1.04;letter-spacing:.01em}}
.gold{{color:{GOLD}}}
.prod{{position:absolute;object-fit:contain;filter:drop-shadow(0 30px 26px rgba(0,0,0,.55));z-index:6}}
.pcard{{position:absolute;background:#fff;border-radius:34px;padding:26px;z-index:6;display:flex;align-items:center;justify-content:center;
  box-shadow:0 26px 44px rgba(0,0,0,.42),0 3px 8px rgba(0,0,0,.2)}}
.pcard img{{width:100%;height:100%;object-fit:contain;display:block}}
.badge{{display:inline-flex;align-items:center;justify-content:center;background:{GOLD};color:#0f1f15;font-family:Anton;border-radius:24px;
  box-shadow:0 10px 22px rgba(0,0,0,.3)}}
.badge > span{{text-box:trim-both cap alphabetic}}
.small{{font-family:Inter;font-size:26px;color:rgba(255,255,255,.85)}}
.glass.light .small{{color:#3c4a40}}
.ad{{position:absolute;right:26px;bottom:20px;font-family:Inter;font-size:22px;color:rgba(255,255,255,.75)}}
.next{{position:absolute;right:64px;display:flex;align-items:center;justify-content:center;gap:12px;height:70px;padding:0 30px;border-radius:35px;
  background:rgba(255,255,255,.9);color:#0f1f15;font-family:Pop;font-size:28px;z-index:7;box-shadow:0 10px 22px rgba(0,0,0,.3)}}
.next > span{{text-box:trim-both cap alphabetic}}
.dots{{position:absolute;left:0;right:0;display:flex;justify-content:center;gap:14px;z-index:7}}
.dots i{{width:16px;height:16px;border-radius:50%;background:rgba(255,255,255,.45)}}
.dots i.on{{background:{GOLD};width:44px;border-radius:8px}}
.tile{{position:absolute;border-radius:26px;overflow:hidden;border:3px solid rgba(255,255,255,.8);box-shadow:0 16px 30px rgba(0,0,0,.4);z-index:6}}
.tile img{{width:100%;height:100%;object-fit:cover;display:block}}
.tile .no{{position:absolute;left:14px;top:14px;width:62px;height:62px;border-radius:50%;background:{GOLD};color:#0f1f15;font-family:Anton;font-size:38px;
  display:flex;align-items:center;justify-content:center}}
.tile .no > span, .tile .lab > span{{text-box:trim-both cap alphabetic}}
.tile .lab{{position:absolute;left:0;right:0;bottom:0;height:72px;display:flex;align-items:center;justify-content:center;text-align:center;
  background:rgba(10,22,14,.66);backdrop-filter:blur(10px);color:#fff;font-family:Pop;font-size:25px;padding:0 10px}}
"""


def gl_page(body, bg):
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{GL_CSS}</style></head><body>"
            f"<img class='bg' src='{uri(bg)}'><div class='grade'></div><div class='shade'></div>{body}</body></html>")


def gl_dots(n, on):
    return "<div class='dots' style='top:1262px'>" + "".join(f"<i class='{'on' if i == on else ''}'></i>" for i in range(1, n + 1)) + "</div>"


def glass(spec, out_dir, pid):
    """'New Year golf resolutions, priced' and the like: John's photos under frosted-glass panels. spec: kicker,
    title (list of lines, the last in gold), sub, items [{res, line, photo, kit, name, price, img}], payoff,
    tool {shot, kicker, name, line}, save, send, url, hook_bg, end_bg. Slide 1 here is the still cover; the moving
    version is glass_hook_film(). Returns the slide paths."""
    items = spec["items"]
    n = len(items)
    slides = []
    # 1: the hook (the cover, and the still twin of the moving slide)
    t = spec["title"]
    lines = "".join(f"<div class='head{' gold' if k == len(t) - 1 else ''}' style='font-size:{100 if k < len(t) - 1 else 140}px;margin-top:{0 if k == 0 else 30}px'>{esc(x)}</div>"
                    for k, x in enumerate(t))
    # products sit on white cards: a cut-out of a white box loses its middle (Wilson balls, John, 20 Dec 2026)
    fan = "".join(f"<div class='pcard' style='left:{100 + k * 300}px;top:{820 + (k % 2) * 34}px;width:280px;height:280px;"
                  f"transform:rotate({(-7, 3, 8)[k]}deg)'><img src='{uri(it['img'])}'></div>" for k, it in enumerate([i for i in items if i.get("img")][:3]))
    body = (f"<div class='glass' style='left:110px;width:860px;top:150px;padding:64px 40px 70px'><div class='kick'>{esc(spec['kicker'])}</div>"
            f"<div style='height:34px'></div>{lines}</div>{fan}"
            f"<div class='next' style='top:1196px;left:50%;right:auto;transform:translateX(-50%)'><span>{esc(spec['sub'])} &#8594;</span></div>")
    slides.append(gl_page(body, spec["hook_bg"]))
    # 2..n+1: one resolution each. Slide 2 also works cold (Instagram re-shows it to people who scrolled past slide 1).
    for i, it in enumerate(items, 1):
        top = (f"<div class='glass' style='left:64px;right:64px;top:70px;height:250px'>"
               f"<div class='kick'>RESOLUTION {i} OF {n}</div><div style='height:30px'></div>"
               f"<div class='head' style='font-size:{92 if len(it['res']) <= 22 else 78}px'>{esc(it['res'].upper())}</div></div>")
        # the product stands on the bottom card, lower right, clear of the faces in the photo
        prod = (f"<div class='pcard' style='left:650px;top:580px;width:366px;height:366px;transform:rotate(3deg)'><img src='{uri(it['img'])}'></div>"
                if it.get("img") else "")
        line = (f"<div class='glass light' style='left:64px;width:500px;top:820px;height:120px;border-radius:30px;padding:0 30px'>"
                f"<div style='font-family:Pop;font-size:31px;line-height:1.25'>{esc(it['line'])}</div></div>")
        card = (f"<div class='glass' style='left:64px;right:64px;top:960px;height:260px;flex-direction:row;justify-content:space-between;padding:0 44px'>"
                f"<div style='display:flex;flex-direction:column;align-items:flex-start;text-align:left;gap:22px;max-width:460px'>"
                f"<div class='kick' style='font-size:24px'>{esc(it['kit'].upper())}</div>"
                f"<div style='font-family:Pop;font-size:34px;line-height:1.2'>{esc(it['name'])}</div>"
                f"<div class='small'>Lowest UK price we track</div></div>"
                f"<div class='badge' style='height:150px;padding:0 40px;font-size:92px'><span>{esc(money(it['price']))}</span></div>"
                f"<div class='ad'>#Ad</div></div>")
        nxt = "" if i == n else ""
        slides.append(gl_page(top + line + prod + card + nxt + gl_dots(n, i), it["photo"]))
    # payoff: all six, comment your number
    tiles = ""
    for k, it in enumerate(items):
        x, y = 64 + (k % 3) * 324, 360 + (k // 3) * 420
        tiles += (f"<div class='tile' style='left:{x}px;top:{y}px;width:300px;height:390px'><img src='{uri(it['photo'])}'>"
                  f"<div class='no'><span>{k + 1}</span></div><div class='lab'><span>{esc(it['short'])}</span></div></div>")
    body = (f"<div class='glass' style='left:64px;right:64px;top:80px;height:250px;padding:0 40px'><div class='head' style='font-size:70px'>{esc(spec['payoff'])}</div>"
            f"<div style='height:28px'></div><div class='kick' style='font-size:30px;letter-spacing:.06em'>COMMENT THE NUMBER</div></div>{tiles}")
    slides.append(gl_page(body, spec["end_bg"]))
    # the tool: a real screenshot in a phone
    tl = spec["tool"]
    phone = (f"<div class='abs' style='left:560px;top:250px;width:420px;height:860px;border-radius:58px;background:#111;padding:16px;"
             f"box-shadow:0 30px 40px rgba(0,0,0,.55);transform:rotate(3deg);z-index:6'>"
             f"<img src='{uri(tl['shot'])}' style='width:100%;height:100%;object-fit:cover;object-position:top;border-radius:44px'></div>") if tl.get("shot") else ""
    body = (f"<div class='glass light' style='left:64px;width:460px;top:330px;height:600px;padding:0 40px;align-items:flex-start;text-align:left'>"
            f"<div class='kick' style='color:#0f6a34;font-size:26px'>{esc(tl['kicker'])}</div><div style='height:30px'></div>"
            f"<div class='head' style='color:#0f4d2a;font-size:76px'>{esc(tl['name'])}</div><div style='height:34px'></div>"
            f"<div style='font-family:Pop;font-size:34px;line-height:1.3'>{esc(tl['line'])}</div></div>" + phone)
    slides.append(gl_page(body, spec["hook_bg"]))
    # save and send, with the branding
    body = (f"<div class='glass light' style='left:110px;right:110px;top:190px;height:330px;padding:0 40px'>"
            f"<div style='font-family:Pop;font-size:60px;line-height:1.15'>{esc(spec['save'])}</div><div style='height:30px'></div>"
            f"<div style='font-family:Pop;font-size:38px;line-height:1.25;color:#0f6a34'>{esc(spec['send'])}</div></div>"
            f"<div class='glass' style='left:190px;right:190px;top:640px;height:400px'>"
            f"<div class='head' style='font-size:118px'>Golf<span style='color:{GREEN}'>Price</span> AI</div><div style='height:34px'></div>"
            f"<div style='font-family:Pop;font-size:42px'>Full Swing. Not full price.</div><div style='height:30px'></div>"
            f"<div style='font-family:Inter;font-size:32px;color:{GOLD}'>{esc(spec['url'])}</div></div>")
    slides.append(gl_page(body, spec["end_bg"]))
    return [shoot(p, Path(out_dir) / f"{pid}-s{i}.jpg", budget=4000, check_blank=True) for i, p in enumerate(slides, 1)]


# ------------------------------------------------------------------ new v used (two swing tags on one club)

NU_CSS = GL_CSS + f"""
.swing{{position:absolute;width:400px;height:330px;border-radius:30px;display:flex;flex-direction:column;align-items:center;justify-content:center;
  gap:30px;box-shadow:0 26px 44px rgba(0,0,0,.45);z-index:7}}
.swing > *{{text-box:trim-both cap alphabetic}}
.swing::before{{content:'';position:absolute;top:20px;left:50%;width:30px;height:30px;margin-left:-15px;border-radius:50%;background:#0d1d13;box-shadow:inset 0 3px 5px rgba(0,0,0,.6)}}
.swing .w{{font-family:Anton;font-size:40px;letter-spacing:.1em}}
.swing .p{{font-family:Anton;font-size:96px}}
.swing .s{{font-family:Inter;font-size:24px}}
.swing.used{{background:#efe3c6;color:#4c3c20}}
.swing.new{{background:{GOLD};color:#0f1f15}}
.bar{{height:58px;border-radius:12px;background:{GREEN}}}
"""


def nu_page(body, bg):
    return gl_page(body, bg).replace(GL_CSS, NU_CSS)


def newused(spec, out_dir, pid):
    """'New. For less than used.' (Jan 2027): one club a slide, its typical used price against today's lowest new
    price, then how much of its price each brand keeps, the tool, save/send. spec: items [{name, used, new, n, img}],
    brands [{name, keep}], bgs [photo paths], tool {shot, kicker, name, line}, source, url."""
    items, bgs = spec["items"], spec["bgs"]
    n = len(items)
    slides = []
    fan = "".join(f"<div class='pcard' style='left:{100 + k * 300}px;top:{820 + (k % 2) * 34}px;width:280px;height:280px;"
                  f"transform:rotate({(-7, 3, 8)[k]}deg)'><img src='{uri(it['img'])}'></div>" for k, it in enumerate(items[:3]))
    body = (f"<div class='glass' style='left:90px;right:90px;top:150px;padding:64px 40px 70px'><div class='kick'>BUYING USED TO SAVE MONEY?</div>"
            f"<div style='height:40px'></div><div class='head' style='font-size:132px'>NEW CAN</div><div class='head' style='font-size:132px;margin-top:30px'>COST LESS</div>"
            f"<div class='head gold' style='font-size:132px;margin-top:30px'>THAN USED.</div></div>{fan}"
            f"<div class='next' style='top:1196px;left:50%;right:auto;transform:translateX(-50%)'><span>{n} clubs where it does &#8594;</span></div>")
    slides.append(nu_page(body, bgs[0]))
    for i, it in enumerate(items, 1):
        size = 74 if len(it["name"]) <= 24 else 58
        body = (f"<div class='glass' style='left:64px;right:64px;top:70px;height:220px;padding:0 36px'><div class='kick'>CLUB {i} OF {n}</div>"
                f"<div style='height:34px'></div><div class='head' style='font-size:{size}px'>{esc(it['name'].upper())}</div></div>"
                f"<div class='pcard' style='left:300px;top:330px;width:480px;height:400px'><img src='{uri(it['img'])}'></div>"
                f"<div class='swing used' style='left:110px;top:690px;transform:rotate(-4deg)'><div class='w'>USED</div><div class='p'>{esc(money(it['used']))}</div>"
                f"<div class='s'>Typical of {it['n']} on sale</div></div>"
                f"<div class='swing new' style='left:570px;top:690px;transform:rotate(3deg)'><div class='w'>NEW</div><div class='p'>{esc(money(it['new']))}</div>"
                f"<div class='s'>Lowest UK price we track</div></div>"
                f"<div class='glass light' style='left:140px;right:140px;top:1075px;height:130px;padding:0 30px'>"
                f"<div style='font-family:Pop;font-size:44px;color:#0f4d2a'>New is {esc(money(it['used'] - it['new']))} cheaper</div><div class='ad' style='color:#3c4a40'>#Ad</div></div>")
        slides.append(nu_page(body + gl_dots(n, i), bgs[i % len(bgs)]))
    # the data slide: a bar each, all from zero
    rows, br = "", spec["brands"]
    top = max(b["keep"] for b in br)
    for b in br:
        hi = b in (br[0], br[-1])
        rows += (f"<div style='display:grid;grid-template-columns:230px 1fr 110px;gap:22px;align-items:center;width:100%'>"
                 f"<div style='font-family:Pop;font-size:34px;text-align:left'>{esc(b['name'])}</div>"
                 f"<div style='height:58px'><div class='bar' style='width:{b['keep'] / top * 100:.1f}%;{f'background:{GOLD}' if hi else ''}'></div></div>"
                 f"<div style='font-family:Anton;font-size:46px;text-align:right'>{b['keep']}%</div></div>")
    body = (f"<div class='glass' style='left:64px;right:64px;top:80px;height:250px;padding:0 36px'><div class='head' style='font-size:76px'>WHO HOLDS THEIR VALUE?</div>"
            f"<div style='height:36px'></div><div style='font-family:Pop;font-size:32px'>Typical used price, as a share of the new one</div></div>"
            f"<div class='glass' style='left:64px;right:64px;top:370px;height:{66 + 88 * len(br)}px;padding:0 44px;gap:26px'>{rows}</div>"
            f"<div class='small' style='position:absolute;left:64px;right:64px;top:{370 + 66 + 88 * len(br) + 30}px;text-align:center;line-height:1.35;z-index:6;text-shadow:0 2px 8px rgba(0,0,0,.8)'>{esc(spec['source'])}</div>")
    slides.append(nu_page(body, bgs[0]))
    tl = spec["tool"]
    phone = (f"<div class='abs' style='left:560px;top:250px;width:420px;height:860px;border-radius:58px;background:#111;padding:16px;"
             f"box-shadow:0 30px 40px rgba(0,0,0,.55);transform:rotate(3deg);z-index:6'>"
             f"<img src='{uri(tl['shot'])}' style='width:100%;height:100%;object-fit:cover;object-position:top;border-radius:44px'></div>") if tl.get("shot") else ""
    body = (f"<div class='glass light' style='left:64px;width:460px;top:330px;height:600px;padding:0 40px;align-items:flex-start;text-align:left'>"
            f"<div class='kick' style='color:#0f6a34;font-size:26px'>{esc(tl['kicker'])}</div><div style='height:30px'></div>"
            f"<div class='head' style='color:#0f4d2a;font-size:76px'>{esc(tl['name'])}</div><div style='height:34px'></div>"
            f"<div style='font-family:Pop;font-size:34px;line-height:1.3'>{esc(tl['line'])}</div></div>" + phone)
    slides.append(nu_page(body, bgs[1 % len(bgs)]))
    body = (f"<div class='glass light' style='left:110px;right:110px;top:190px;height:330px;padding:0 40px'>"
            f"<div style='font-family:Pop;font-size:56px;line-height:1.15'>Save this before you buy used.</div><div style='height:30px'></div>"
            f"<div style='font-family:Pop;font-size:38px;line-height:1.25;color:#0f6a34'>Send it to the mate who lives on the used rack.</div></div>"
            f"<div class='glass' style='left:190px;right:190px;top:640px;height:400px'>"
            f"<div class='head' style='font-size:118px'>Golf<span style='color:{GREEN}'>Price</span> AI</div><div style='height:34px'></div>"
            f"<div style='font-family:Pop;font-size:42px'>Full Swing. Not full price.</div><div style='height:30px'></div>"
            f"<div style='font-family:Inter;font-size:32px;color:{GOLD}'>{esc(spec['url'])}</div></div>")
    slides.append(nu_page(body, bgs[0]))
    return [shoot(p, Path(out_dir) / f"{pid}-s{i}.jpg", budget=4000, check_blank=True) for i, p in enumerate(slides, 1)]


# ------------------------------------------------------------------ sale check (Boxing Day)
def salecheck(spec, out_dir, pid):
    """'Is the sale real?' (Boxing Day 2026): every price against early December, then five that did come down, each
    with two swing tags. spec: not_cheaper, parts [{name, n, pct, colour}], total, checked, items [{name, before, now,
    img}], bgs, tool, url. Figures are ours, from data/models.json history."""
    items, bgs = spec["items"], spec["bgs"]
    n = len(items)
    body = (f"<div class='glass' style='left:90px;right:90px;top:170px;padding:72px 40px 76px'><div class='kick'>THE BOXING DAY SALES, CHECKED</div>"
            f"<div style='height:52px'></div><div class='head gold' style='font-size:300px'>{spec['not_cheaper']}%</div>"
            f"<div class='head' style='font-size:92px;margin-top:52px'>OF GOLF PRICES</div><div class='head' style='font-size:92px;margin-top:28px'>HAVEN'T DROPPED</div></div>"
            f"<div class='glass light' style='left:150px;right:150px;top:985px;height:130px;padding:0 30px'><div style='font-family:Pop;font-size:40px'>We checked {spec['total']:,} of them</div></div>"
            f"<div class='next' style='top:1180px;left:50%;right:auto;transform:translateX(-50%)'><span>See the ones that did &#8594;</span></div>")
    slides = [nu_page(body, bgs[0])]
    rows = "".join(f"<div style='width:100%'><div style='display:flex;justify-content:space-between;align-items:baseline'><span style='font-family:Pop;font-size:40px'>{esc(p['name'])}</span>"
                   f"<span style='font-family:Anton;font-size:56px;line-height:1.1'>{p['pct']}%</span></div>"
                   f"<div style='height:50px;border-radius:12px;background:rgba(255,255,255,.14);margin-top:10px'><div style='height:50px;border-radius:12px;background:{p['colour']};width:{max(p['n'] / spec['total'] * 100, 1):.1f}%'></div></div>"
                   f"<div style='font-family:Inter;font-size:28px;line-height:1.2;text-align:left;margin-top:12px;color:rgba(255,255,255,.85)'>{p['n']:,} models</div></div>" for p in spec["parts"])
    body = (f"<div class='glass' style='left:64px;right:64px;top:80px;height:230px;padding:0 36px'><div class='head' style='font-size:76px'>TODAY V EARLY DECEMBER</div></div>"
            f"<div class='glass' style='left:64px;right:64px;top:340px;height:720px;padding:0 48px;gap:36px'>{rows}</div>"
            f"<div class='glass light' style='left:64px;right:64px;top:1085px;height:130px;padding:0 30px'><div style='font-family:Inter;font-size:26px;line-height:1.35;text-wrap:balance'>{esc(spec['source'])}</div></div>")
    slides.append(nu_page(body, bgs[1 % len(bgs)]))
    for i, it in enumerate(items, 1):
        size = 74 if len(it["name"]) <= 24 else 58
        body = (f"<div class='glass' style='left:64px;right:64px;top:70px;height:220px;padding:0 36px'><div class='kick'>REALLY CHEAPER: {i} OF {n}</div>"
                f"<div style='height:34px'></div><div class='head' style='font-size:{size}px'>{esc(it['name'].upper())}</div></div>"
                f"<div class='pcard' style='left:300px;top:330px;width:480px;height:400px'><img src='{uri(it['img'])}'></div>"
                f"<div class='swing used' style='left:110px;top:690px;transform:rotate(-4deg)'><div class='w'>EARLY DEC</div><div class='p'>{esc(money(it['before']))}</div>"
                f"<div class='s'>What we recorded</div></div>"
                f"<div class='swing new' style='left:570px;top:690px;transform:rotate(3deg)'><div class='w'>TODAY</div><div class='p'>{esc(money(it['now']))}</div>"
                f"<div class='s'>Lowest UK price we track</div></div>"
                f"<div class='glass light' style='left:140px;right:140px;top:1075px;height:130px;padding:0 30px'>"
                f"<div style='font-family:Pop;font-size:44px;color:#0f4d2a'>{esc(money(round(it['before'] - it['now'], 2)))} less</div><div class='ad' style='color:#3c4a40'>#Ad</div></div>")
        slides.append(nu_page(body + gl_dots(n, i), bgs[i % len(bgs)]))
    tl = spec["tool"]
    phone = (f"<div class='abs' style='left:560px;top:250px;width:420px;height:860px;border-radius:58px;background:#111;padding:16px;"
             f"box-shadow:0 30px 40px rgba(0,0,0,.55);transform:rotate(3deg);z-index:6'>"
             f"<img src='{uri(tl['shot'])}' style='width:100%;height:100%;object-fit:cover;object-position:top;border-radius:44px'></div>") if tl.get("shot") else ""
    body = (f"<div class='glass light' style='left:64px;width:460px;top:330px;height:600px;padding:0 40px;align-items:flex-start;text-align:left'>"
            f"<div class='kick' style='color:#0f6a34;font-size:26px'>{esc(tl['kicker'])}</div><div style='height:30px'></div>"
            f"<div class='head' style='color:#0f4d2a;font-size:76px'>{esc(tl['name'])}</div><div style='height:34px'></div>"
            f"<div style='font-family:Pop;font-size:34px;line-height:1.3'>{esc(tl['line'])}</div></div>" + phone)
    slides.append(nu_page(body, bgs[1 % len(bgs)]))
    body = (f"<div class='glass light' style='left:110px;right:110px;top:190px;height:330px;padding:0 40px'>"
            f"<div style='font-family:Pop;font-size:56px;line-height:1.15;text-wrap:balance'>Save this before you spend.</div><div style='height:30px'></div>"
            f"<div style='font-family:Pop;font-size:38px;line-height:1.25;color:#0f6a34;text-wrap:balance'>Send it to the mate with Christmas money.</div></div>"
            f"<div class='glass' style='left:190px;right:190px;top:640px;height:400px'>"
            f"<div class='head' style='font-size:118px'>Golf<span style='color:{GREEN}'>Price</span> AI</div><div style='height:34px'></div>"
            f"<div style='font-family:Pop;font-size:42px'>Full Swing. Not full price.</div><div style='height:30px'></div>"
            f"<div style='font-family:Inter;font-size:32px;color:{GOLD}'>{esc(spec['url'])}</div></div>")
    slides.append(nu_page(body, bgs[0]))
    return [shoot(p, Path(out_dir) / f"{pid}-s{i}.jpg", budget=4000, check_blank=True) for i, p in enumerate(slides, 1)]


# ------------------------------------------------------------------ game show (The Price Is Wrong set)

MARKER = FONTS / "PermanentMarker-Regular.ttf"


def board_photo(src, text, out):
    """A Price Is Wrong contestant photo with `text` written on the blank board he's holding (the boards are blank:
    the engine writes on them, John, 12 Dec 2026). The board is the big white patch in the middle of the frame."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(int)
    w, h = im.size
    y0, y1, x0, x1 = int(h * .3), int(h * .75), int(w * .15), int(w * .85)
    m = (a[y0:y1, x0:x1].min(2) > 200) & ((a[y0:y1, x0:x1].max(2) - a[y0:y1, x0:x1].min(2)) < 25)
    rows = np.where(m.mean(1) > .35)[0]
    cols = np.where(m.mean(0) > .35)[0]
    if len(rows) < 20 or len(cols) < 20:
        im.save(out, quality=92)
        return out
    bx0, bx1, by0, by1 = x0 + cols.min(), x0 + cols.max(), y0 + rows.min(), y0 + rows.max()
    bw, bh = bx1 - bx0, by1 - by0
    d = ImageDraw.Draw(im)
    size = int(bh * .62)
    while size > 30:
        f = ImageFont.truetype(str(MARKER), size)
        if d.textlength(text, font=f) <= bw * .84:
            break
        size -= 4
    d.text(((bx0 + bx1) / 2, (by0 + by1) / 2 + bh * .03), text, font=f, fill=(29, 42, 92), anchor="mm")
    im.save(out, quality=92)
    return out


GS_CSS = GL_CSS + f"""
.bg.blur{{filter:blur(14px) saturate(1.15) brightness(.62);transform:scale(1.08)}}
.lights{{position:absolute;left:0;right:0;height:34px;display:flex;justify-content:space-around;z-index:4}}
.lights i{{width:22px;height:22px;border-radius:50%;background:radial-gradient(circle,#fff6c8,{GOLD} 55%,#b07a10);box-shadow:0 0 18px 6px rgba(244,196,60,.55)}}
.ptile{{position:absolute;border-radius:28px;overflow:hidden;border:4px solid rgba(255,255,255,.85);box-shadow:0 18px 34px rgba(0,0,0,.45);z-index:6;background:#111}}
.ptile img{{width:100%;height:100%;object-fit:cover;display:block}}
.ptile .lab{{position:absolute;left:0;right:0;bottom:0;min-height:66px;display:flex;align-items:center;justify-content:center;text-align:center;
  background:rgba(10,22,14,.72);backdrop-filter:blur(8px);color:#fff;font-family:Pop;font-size:26px;padding:8px 14px;line-height:1.15}}
.ptile .lab > span{{text-box:trim-both cap alphabetic}}
.ptile.win{{border-color:{GOLD};box-shadow:0 0 0 6px rgba(244,196,60,.35),0 18px 34px rgba(0,0,0,.45)}}
.stamp{{position:absolute;z-index:8;display:flex;align-items:center;justify-content:center;font-family:Anton;letter-spacing:.04em;
  border-radius:18px;padding:0 26px;height:84px;transform:rotate(-8deg);box-shadow:0 10px 20px rgba(0,0,0,.4)}}
.stamp > span{{text-box:trim-both cap alphabetic}}
"""


def gs_page(body, bg, blur=True):
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{GS_CSS}</style></head><body>"
            f"<img class='bg{' blur' if blur else ''}' src='{uri(bg)}'><div class='shade'></div>"
            f"<div class='lights' style='top:22px'>{'<i></i>' * 14}</div>{body}</body></html>")


def gameshow(spec, out_dir, pid):
    """'The Price Is Wrong: the carousel round': guess the price, answer on the next slide. spec: set (photo),
    rounds [{kit, name, price, img, guesses {who: price}, winner, bust, boards {who: path}, win, lose, quip}],
    scores [(who, points, photo)], host (photo), tool {shot, kicker, name, line}, url. Slide 1 here is the still
    cover; the moving version is carousel_hook_film.build(). Returns the slide paths."""
    rounds = spec["rounds"]
    n = len(rounds)
    slides = []
    # 1: the hook, on the set itself
    fan = "".join(f"<div class='pcard' style='left:{100 + k * 300}px;top:{820 + (k % 2) * 34}px;width:280px;height:280px;"
                  f"transform:rotate({(-7, 3, 8)[k]}deg)'><img src='{uri(r['img'])}'></div>" for k, r in enumerate([r for r in rounds if r.get("img")][:3]))
    t = spec["title"]
    lines = "".join(f"<div class='head{' gold' if k == len(t) - 1 else ''}' style='font-size:{100 if k < len(t) - 1 else 140}px;margin-top:{0 if k == 0 else 30}px'>{esc(x)}</div>"
                    for k, x in enumerate(t))
    body = (f"<div class='glass' style='left:110px;width:860px;top:150px;padding:64px 40px 70px'><div class='kick'>{esc(spec['kicker'])}</div>"
            f"<div style='height:34px'></div>{lines}</div>{fan}"
            f"<div class='next' style='top:1196px;left:50%;right:auto;transform:translateX(-50%)'><span>{esc(spec['sub'])} &#8594;</span></div>")
    slides.append(gs_page(body, spec["set"], blur=False))
    for i, r in enumerate(rounds, 1):
        # the question (slide 2 works cold: anyone can play it)
        tiles = ""
        for k, who in enumerate(spec["cast"]):
            x = 64 + k * 324
            tiles += (f"<div class='ptile' style='left:{x}px;top:850px;width:300px;height:340px'>"
                      f"<img src='{uri(r['boards'][who])}' style='object-position:50% 40%;transform:scale(1.12)'>"
                      f"<div class='lab'><span>{esc(who)}</span></div></div>")
        body = (f"<div class='glass' style='left:64px;right:64px;top:80px;height:200px'>"
                f"<div class='kick'>ROUND {i} OF {n} · CLOSEST WITHOUT GOING OVER</div><div style='height:28px'></div>"
                f"<div class='head' style='font-size:84px'>WHAT DOES IT COST?</div></div>"
                "" + (f"<div class='pcard' style='left:290px;top:320px;width:500px;height:400px'><img src='{uri(r['img'])}'></div>" if r.get('img') else '') + ""
                f"<div class='glass' style='left:150px;right:150px;top:750px;height:84px;border-radius:26px;padding:0 30px'>"
                f"<div style='font-family:Pop;font-size:32px'>{esc(r['name'])}</div></div>{tiles}"
                f"<div class='next' style='top:1210px'><span>Guess, then swipe &#8594;</span></div>")
        slides.append(gs_page(body, spec["set"]))
        # the answer
        g = r["guesses"]
        body = (f"<div class='glass' style='left:64px;right:64px;top:80px;height:150px'>"
                f"<div class='kick'>ROUND {i} · THE ACTUAL PRICE</div><div style='height:24px'></div>"
                f"<div style='font-family:Pop;font-size:34px'>{esc(r['name'])}</div></div>"
                "" + (f"<div class='pcard' style='left:64px;top:270px;width:400px;height:360px;transform:rotate(-3deg)'><img src='{uri(r['img'])}'></div>" if r.get('img') else '') + ""
                f"<div class='glass' style='left:500px;right:64px;top:290px;height:320px'>"
                f"<div class='badge' style='height:170px;padding:0 44px;font-size:120px'><span>{esc(money(r['price']))}</span></div>"
                f"<div style='height:34px'></div><div class='small' style='font-size:28px'>Lowest UK price we track</div>"
                f"<div class='ad'>#Ad</div></div>"
                f"<div class='ptile win' style='left:64px;top:680px;width:460px;height:500px'><img src='{uri(r['win'])}' style='object-position:50% 25%'>"
                f"<div class='lab'><span>{esc(r['winner'])} said {esc(money(g[r['winner']]))}. Round to {esc(r['winner'])}.</span></div></div>"
                f"<div class='stamp' style='left:300px;top:650px;background:{GOLD};color:#0f1f15;font-size:50px'><span>WINNER</span></div>"
                f"<div class='ptile' style='left:556px;top:680px;width:460px;height:500px'><img src='{uri(r['lose'])}' style='object-position:50% 25%'>"
                f"<div class='lab'><span>{esc(r['bust'])} said {esc(money(g[r['bust']]))}. {esc(r['quip'])}</span></div></div>"
                f"<div class='stamp' style='left:820px;top:650px;background:#c8241c;color:#fff;font-size:50px'><span>BUST</span></div>"
                + (f"<div class='next' style='top:1210px'><span>Round {i + 1} &#8594;</span></div>" if i < n else
                   "<div class='next' style='top:1210px'><span>Final scores &#8594;</span></div>"))
        slides.append(gs_page(body, spec["set"]))
    # the scoreboard
    tiles = ""
    for k, (who, pts, photo) in enumerate(spec["scores"]):
        x = 64 + k * 324
        tiles += (f"<div class='ptile' style='left:{x}px;top:330px;width:300px;height:420px'><img src='{uri(photo)}' style='object-position:50% 22%'>"
                  f"<div class='lab'><span>{esc(who)}</span></div></div>"
                  f"<div class='badge' style='position:absolute;left:{x + 95}px;top:700px;width:110px;height:110px;font-size:70px;z-index:8'><span>{pts}</span></div>")
    body = (f"<div class='glass' style='left:64px;right:64px;top:80px;height:200px'><div class='kick'>FINAL SCORES</div><div style='height:28px'></div>"
            f"<div class='head' style='font-size:76px'>{esc(spec['verdict'])}</div></div>{tiles}"
            f"<div class='glass light' style='left:110px;right:110px;top:870px;height:280px;padding:0 40px'>"
            f"<div style='font-family:Pop;font-size:52px;line-height:1.15'>How many did you get?</div><div style='height:26px'></div>"
            f"<div style='font-family:Pop;font-size:36px;color:#0f6a34'>Comment your score out of {n}.</div></div>")
    slides.append(gs_page(body, spec["set"]))
    # the tool
    tl = spec["tool"]
    phone = (f"<div class='abs' style='left:560px;top:250px;width:420px;height:860px;border-radius:58px;background:#111;padding:16px;"
             f"box-shadow:0 30px 40px rgba(0,0,0,.55);transform:rotate(3deg);z-index:6'>"
             f"<img src='{uri(tl['shot'])}' style='width:100%;height:100%;object-fit:cover;object-position:top;border-radius:44px'></div>") if tl.get("shot") else ""
    body = (f"<div class='glass light' style='left:64px;width:460px;top:330px;height:600px;padding:0 40px;align-items:flex-start;text-align:left'>"
            f"<div class='kick' style='color:#0f6a34;font-size:26px'>{esc(tl['kicker'])}</div><div style='height:30px'></div>"
            f"<div class='head' style='color:#0f4d2a;font-size:76px'>{esc(tl['name'])}</div><div style='height:34px'></div>"
            f"<div style='font-family:Pop;font-size:34px;line-height:1.3'>{esc(tl['line'])}</div></div>" + phone)
    slides.append(gs_page(body, spec["set"]))
    # save and send, with the host and the branding
    body = (f"<div class='ptile' style='left:64px;top:110px;width:420px;height:560px'><img src='{uri(spec['host'])}' style='object-position:50% 25%'>"
            f"<div class='lab'><span>Phil, your host</span></div></div>"
            f"<div class='glass light' style='left:520px;right:64px;top:150px;height:480px;padding:0 34px'>"
            f"<div style='font-family:Pop;font-size:46px;line-height:1.15'>{esc(spec['save'])}</div><div style='height:30px'></div>"
            f"<div style='font-family:Pop;font-size:32px;line-height:1.25;color:#0f6a34'>{esc(spec['send'])}</div></div>"
            f"<div class='glass' style='left:190px;right:190px;top:760px;height:400px'>"
            f"<div class='head' style='font-size:118px'>Golf<span style='color:{GREEN}'>Price</span> AI</div><div style='height:34px'></div>"
            f"<div style='font-family:Pop;font-size:42px'>Full Swing. Not full price.</div><div style='height:30px'></div>"
            f"<div style='font-family:Inter;font-size:32px;color:{GOLD}'>{esc(spec['url'])}</div></div>")
    slides.append(gs_page(body, spec["set"]))
    return [shoot(p, Path(out_dir) / f"{pid}-s{i}.jpg", budget=4000, check_blank=True) for i, p in enumerate(slides, 1)]
