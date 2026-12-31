"""PadelPrice AI's posts on the content pack page (John, 30 Dec 2026), clearly marked PADEL.

The golf content engine posts from content-plan.json and never looks at data/padel-posts.json, so a padel post can't go out on
the golf accounts. scripts/padel_post.py puts the ticked ones on PadelPrice AI's own Instagram; John posts TikTok by hand.
"""
import json
from datetime import date, timedelta
from html import escape as esc
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "data" / "padel-posts.json"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
CSS = """.pd-badge{display:inline-block;background:#1F4FB8;color:#fff;border-radius:6px;padding:2px 7px;font-size:11px;font-weight:800;letter-spacing:.04em;margin-right:6px}
.sched li a.pd{background:#e6edfb;border-radius:8px}.st.hand{background:#1F4FB8;color:#fff}
.pd-sec{background:#1F4FB8;color:#fff;border-radius:14px;padding:14px 16px;margin:22px 0 10px}.pd-sec h2{margin:0;font-size:20px}.pd-sec p{margin:6px 0 0;font-size:14px}
.post.padel{border:3px solid #1F4FB8}.padel .when{color:#1F4FB8}.pd-row{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}
.pd-row button{background:#1F4FB8;border-radius:999px;padding:11px 15px;font-size:14px}.pd-row button.tick{background:#fff;color:#0B1530;border:2px solid #1F4FB8}.pd-row button.tick.on{background:#D9F24A}
.padel textarea{min-height:150px}"""
JS = """function pdBox(b){return b.closest('.padel')}
function pdCopy(b){navigator.clipboard.writeText(pdBox(b).querySelector('textarea').value).then(()=>{b.textContent='Caption copied ✓'})}
async function pdShare(b){const x=pdBox(b),u=x.dataset.files.split(' '),t=b.textContent;b.textContent='Getting it ready…';
 try{navigator.clipboard.writeText(x.querySelector('textarea').value).catch(()=>{});
  const f=await Promise.all(u.map(async(a,i)=>{const r=await fetch(a);if(!r.ok)throw 0;const l=await r.blob(),v=a.endsWith('.mp4');return new File([l],x.id+(u.length>1?'-'+(i+1):'')+(v?'.mp4':'.jpg'),{type:v?'video/mp4':'image/jpeg'})}));
  if(navigator.canShare&&navigator.canShare({files:f})){await navigator.share({files:f});b.textContent='Shared ✓ (caption copied)';return}throw 0}
 catch(e){b.textContent=e&&e.name==='AbortError'?t:'Can’t share here: use the download links'}}
function pdTick(b){const k='pd-'+pdBox(b).id+'-'+b.dataset.p;let on=!b.classList.contains('on');try{on?localStorage.setItem(k,'1'):localStorage.removeItem(k)}catch(e){}pdMark(b,on)}
function pdMark(b,on){b.classList.toggle('on',on);b.setAttribute('aria-pressed',on);b.textContent=(on?'✓ Posted on ':'Mark posted on ')+b.dataset.p}
document.querySelectorAll('.padel .tick').forEach(b=>{let on=false;try{on=!!localStorage.getItem('pd-'+pdBox(b).id+'-'+b.dataset.p)}catch(e){}pdMark(b,on)});"""


def posts():
    try:
        return sorted(json.loads(FILE.read_text(encoding="utf-8"))["posts"], key=lambda p: (p["date"], p.get("time", "")))
    except (OSError, ValueError, KeyError) as e:
        print(f"padel posts not shown: {e}")
        return []


def _day(p):
    d = date.fromisoformat(p["date"])
    return d, f"{DAYS[d.weekday()]} {d.day}"


def rows(ds):
    """Padel lines for one day of the schedule."""
    out = []
    for p in posts():
        if p["date"] != ds:
            continue
        body = (f"<span class='dt'>{_day(p)[1]}</span><span class='tm'>{esc(p.get('time', ''))}</span>"
                f"<span class='ti'><span class='pd-badge'>PADEL</span>{esc(p['title'])}<small>{esc(p['kind'])}</small></span>")
        out.append(f"<li class='fu'>{body}<span class='st todo'>{esc(p['waiting'])}</span></li>" if p.get("waiting") else
                   f"<li><a class='pd' href='#{esc(p['id'])}'>{body}<span class='st hand'>{'Tick for Instagram' if p.get('ig', True) else 'TikTok by hand'}</span></a></li>")
    return out


def cards(today):
    """The padel section: every post from yesterday on that has something to post."""
    show = [p for p in posts() if not p.get("waiting") and p["date"] >= str(today - timedelta(days=1))]
    if not show:
        return ""
    out = ["<div class='pd-sec' id='padel'><h2>PADEL · PadelPrice AI posts</h2><p><b>Post these on the PadelPrice AI accounts, not the golf ones.</b> "
           "<br>Instagram: tick a post on the <a style='color:#D9F24A' href='https://github.com/557tggwysr-ui/golfpriceai-site/issues?q=label%3Apadel-posts'>padel "
           "approval board</a> and it goes out at its time. TikTok: post it by hand from here.</p></div>"]
    for p in show:
        d, day = _day(p)
        tk = p.get("tiktok")  # a film of the whole post, for TikTok (its photo posts can't hold a moving slide)
        files = [p["video"]] if p.get("video") else [tk] if tk else p["slides"]
        cover = p.get("cover") or p["slides"][0]
        media = (f"<video src=\"{esc(p['video'])}\" poster=\"{esc(cover)}\" controls playsinline preload=\"none\"></video>" if p.get("video") else
                 "<div class='slides'>" + "".join(
                     f"<video src='{esc(p['slideVideo'])}' poster='{esc(u)}' controls playsinline preload='none' style='max-width:100%'></video>" if n == 1 and p.get("slideVideo") else
                     f"<img src='{esc(u)}' alt='Slide {n}' loading='lazy'>" for n, u in enumerate(p["slides"], 1)) + "</div>")
        links = (f"<a href=\"{esc(p['video'])}\" download>Download video</a> · <a href=\"{esc(cover)}\" download>Cover</a>" if p.get("video") else
                 "Download: " + " · ".join(f"<a href=\"{esc(u)}\" download>Slide {n}</a>" for n, u in enumerate(p["slides"], 1))
                 + (f" · <a href=\"{esc(p['slideVideo'])}\" download>Moving slide 1</a>" if p.get("slideVideo") else "")
                 + (f" · <a href=\"{esc(tk)}\" download>TikTok film</a>" if tk else ""))
        ticks = "".join(f"<button type='button' class='tick' data-p='{s}' onclick='pdTick(this)'>Mark posted on {s}</button>" for s in ("Instagram", "TikTok"))
        out.append(f"""<section class="post padel" id="{esc(p['id'])}" data-files="{esc(' '.join(files))}"><details class="media"><summary><img src="{esc(cover)}" alt="" loading="lazy"><span>{'▶ Watch' if p.get('video') else 'See slides'}</span></summary>{media}</details>
<div><p class="when"><span class="pd-badge">PADEL</span>{day} {d.strftime('%b')} · {esc(p.get('time', ''))} · {esc(p['kind'])}</p><h2>{esc(p['title'])}</h2>
<div class="pd-row"><button type="button" onclick="pdCopy(this)">Copy caption</button><button type="button" onclick="pdShare(this)">Share {'video' if p.get('video') else 'TikTok film' if tk else 'slides'}</button></div>
<details><summary>Caption (Instagram and TikTok)</summary><textarea readonly>{esc(p['caption'])}</textarea></details>
<div class="pd-row">{ticks}</div><p class="dl">{links}</p>{f'<p class="tip">{esc(p["note"])}</p>' if p.get('note') else ''}
{'<p class="tip" style="background:#e8f0fd">🤖 AI-made pictures that look real: switch on the <b>AI label</b> on Instagram and TikTok.</p>' if p.get('ai') else ''}</div></section>""")
    return "\n".join(out)
